from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS

from apps.core.permissions import require_perm, user_has_any_perm

from .models import WorkLog
from .serializers import WorkLogSerializer


class WorkLogViewSet(viewsets.ModelViewSet):
    serializer_class = WorkLogSerializer
    filterset_fields = ["user", "project", "date"]
    search_fields = ["description", "project__name", "project__code"]
    ordering_fields = ["date", "hours", "created_at"]
    ordering = ["-date", "-created_at"]

    def get_queryset(self):
        qs = WorkLog.objects.select_related("user", "user__role", "project")
        if not user_has_any_perm(self.request.user, "worklogs.view_all_worklogs"):
            qs = qs.filter(user=self.request.user)

        params = self.request.query_params
        if params.get("date_from"):
            qs = qs.filter(date__gte=params["date_from"])
        if params.get("date_to"):
            qs = qs.filter(date__lte=params["date_to"])
        if params.get("month"):
            try:
                year, month = params["month"].split("-")
                qs = qs.filter(date__year=int(year), date__month=int(month))
            except (ValueError, TypeError):
                pass
        return qs

    def get_permissions(self):
        if self.request.method in SAFE_METHODS:
            return [require_perm("worklogs.view_worklog")()]
        if self.action == "create":
            return [require_perm("worklogs.add_worklog")()]
        if self.action in ("update", "partial_update"):
            return [require_perm("worklogs.change_worklog")()]
        return [require_perm("worklogs.delete_worklog")()]

    def _assert_can_modify(self, instance):
        if instance.user_id == self.request.user.id:
            return
        if user_has_any_perm(self.request.user, "worklogs.manage_worklogs"):
            return
        raise PermissionDenied("You can only modify your own work logs.")

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        self._assert_can_modify(instance)
        if "user_id" in request.data and int(request.data["user_id"]) != instance.user_id:
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"user_id": "The owner of a work log cannot be changed."})
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self._assert_can_modify(instance)
        return super().destroy(request, *args, **kwargs)
