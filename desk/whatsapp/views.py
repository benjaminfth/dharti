import hmac
import json
import os

from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from desk.inbox import record_events


def parse_events(data, account):
    if data["object"] != "whatsapp_business_account":
        raise ValueError
    for entry in data["entry"]:
        for change in entry["changes"]:
            if change["field"] != "messages":
                continue
            value = change["value"]
            if value["metadata"]["phone_number_id"] != account:
                continue
            for key in ("messages", "statuses"):
                for item in value.get(key, []):
                    mid = item["id"]
                    if not isinstance(mid, str) or not 0 < len(mid) <= 512:
                        raise ValueError
                    if key == "statuses":
                        status = item["status"]
                        if status in ("sent", "delivered", "read", "failed", "deleted"):
                            yield mid, "status." + status, {
                                "timestamp": item.get("timestamp"),
                                "errors": [e.get("code") for e in item.get("errors", [])],
                            }
                    else:
                        kind = item["type"]
                        if kind in ("text", "audio", "document", "image"):
                            if not isinstance(item["from"], str) or not item["from"].isdigit():
                                raise ValueError
                            field = "body" if kind == "text" else "id"
                            yield mid, "incoming", {
                                "from": item["from"], "type": kind,
                                "timestamp": item["timestamp"], field: item[kind][field],
                                "caption": item[kind].get("caption"),
                            }


@csrf_exempt
@require_http_methods(["GET", "POST"])
def webhook(request):
    account = os.getenv("WA_PHONE_ID")
    secret = os.getenv("WA_APP_SECRET")
    token = os.getenv("WA_VERIFY_TOKEN")
    if not all((account, secret, token)):
        return HttpResponse(status=503)
    if request.method == "GET":
        query = request.GET
        challenge = query.get("hub.challenge", "")
        if (query.get("hub.mode") == "subscribe" and challenge
                and hmac.compare_digest(query.get("hub.verify_token", "").encode(), token.encode())):
            return HttpResponse(challenge, content_type="text/plain")
        return HttpResponse(status=403)

    if int(request.META.get("CONTENT_LENGTH") or 0) > 1000000:
        return HttpResponse(status=413)
    expected = b"sha256=" + hmac.digest(secret.encode(), request.body, "sha256").hex().encode()
    if not hmac.compare_digest(request.headers.get("X-Hub-Signature-256", "").encode(), expected):
        return HttpResponse(status=403)
    try:
        events = list(parse_events(json.loads(request.body), account))
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
        return HttpResponse(status=400)
    record_events(account, events)
    return HttpResponse("OK")
