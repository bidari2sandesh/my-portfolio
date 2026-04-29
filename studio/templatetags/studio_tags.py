from django import template

register = template.Library()


@register.filter
def can_access(user, module):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    role = getattr(user, "role", None)
    if not role:
        return False
    return role.can_access(module)


@register.filter
def can_write(user, module):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    role = getattr(user, "role", None)
    if not role:
        return False
    return role.can_access(module, write=True)


@register.simple_tag(takes_context=True)
def active_url(context, *route_names):
    request = context.get("request")
    match = getattr(request, "resolver_match", None)
    if not match:
        return ""

    current_names = {match.url_name}
    if match.namespace:
        current_names.add(f"{match.namespace}:{match.url_name}")

    return "active" if any(route_name in current_names for route_name in route_names) else ""
