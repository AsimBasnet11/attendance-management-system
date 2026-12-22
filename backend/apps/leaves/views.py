from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Prefetch
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.core.permissions import require_perm, user_has_any_perm
from apps.core.query import date_param
from apps.core.utils import today

from . import services
from .models import LeaveBalance, LeaveRequest
from .serializers import LeaveBalanceSerializer, LeaveRequestSerializer, ReviewLeaveSerializer


class LeaveBalanceViewSet(viewsets.ModelViewSet):
    serializer_class = LeaveBalanceSerializer
    filterset_fields = ["user", "year", "month"]
    ordering = ["-year", "-month", "user__first_name"]
    http_method_names = ["get", "patch", "put", "head", "options"]

    def get_queryset(self):
        qs = LeaveBalance.objects.select_related("user", "user__role").prefetch_related(
            Prefetch(
                "user__leave_requests",
                queryset=LeaveRequest.objects.filter(status=LeaveRequest.Status.APPROVED),
                to_attr="approved_requests_cache",
            )
        )
        if not user_has_any_perm(self.request.user, "leaves.view_all_leave"):
            qs = qs.filter(user=self.request.user)
        return qs

    def get_permissions(self):
        if self.action in ("update", "partial_update"):
            return [require_perm("leaves.manage_leave_balance")()]
        return [require_perm("leaves.view_leavebalance")()]

    def list(self, request, *args, **kwargs):
        year = request.query_params.get("year")
        month = request.query_params.get("month")
        if year and month:
            try:
                year_i, month_i = int(year), int(month)
                if not 1 <= month_i <= 12:
                    raise ValueError
            except (TypeError, ValueError):
                raise ValidationError({"month": "Enter a valid year and month."})
            if user_has_any_perm(request.user, "leaves.view_all_leave"):
                services.ensure_balances_for_month(year_i, month_i)
        return super().list(request, *args, **kwargs)

    @action(detail=False, methods=["get"])
    def current(self, request):
        day = today()
        balance = services.ensure_balance(request.user, day.year, day.month)
        return Response(LeaveBalanceSerializer(balance).data)


class LeaveRequestViewSet(viewsets.ModelViewSet):
    serializer_class = LeaveRequestSerializer
    filterset_fields = ["status", "user", "leave_type", "start_date"]
    ordering_fields = ["start_date", "created_at", "status"]
    ordering = ["-start_date", "-created_at"]
    http_method_names = ["get", "post", "patch", "put", "delete", "head", "options"]

    def get_queryset(self):
        qs = LeaveRequest.objects.select_related("user", "reviewed_by", "user__role", "reviewed_by__role")
        if not user_has_any_perm(self.request.user, "leaves.view_all_leave"):
            qs = qs.filter(user=self.request.user)
        params = self.request.query_params
        date_from = date_param(params, "date_from")
        if date_from:
            qs = qs.filter(end_date__gte=date_from)
        date_to = date_param(params, "date_to")
        if date_to:
            qs = qs.filter(start_date__lte=date_to)
        if params.get("mine") == "true":
            qs = qs.filter(user=self.request.user)
        return qs

    def get_permissions(self):
        if self.action in ("approve", "reject"):
            return [require_perm("leaves.approve_leave")()]
        if self.action == "create":
            return [require_perm("leaves.add_leaverequest")()]
        if self.action in ("update", "partial_update", "destroy"):
            return [require_perm("leaves.change_leaverequest")()]
        return [require_perm("leaves.view_leaverequest")()]

    def _assert_editable(self, instance, request):
        if instance.user_id != request.user.id:
            raise ValidationError({"detail": "You can only change your own leave requests."})
        if instance.status != LeaveRequest.Status.PENDING:
            raise ValidationError({"detail": "Only pending leave requests can be changed."})

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        self._assert_editable(instance, request)
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self._assert_editable(instance, request)
        instance.status = LeaveRequest.Status.CANCELLED
        instance.save(update_fields=["status", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        leave = self.get_object()
        serializer = ReviewLeaveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            leave = services.approve_leave(
                leave, request.user, serializer.validated_data.get("note", "")
            )
        except DjangoValidationError as exc:
            message = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            raise ValidationError({"detail": message})
        return Response(LeaveRequestSerializer(leave).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        leave = self.get_object()
        serializer = ReviewLeaveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            leave = services.reject_leave(
                leave, request.user, serializer.validated_data.get("note", "")
            )
        except DjangoValidationError as exc:
            message = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            raise ValidationError({"detail": message})
        return Response(LeaveRequestSerializer(leave).data)
