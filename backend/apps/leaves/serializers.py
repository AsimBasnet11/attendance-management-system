from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserSummarySerializer
from apps.core.permissions import user_has_any_perm

from .models import LeaveBalance, LeaveRequest
from .services import attach_usage, check_availability


class LeaveBalanceSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)
    full_days_used = serializers.SerializerMethodField()
    half_days_used = serializers.SerializerMethodField()
    full_available = serializers.SerializerMethodField()
    half_available = serializers.SerializerMethodField()
    period = serializers.SerializerMethodField()
    user_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = LeaveBalance
        fields = (
            "id", "user", "user_id", "year", "month", "period", "full_entitlement",
            "half_entitlement", "adjustment_full_days", "adjustment_half_days",
            "full_days_used", "half_days_used", "full_available", "half_available",
        )

    def validate(self, attrs):
        for field in ("adjustment_full_days", "adjustment_half_days"):
            value = attrs.get(field)
            if value is not None and not -366 <= value <= 366:
                raise serializers.ValidationError(
                    {field: "Adjustment must be between -366 and 366 days."}
                )
        for field in ("full_entitlement", "half_entitlement"):
            value = attrs.get(field)
            if value is not None and not 0 <= value <= 366:
                raise serializers.ValidationError(
                    {field: "Entitlement must be between 0 and 366 days."}
                )
        return attrs

    def get_full_days_used(self, obj):
        return getattr(obj, "full_days_used", 0)

    def get_half_days_used(self, obj):
        return getattr(obj, "half_days_used", 0)

    def get_full_available(self, obj):
        return obj.full_entitlement + obj.adjustment_full_days - self.get_full_days_used(obj)

    def get_half_available(self, obj):
        return obj.half_entitlement + obj.adjustment_half_days - self.get_half_days_used(obj)

    def get_period(self, obj):
        return f"{obj.year}-{obj.month:02d}"

    def to_representation(self, instance):
        attach_usage(instance)
        return super().to_representation(instance)


class LeaveRequestSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)
    reviewed_by = UserSummarySerializer(read_only=True)
    leave_type_display = serializers.CharField(source="get_leave_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    half_day_period_display = serializers.CharField(source="get_half_day_period_display", read_only=True)
    user_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = LeaveRequest
        fields = (
            "id", "user", "user_id", "leave_type", "leave_type_display", "start_date",
            "end_date", "half_day_period", "half_day_period_display", "days", "reason",
            "status", "status_display", "reviewed_by", "reviewed_at", "review_note",
            "created_at", "updated_at",
        )
        read_only_fields = (
            "days", "status", "reviewed_by", "reviewed_at", "review_note",
            "created_at", "updated_at",
        )

    def _target_user(self):
        request = self.context.get("request")
        user_id = self.initial_data.get("user_id")
        if user_id and request and user_has_any_perm(request.user, "leaves.approve_leave"):
            return User.objects.filter(pk=user_id).first()
        return request.user if request else None

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        leave_type = attrs.get("leave_type", getattr(self.instance, "leave_type", None))
        period = attrs.get("half_day_period", getattr(self.instance, "half_day_period", ""))

        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "End date cannot be before start date."})
        if start and end and (end - start).days > 90:
            raise serializers.ValidationError({"end_date": "A single leave request cannot exceed 90 days."})
        if leave_type == LeaveRequest.Type.HALF_DAY:
            if start != end:
                raise serializers.ValidationError({"end_date": "A half-day leave must start and end on the same date."})
            if not period:
                raise serializers.ValidationError({"half_day_period": "Select which half of the day."})
        else:
            attrs["half_day_period"] = ""
        if attrs.get("reason") and len(attrs["reason"].strip()) < 10:
            raise serializers.ValidationError({"reason": "Please describe the reason in at least 10 characters."})

        user = self._target_user()
        if user and start and end and leave_type:
            overlaps = LeaveRequest.objects.filter(
                user=user,
                status__in=[LeaveRequest.Status.PENDING, LeaveRequest.Status.APPROVED],
                start_date__lte=end,
                end_date__gte=start,
            )
            if self.instance:
                overlaps = overlaps.exclude(pk=self.instance.pk)
            if overlaps.exists():
                raise serializers.ValidationError(
                    {"start_date": "This period overlaps an existing pending or approved leave."}
                )
            try:
                check_availability(user, leave_type, start, end)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"detail": exc.messages[0]})
        return attrs

    def create(self, validated_data):
        validated_data.pop("user_id", None)
        user = self._target_user()
        if not user:
            raise serializers.ValidationError({"user_id": "User not found."})
        return LeaveRequest.objects.create(user=user, **validated_data)


class ReviewLeaveSerializer(serializers.Serializer):
    note = serializers.CharField(required=False, allow_blank=True, default="")
