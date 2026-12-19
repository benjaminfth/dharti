from django.http import JsonResponse


class Problem(Exception):
    def __init__(self, status, code, message, fields=None):
        super().__init__(code)
        self.status = status
        self.data = {"code": code, "message": message, "fields": fields or {}}

    def response(self):
        return JsonResponse(self.data, status=self.status)


def bad_request(request, exception):
    return Problem(400, "malformed", "Check the submitted fields.").response()


def forbidden(request, exception=None):
    return Problem(403, "forbidden", "Access denied.").response()


def csrf_failure(request, reason=""):
    return Problem(403, "csrf", "Reload the page and try again.").response()


def missing(request, exception):
    return Problem(404, "not_found", "Record unavailable.").response()


def server_error(request):
    return Problem(500, "internal_error", "Unable to complete the request.").response()


class PrivateResponses:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response["Cache-Control"] = "private, no-store"
        return response

    def process_exception(self, request, exception):
        if isinstance(exception, Problem):
            return exception.response()
