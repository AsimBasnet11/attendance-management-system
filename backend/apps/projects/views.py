from django.db.models import Prefetch
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from apps.accounts.models import User
from apps.accounts.serializers import UserSummarySerializer
from apps.core.permissions import require_perm, user_has_any_perm

from .models import Project, ProjectAssignment
from .serializers import (
    AssignMemberSerializer,
    ProjectAssignmentSerializer,
    ProjectSerializer,
)


class ProjectViewSet(viewsets.ModelViewSet):
    serializer_class = ProjectSerializer
    filterset_fields = ["status", "manager"]
    search_fields = ["code", "name", "client", "description"]
    ordering_fields = ["name", "code", "created_at", "start_date"]
    ordering = ["-created_at"]

    def get_queryset(self):
        qs = Project.objects.select_related("manager", "created_by").prefetch_related(
            Prefetch(
                "assignments",
                queryset=ProjectAssignment.objects.select_related(
                    "user", "user__role", "assigned_by", "assigned_by__role"
                ),
            )
        )
        if not user_has_any_perm(self.request.user, "projects.view_all_projects"):
            qs = qs.filter(
                assignments__user=self.request.user, assignments__is_active=True
            ).distinct()
        return qs

    def get_permissions(self):
        if self.action in ("create",):
            return [require_perm("projects.add_project")()]
        if self.action in ("update", "partial_update"):
            return [require_perm("projects.change_project")()]
        if self.action == "destroy":
            return [require_perm("projects.delete_project")()]
        if self.action in ("assign", "unassign"):
            return [require_perm("projects.assign_project")()]
        return [require_perm("projects.view_project")()]

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def destroy(self, request, *args, **kwargs):
        from django.db.models.deletion import ProtectedError

        try:
            return super().destroy(request, *args, **kwargs)
        except ProtectedError:
            raise ValidationError(
                {"detail": "This project has work logs and cannot be deleted. Archive it instead."}
            )

    @action(detail=True, methods=["get"])
    def assignments(self, request, pk=None):
        project = self.get_object()
        qs = project.assignments.select_related(
            "user", "user__role", "assigned_by", "assigned_by__role"
        ).filter(is_active=True)
        return Response(ProjectAssignmentSerializer(qs, many=True).data)

    @action(detail=True, methods=["post"])
    def assign(self, request, pk=None):
        project = self.get_object()
        serializer = AssignMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = User.objects.filter(pk=serializer.validated_data["user_id"], is_active=True).first()
        if not user:
            raise ValidationError({"user_id": "User not found or inactive."})

        assignment, created = ProjectAssignment.objects.get_or_create(
            project=project,
            user=user,
            defaults={
                "project_role": serializer.validated_data.get("project_role") or "Member",
                "assigned_by": request.user,
            },
        )
        if not created:
            assignment.is_active = True
            assignment.unassigned_on = None
            assignment.project_role = serializer.validated_data.get("project_role") or assignment.project_role
            assignment.assigned_by = request.user
            assignment.save()
        return Response(
            ProjectAssignmentSerializer(assignment).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    @action(detail=True, methods=["post"])
    def unassign(self, request, pk=None):
        project = self.get_object()
        serializer = AssignMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        assignment = ProjectAssignment.objects.filter(
            project=project, user_id=serializer.validated_data["user_id"], is_active=True
        ).first()
        if not assignment:
            raise ValidationError({"detail": "This user is not actively assigned to the project."})
        assignment.is_active = False
        assignment.unassigned_on = timezone.now()
        assignment.save()
        return Response({"detail": "Member removed from the project."})

    @action(detail=True, methods=["get"], url_path="available-users")
    def available_users(self, request, pk=None):
        project = self.get_object()
        assigned_ids = project.assignments.filter(is_active=True).values_list("user_id", flat=True)
        users = User.objects.filter(is_active=True).exclude(id__in=assigned_ids).order_by("first_name")
        return Response(UserSummarySerializer(users, many=True).data)
