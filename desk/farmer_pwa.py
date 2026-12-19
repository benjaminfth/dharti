"""Public install metadata and a non-sensitive offline fallback."""
from pathlib import Path

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET


@require_GET
def manifest(request):
    return JsonResponse({
        "id": "/farmer/", "name": "Dharti Farmer", "short_name": "Dharti",
        "description": "Farm equipment bookings, fields and payments",
        "start_url": "/farmer/", "scope": "/farmer/", "display": "standalone",
        "background_color": "#fafafa", "theme_color": "#21452e",
        "icons": [{"src": f"/static/mobile/v1/work-{size}.png",
                   "sizes": f"{size}x{size}", "type": "image/png"}
                  for size in (192, 512)],
    }, content_type="application/manifest+json")


@require_GET
def worker(request):
    source = Path(__file__).with_name("farmer_sw.js").read_text(encoding="utf-8")
    response = HttpResponse(source, content_type="application/javascript")
    response["Service-Worker-Allowed"] = "/farmer/"
    return response


@require_GET
def offline(request):
    return render(request, "farmer_offline.html")
