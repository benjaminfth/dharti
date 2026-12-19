from hashlib import sha256
from uuid import uuid4

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from shared.commands import execute
from shared.errors import Problem
from shared.permissions import require_role
from .messaging import incoming, transmit
from .models import Notice
from .whatsapp.media import audio_limit, download_audio
from .whatsapp.phone import mask_phone


@require_GET
def inbox(request):
    require_role(request.user, "DO")
    page = Paginator(incoming().order_by("-pk"), 20).get_page(request.GET.get("page"))
    for event in page:
        event.hint = mask_phone(event.payload["from"])
        event.token = uuid4()
        event.replies = Notice.objects.filter(key__startswith=f"reply:{event.pk}:").order_by("pk")
    return render(request, "inbox.html", {"page": page, "title": "WhatsApp inbox"})


@require_GET
def audio(request, id):
    require_role(request.user, "DO")
    event = get_object_or_404(incoming(), pk=id, payload__type="audio")
    try:
        data, mime = download_audio(event.payload["id"], event.account)
    except Exception:
        raise Problem(502, "media_unavailable", "Voice recording unavailable.") from None
    return HttpResponse(data, content_type=mime)


@require_POST
def reply(request, id):
    require_role(request.user, "DO")
    body = request.POST.get("body", "").strip()
    voice = request.FILES.get("voice")
    if bool(voice) == bool(body) or len(body) > 4096 or (voice and voice.size > audio_limit()):
        raise Problem(400, "malformed", "Enter text or attach one short recording.")
    data = voice.read() if voice else None
    token = request.POST.get("token")
    claimed = {}

    def apply(actor, event):
        recipient = event.payload["from"]
        notice = Notice.objects.create(kind="reply", sender=actor, recipient=recipient,
                                       body=body or "Voice reply", state="sending",
                                       key=f"reply:{id}:{actor.pk}:{token}")
        claimed.update(recipient=recipient, reference=event.message_id)
        return notice.pk, notice.state

    ack = execute(actor_id=request.user.pk, roles="DO", token=token, action="reply",
                  subject=f"incoming:{id}", payload={"body": body, "audio": sha256(data or b"").hexdigest()},
                  scope=lambda _: incoming().filter(pk=id).first(), apply=apply)
    if claimed:
        result = transmit(request.user, ack["id"], body=body, audio=data, **claimed)
        messages.info(request, "Reply " + result["status"] + ".")
    return redirect("/inbox/")
