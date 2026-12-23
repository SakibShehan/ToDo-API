from rest_framework.permissions import BasePermission


class IsOwner(BasePermission):
    """The object must belong to the user making the request."""

    def has_object_permission(self, request, view, obj):
        return obj.user_id == request.user.id