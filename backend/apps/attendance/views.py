from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError
from django.db.models import Count
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.core.permissions import require_perm, user_has_any_perm
from apps.core.query import date_param, month_param
from apps.core.utils import today

from . import services
from .models import Attendance, AttendanceCorrection
from .serializers import (
    AttendanceCorrectionSerializer,
    AttendanceSerializer,
    ReviewCorrectionSerializer,
)


def _service_call(func, request):
    try:
        record = func(request.user)
    except DjangoValidationError as exc:
        message = exc.messages[0] if hasattr(exc, "messages") and exc.messages else str(exc)
        raise ValidationError({"detail": message})
    return Response(AttendanceSerializer(record).data)


class AttendanceViewSet(viewsets.ModelViewSet):
    serializer_class = AttendanceSerializer
    filterset_fields = ["user", "status", "source", "date"]
    search_fields = ["user__first_name", "user__last_name", "user__employee_code", "user__username"]
    ordering_fields = ["date", "total_work_minutes", "check_in"]
    ordering = ["-date"]

    def get_queryset(self):
        qs = Attendance.objects.select_related("user", "user__role")
        if not user_has_any_perm(self.request.user, "attendance.view_all_attendance"):
            qs = qs.filter(user=self.request.user)

        params = self.request.query_params
        date_from = date_param(params, "date_from")
        if date_from:
            qs = qs.filter(date__gte=date_from)
        date_to = date_param(params, "date_to")
        if date_to:
            qs = qs.filter(date__lte=date_to)
        month = month_param(params)
        if month:
            qs = qs.filter(date__year=month[0], date__month=month[1])
        return qs

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [require_perm("attendance.manage_attendance")()]
        return [require_perm("attendance.view_attendance")()]

    def _resolve_user(self, request):
        user_id = request.data.get("user_id")
        if user_id and user_has_any_perm(request.user, "attendance.manage_attendance"):
            user = User.objects.filter(pk=user_id).first()
            if not user:
                raise ValidationError({"user_id": "User not found."})
            return user
        return request.user

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = self._resolve_user(request)
        date_value = serializer.validated_data["date"]
        if Attendance.objects.filter(user=user, date=date_value).exists():
            raise ValidationError(
                {"detail": "An attendance record already exists for this user and date."}
            )
        try:
            record = serializer.save(user=user)
        except IntegrityError:
            raise ValidationError(
                {"detail": "An attendance record already exists for this user and date."}
            )
        return Response(self.get_serializer(record).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if "user_id" in request.data:
            try:
                owner_id = int(request.data["user_id"])
            except (TypeError, ValueError):
                raise ValidationError({"user_id": "The owner must be a valid user id."})
            if instance.user_id != owner_id:
                raise ValidationError({"user_id": "The owner of an attendance record cannot be changed."})
        return super().update(request, *args, **kwargs)

    @action(detail=False, methods=["get"])
    def today(self, request):
        record = Attendance.objects.filter(user=request.user, date=today()).first()
        return Response(
            {
                "date": today().isoformat(),
                "server_time": timezone.localtime().isoformat(),
                "record": AttendanceSerializer(record).data if record else None,
            }
        )

    @action(detail=False, methods=["post"], url_path="check-in")
    def check_in(self, request):
        return _service_call(services.check_in, request)

    @action(detail=False, methods=["post"], url_path="check-out")
    def check_out(self, request):
        return _service_call(services.check_out, request)

    @action(detail=False, methods=["post"], url_path="break-in")
    def break_in(self, request):
        return _service_call(services.break_in, request)

    @action(detail=False, methods=["post"], url_path="break-out")
    def break_out(self, request):
        return _service_call(services.break_out, request)


class AttendanceCorrectionViewSet(viewsets.ModelViewSet):
    serializer_class = AttendanceCorrectionSerializer
    filterset_fields = ["status", "user", "date"]
    search_fields = ["user__first_name", "user__last_name", "user__employee_code", "reason"]
    ordering_fields = ["date", "created_at", "status"]
    ordering = ["-created_at"]
    http_method_names = ["get", "post", "delete", "head", "options"]

    def get_queryset(self):
        qs = AttendanceCorrection.objects.select_related(
            "user", "reviewed_by", "user__role", "reviewed_by__role"
        )
        if not user_has_any_perm(self.request.user, "attendance.review_correction"):
            qs = qs.filter(user=self.request.user)
        params = self.request.query_params
        date_from = date_param(params, "date_from")
        if date_from:
            qs = qs.filter(date__gte=date_from)
        date_to = date_param(params, "date_to")
        if date_to:
            qs = qs.filter(date__lte=date_to)
        if params.get("mine") == "true":
            qs = qs.filter(user=self.request.user)
        return qs

    def get_permissions(self):
        if self.action in ("approve", "reject"):
            return [require_perm("attendance.review_correction")()]
        if self.action == "create":
            return [require_perm("attendance.add_attendancecorrection")()]
        if self.action == "destroy":
            return [require_perm("attendance.view_attendancecorrection")()]
        return [require_perm("attendance.view_attendancecorrection")()]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    @action(detail=False, methods=["get"])
    def summary(self, request):
        counts = {
            row["status"]: row["count"]
            for row in self.get_queryset().values("status").annotate(count=Count("id"))
        }
        return Response(
            {
                "pending": counts.get("pending", 0),
                "approved": counts.get("approved", 0),
                "rejected": counts.get("rejected", 0),
                "total": sum(counts.values()),
            }
        )

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.user_id != request.user.id:
            raise ValidationError({"detail": "You can only cancel your own correction requests."})
        if instance.status != AttendanceCorrection.Status.PENDING:
            raise ValidationError({"detail": "Only pending corrections can be cancelled."})
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        correction = self.get_object()
        serializer = ReviewCorrectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            correction = services.approve_correction(
                correction, request.user, serializer.validated_data.get("note", "")
            )
        except DjangoValidationError as exc:
            message = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            raise ValidationError({"detail": message})
        return Response(AttendanceCorrectionSerializer(correction).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        correction = self.get_object()
        serializer = ReviewCorrectionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            correction = services.reject_correction(
                correction, request.user, serializer.validated_data.get("note", "")
            )
        except DjangoValidationError as exc:
            message = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            raise ValidationError({"detail": message})
        return Response(AttendanceCorrectionSerializer(correction).data)
