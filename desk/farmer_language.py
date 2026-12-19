from django.utils.translation import override
from django.shortcuts import redirect


def portal_language(get_response):
    def middleware(request):
        public = {"/farmer/register/", "/farmer/registration/submitted/", "/farmer/help/",
                  "/farmer/manifest.webmanifest", "/farmer/sw.js", "/farmer/offline/"}
        if (request.path.startswith("/farmer/") and request.path not in public
                and request.method == "GET" and not request.user.is_authenticated):
            return redirect("/login/")
        if not (request.path.startswith("/farmer/") or request.path == "/login/"):
            return get_response(request)
        farmer = getattr(request.user, "farmer", None)
        selected = request.GET.get("lang")
        if not farmer and selected in ("en", "hi"):
            request.session["portal_language"] = selected
        request.portal_language = farmer.language if farmer else request.session.get("portal_language", "en")
        with override(request.portal_language):
            return get_response(request)
    return middleware
