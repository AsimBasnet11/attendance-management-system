from decimal import Decimal

from django.utils import timezone
from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserSummarySerializer
from apps.core.permissions import user_has_any_perm
from apps.projects.models import Project, ProjectAssignment

from .models import WorkLog


class WorkLogProjectSerializer(serializers.ModelSerializer):
    class Meta:
        model = Project
        fields = ("id", "code", "name", "status")


class WorkLogSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)
    project = WorkLogProjectSerializer(read_only=True)
    project_id = serializers.IntegerField(write_only=True)
    user_id = serializers.IntegerField(write_only=True, required=False)

    class Meta:
        model = WorkLog
        fields = (
            "id", "user", "user_id", "project", "project_id", "date", "hours",
            "description", "created_at", "updated_at",
        )
        read_only_fields = ("created_at", "updated_at")

    def _target_user(self):
        if self.instance is not None:
            return self.instance.user
        request = self.context.get("request")
        user_id = self.initial_data.get("user_id")
        if user_id and request and user_has_any_perm(request.user, "worklogs.manage_worklogs"):
            return User.objects.filter(pk=user_id, is_active=True).first()
        return request.user if request else None

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError("Work logs cannot be recorded for a future date.")
        return value

    def validate_hours(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError("Hours must be greater than zero.")
        if value > 24:
            raise serializers.ValidationError("Hours cannot exceed 24 in a day.")
        return value.quantize(Decimal("0.01"))

    def validate_description(self, value):
        if not value or len(value.strip()) < 10:
            raise serializers.ValidationError("Describe the completed work in at least 10 characters.")
        return value.strip()

    def validate(self, attrs):
        request = self.context.get("request")
        user = self._target_user()
        project_id = attrs.get("project_id", getattr(self.instance, "project_id", None))
        project = Project.objects.filter(pk=project_id).first()
        if not project:
            raise serializers.ValidationError({"project_id": "Project not found."})
        if project.status == Project.Status.COMPLETED:
            raise serializers.ValidationError({"project_id": "This project is completed; new work logs are closed."})

        if user:
            allowed = (
                project.manager_id == user.id
                or user_has_any_perm(user, "worklogs.manage_worklogs")
                or ProjectAssignment.objects.filter(
                    project=project, user=user, is_active=True
                ).exists()
            )
            if not allowed:
                raise serializers.ValidationError(
                    {"project_id": "You are not assigned to this project."}
                )

        date_value = attrs.get("date", getattr(self.instance, "date", None))
        if user and date_value:
            duplicate = WorkLog.objects.filter(user=user, project=project, date=date_value)
            if self.instance:
                duplicate = duplicate.exclude(pk=self.instance.pk)
            if duplicate.exists():
                raise serializers.ValidationError(
                    {"detail": "A work log for this project already exists on this date. Edit that entry instead."}
                )

            hours = attrs.get("hours", getattr(self.instance, "hours", Decimal("0")))
            same_day = WorkLog.objects.filter(user=user, date=date_value)
            if self.instance:
                same_day = same_day.exclude(pk=self.instance.pk)
            already = sum((log.hours for log in same_day), Decimal("0"))
            if already + hours > Decimal("24"):
                raise serializers.ValidationError(
                    {"hours": f"Total logged hours for this date would exceed 24 (already {already}h)."}
                )

        attrs["project"] = project
        attrs.pop("project_id", None)
        attrs.pop("user_id", None)
        return attrs

    def create(self, validated_data):
        user = self._target_user()
        if not user:
            raise serializers.ValidationError({"user_id": "User not found."})
        return WorkLog.objects.create(user=user, **validated_data)
