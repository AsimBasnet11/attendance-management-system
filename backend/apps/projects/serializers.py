from rest_framework import serializers

from apps.accounts.models import User
from apps.accounts.serializers import UserSummarySerializer

from .models import Project, ProjectAssignment


class ProjectAssignmentSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)
    assigned_by = UserSummarySerializer(read_only=True)

    class Meta:
        model = ProjectAssignment
        fields = (
            "id", "project", "user", "project_role", "is_active",
            "assigned_by", "assigned_on", "unassigned_on",
        )
        read_only_fields = ("assigned_on", "unassigned_on")


class ProjectSerializer(serializers.ModelSerializer):
    manager = UserSummarySerializer(read_only=True)
    created_by = UserSummarySerializer(read_only=True)
    manager_id = serializers.IntegerField(write_only=True, required=False, allow_null=True)
    assignments = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Project
        fields = (
            "id", "code", "name", "description", "client", "status", "status_display",
            "start_date", "end_date", "manager", "manager_id", "created_by",
            "assignments", "member_count", "created_at", "updated_at",
        )
        read_only_fields = ("created_by", "created_at", "updated_at")

    def get_assignments(self, obj):
        active = [a for a in obj.assignments.all() if a.is_active]
        return ProjectAssignmentSerializer(active, many=True).data

    def get_member_count(self, obj):
        return sum(1 for a in obj.assignments.all() if a.is_active)

    def validate_code(self, value):
        value = value.strip().upper()
        qs = Project.objects.filter(code__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A project with this code already exists.")
        return value

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "End date cannot be before start date."})
        manager_id = attrs.get("manager_id")
        if manager_id:
            manager = User.objects.filter(pk=manager_id, is_active=True).first()
            if not manager:
                raise serializers.ValidationError({"manager_id": "Manager not found or inactive."})
            attrs["manager"] = manager
        attrs.pop("manager_id", None)
        return attrs


class AssignMemberSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    project_role = serializers.CharField(required=False, allow_blank=True, default="Member")
