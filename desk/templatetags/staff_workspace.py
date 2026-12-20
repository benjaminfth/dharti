from django import template

from desk.views import frontend_assets
from shared.permissions import require_role

register = template.Library()


@register.simple_tag(takes_context=True)
def staff_dashboard(context):
    request = context["request"]
    return {"serverPage": True, "role": require_role(request.user, "MDO"),
            "username": request.user.username, "expires": request.session.get_expiry_date()}


register.simple_tag(frontend_assets)
