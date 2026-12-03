from rest_framework.permissions import SAFE_METHODS, BasePermission


def user_has_any_perm(user, *perms):
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return any(user.has_perm(p) for p in perms)


class HasAnyPermission(BasePermission):
    """Grant access when the user holds at least one of the listed perms."""

    perms = ()
    message = "You do not have permission to perform this action."

    def has_permission(self, request, view):
        perms = getattr(view, "required_perms", self.perms)
        return user_has_any_perm(request.user, *perms)


def require_perm(*perms):
    return type("RequiredPermission", (HasAnyPermission,), {"perms": perms})


class ReadOnly(BasePermission):
    def has_permission(self, request, view):
        return request.method in SAFE_METHODS


class IsSelfOrHasPerm(BasePermission):
    """Object permission: owner always, otherwise a specific permission."""

    def has_object_permission(self, request, view, obj):
        if getattr(obj, "user_id", None) == request.user.id:
            return True
        return user_has_any_perm(request.user, *getattr(view, "manage_perms", ()))
