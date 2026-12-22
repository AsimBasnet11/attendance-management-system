from django.contrib.auth.models import Permission
from django.db.models import Count
from django.db.models.deletion import ProtectedError
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.core.permissions import require_perm

from .models import Role, User
from .serializers import (
    ActiveUserTokenRefreshSerializer,
    AdminSetPasswordSerializer,
    ChangePasswordSerializer,
    blacklist_user_refresh_tokens,
    LoginSerializer,
    MeSerializer,
    PermissionSerializer,
    RoleSerializer,
    UserSerializer,
)

PERMISSION_APPS = {
    "accounts": "Users & Roles",
    "attendance": "Attendance",
    "leaves": "Leave",
    "projects": "Projects",
    "worklogs": "Work Logs",
}


def tokens_for(user):
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


class RefreshView(TokenRefreshView):
    serializer_class = ActiveUserTokenRefreshSerializer


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        return Response(
            {**tokens_for(user), "user": MeSerializer(user).data},
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh = request.data.get("refresh")
        if not refresh:
            return Response(
                {"detail": "A refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        try:
            RefreshToken(refresh).blacklist()
        except TokenError:
            pass
        return Response({"detail": "Signed out successfully."})


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(MeSerializer(request.user).data)

    def patch(self, request):
        allowed = ("first_name", "last_name", "phone", "email")
        data = {k: v for k, v in request.data.items() if k in allowed}
        serializer = MeSerializer(request.user, data=data, partial=True, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"detail": "Password updated successfully."})


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.select_related("role").prefetch_related(
        "role__permissions__content_type",
        "user_permissions__content_type",
        "groups__permissions__content_type",
    )
    serializer_class = UserSerializer
    filterset_fields = ["role", "is_active", "department"]
    search_fields = ["username", "first_name", "last_name", "email", "employee_code", "department", "designation"]
    ordering_fields = ["first_name", "employee_code", "date_joined", "username"]
    ordering = ["first_name", "last_name"]

    def get_permissions(self):
        if self.action in ("set_password",):
            perms = ("accounts.manage_roles",)
        elif self.action in ("create",):
            perms = ("accounts.add_user",)
        elif self.action in ("update", "partial_update"):
            perms = ("accounts.change_user",)
        elif self.action in ("destroy",):
            perms = ("accounts.delete_user",)
        else:
            perms = ("accounts.view_user",)
        return [require_perm(*perms)()]

    def perform_destroy(self, instance):
        if instance.pk == self.request.user.pk:
            raise ValidationError({"detail": "You cannot delete your own account."})
        instance.delete()

    @action(detail=True, methods=["post"], url_path="set-password")
    def set_password(self, request, pk=None):
        user = self.get_object()
        serializer = AdminSetPasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])
        blacklist_user_refresh_tokens(user)
        return Response({"detail": "Password updated successfully."})


class RoleViewSet(viewsets.ModelViewSet):
    queryset = Role.objects.prefetch_related("permissions__content_type").annotate(users_count=Count("users"))
    serializer_class = RoleSerializer
    search_fields = ["name", "description"]
    ordering = ["name"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [require_perm("accounts.view_role", "accounts.manage_roles")()]
        return [require_perm("accounts.manage_roles")()]

    def perform_destroy(self, instance):
        if instance.is_system:
            raise ValidationError({"detail": "System roles cannot be deleted."})
        try:
            instance.delete()
        except ProtectedError:
            raise ValidationError(
                {"detail": "This role is assigned to users and cannot be deleted."}
            )


class PermissionListView(APIView):
    permission_classes = [require_perm("accounts.manage_roles", "accounts.view_role")]

    def get(self, request):
        perms = Permission.objects.select_related("content_type").filter(
            content_type__app_label__in=PERMISSION_APPS.keys()
        ).order_by("content_type__app_label", "codename")

        grouped = {}
        for perm in perms:
            app = perm.content_type.app_label
            grouped.setdefault(
                app,
                {"app": app, "label": PERMISSION_APPS.get(app, app.title()), "permissions": []},
            )
            grouped[app]["permissions"].append(
                PermissionSerializer(
                    {
                        "id": perm.id,
                        "codename": f"{app}.{perm.codename}",
                        "name": perm.name,
                        "app": app,
                    }
                ).data
            )
        return Response({"results": list(grouped.values())})
