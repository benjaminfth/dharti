"""Integration adapters for B's scoped Work query and transactional commands."""
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET

from desk.views import filters, invalid, read_day
from field.queries import work_context
from .errors import Problem
from .permissions import require_role


@require_GET
def work(request):
    require_role(request.user, "FDO")
    params = filters(request, {"day", "page", "sort"})
    page = params.get("page", "1")
    if not page.isascii() or not page.isdigit() or not 1 <= int(page) <= 2147483647:
        invalid()
    day = read_day(params["day"]) if "day" in params else timezone.localdate()
    return JsonResponse(work_context(request.user, day, int(page), params.get("sort", "id")))


def post_work(visit):
    # B19 has no implementation on main yet. Never commit an unbilled completion.
    raise Problem(503, "unavailable", "Posting is unavailable. The visit remains open.")
