from django.utils import timezone
from rest_framework import serializers

from apps.accounts.serializers import UserSummarySerializer

from .models import Attendance, AttendanceCorrection


class AttendanceSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)
    user_id = serializers.IntegerField(write_only=True, required=False)
    total_work_hours = serializers.SerializerMethodField()
    total_break_hours = serializers.SerializerMethodField()

    class Meta:
        model = Attendance
        fields = (
            "id", "user", "user_id", "date", "check_in", "check_out",
            "break_in", "break_out", "total_work_minutes", "total_break_minutes",
            "total_work_hours", "total_break_hours", "status", "source", "note",
            "created_at", "updated_at",
        )
        read_only_fields = (
            "total_work_minutes", "total_break_minutes", "created_at", "updated_at",
        )

    def get_total_work_hours(self, obj):
        return round((obj.total_work_minutes or 0) / 60, 2)

    def get_total_break_hours(self, obj):
        return round((obj.total_break_minutes or 0) / 60, 2)

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Attendance cannot be recorded for a future date.")
        return value

    def validate(self, attrs):
        check_in = attrs.get("check_in", getattr(self.instance, "check_in", None))
        check_out = attrs.get("check_out", getattr(self.instance, "check_out", None))
        break_in = attrs.get("break_in", getattr(self.instance, "break_in", None))
        break_out = attrs.get("break_out", getattr(self.instance, "break_out", None))
        if check_in and check_out and check_out < check_in:
            raise serializers.ValidationError({"check_out": "Check-out cannot be before check-in."})
        if break_in and break_out and break_out < break_in:
            raise serializers.ValidationError({"break_out": "Break-out cannot be before break-in."})
        if break_in and not check_in:
            raise serializers.ValidationError({"break_in": "A check-in time is required before a break."})
        return attrs

    def update(self, instance, validated_data):
        # Manual break-pair edits are authoritative: drop the accumulated
        # total so Attendance.calculate() recomputes from the pair instead
        # of keeping a stale, larger legacy total (max semantics).
        if "break_in" in validated_data or "break_out" in validated_data:
            instance.total_break_minutes = 0
        return super().update(instance, validated_data)


class AttendanceCorrectionSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)
    reviewed_by = UserSummarySerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = AttendanceCorrection
        fields = (
            "id", "user", "date", "requested_check_in", "requested_check_out",
            "reason", "status", "status_display", "reviewed_by", "reviewed_at",
            "review_note", "attendance", "created_at", "updated_at",
        )
        read_only_fields = (
            "status", "reviewed_by", "reviewed_at", "review_note", "attendance",
            "created_at", "updated_at",
        )

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Corrections cannot be requested for a future date.")
        return value

    def validate_reason(self, value):
        if not value or len(value.strip()) < 10:
            raise serializers.ValidationError("Please provide a reason of at least 10 characters.")
        return value.strip()

    def validate(self, attrs):
        check_in = attrs.get("requested_check_in")
        check_out = attrs.get("requested_check_out")
        if not check_in and not check_out:
            raise serializers.ValidationError(
                "Provide a corrected check-in time, check-out time, or both."
            )
        if check_in and check_out and check_out < check_in:
            raise serializers.ValidationError(
                {"requested_check_out": "Check-out cannot be before check-in."}
            )
        request = self.context.get("request")
        date_value = attrs.get("date")
        if request and request.user and date_value:
            exists = AttendanceCorrection.objects.filter(
                user=request.user, date=date_value, status=AttendanceCorrection.Status.PENDING
            )
            if self.instance:
                exists = exists.exclude(pk=self.instance.pk)
            if exists.exists():
                raise serializers.ValidationError(
                    {"date": "A pending correction already exists for this date."}
                )
        return attrs


class ReviewCorrectionSerializer(serializers.Serializer):
    note = serializers.CharField(required=False, allow_blank=True, default="")
