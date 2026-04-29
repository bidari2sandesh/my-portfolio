def can_access_module(user, module: str, *, write: bool = False) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if user.is_superuser or getattr(user, "is_admin_account", False):
        return True
    role = getattr(user, "role", None)
    if not role:
        return False
    return role.can_access(module, write=write)
