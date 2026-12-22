from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken


class ActiveUserTokenRefreshSerializer(TokenRefreshSerializer):
    """Stock refresh flow, plus: deleted/inactive users cannot mint tokens."""

    def validate(self, attrs):
        token = RefreshToken(attrs["refresh"])
        user = User.objects.filter(id=token.payload.get("user_id")).first()
        if user is None or not user.is_active:
            raise AuthenticationFailed("User is inactive or deleted.")
        return super().validate(attrs)


def blacklist_user_refresh_tokens(user):
    """Revoke every outstanding refresh token for a user (post password change)."""
    outstanding = OutstandingToken.objects.filter(user=user, expires_at__gt=timezone.now())
    for token in outstanding:
        BlacklistedToken.objects.get_or_create(token=token)

from .models import Role, User


class RoleSerializer(serializers.ModelSerializer):
    permissions = serializers.SerializerMethodField()
    permission_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Role._meta.get_field("permissions").related_model.objects.all(),
        source="permissions",
        write_only=True,
        required=False,
    )
    users_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Role
        fields = (
            "id", "name", "slug", "description", "is_system",
            "permissions", "permission_ids", "users_count", "created_at",
        )
        read_only_fields = ("is_system", "created_at")

    def validate(self, attrs):
        if (
            self.instance
            and self.instance.is_system
            and "slug" in attrs
            and attrs["slug"] != self.instance.slug
        ):
            raise serializers.ValidationError(
                {"slug": "The slug of a system role cannot be changed."}
            )
        return attrs

    def get_permissions(self, obj):
        return sorted(
            f"{p.content_type.app_label}.{p.codename}"
            for p in obj.permissions.select_related("content_type").all()
        )


class PermissionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    codename = serializers.CharField()
    name = serializers.CharField()
    app = serializers.CharField()


class UserSummarySerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = ("id", "username", "employee_code", "full_name", "email", "role_name", "department", "designation")

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField()
    role_name = serializers.CharField(source="role.name", read_only=True, default=None)
    role = serializers.PrimaryKeyRelatedField(
        queryset=Role.objects.all(), required=False, allow_null=True
    )
    password = serializers.CharField(
        write_only=True, required=False, min_length=8, style={"input_type": "password"}
    )
    permissions = serializers.SerializerMethodField()
    email = serializers.EmailField()

    class Meta:
        model = User
        fields = (
            "id", "username", "email", "first_name", "last_name", "full_name",
            "employee_code", "role", "role_name", "phone", "department",
            "designation", "date_of_joining", "is_active", "is_superuser",
            "permissions", "password", "date_joined", "last_login",
        )
        read_only_fields = ("is_superuser", "date_joined", "last_login")
        extra_kwargs = {
            "employee_code": {"required": False, "allow_blank": True},
        }

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username

    def get_permissions(self, obj):
        return obj.permission_codenames

    def validate_email(self, value):
        value = value.strip().lower()
        qs = User.objects.filter(email__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("A user with this email already exists.")
        return value

    def validate_employee_code(self, value):
        value = (value or "").strip().upper()
        if not value:
            return value
        qs = User.objects.filter(employee_code__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This employee code is already in use.")
        return value

    def validate_username(self, value):
        value = value.strip()
        qs = User.objects.filter(username__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("This username is already taken.")
        return value

    def validate(self, attrs):
        request = self.context.get("request")
        actor = request.user if request else None
        if "role" in attrs and attrs.get("role") and actor and not actor.is_superuser:
            if not actor.has_perm("accounts.manage_roles"):
                raise serializers.ValidationError(
                    {"role": "You are not allowed to change user roles."}
                )
        if actor and self.instance and actor.pk == self.instance.pk:
            if attrs.get("is_active") is False:
                raise serializers.ValidationError(
                    {"is_active": "You cannot deactivate your own account."}
                )
            if "role" in attrs and attrs.get("role") != self.instance.role:
                raise serializers.ValidationError(
                    {"role": "You cannot change your own role."}
                )
        if not self.instance and not attrs.get("password"):
            raise serializers.ValidationError({"password": "A password is required."})
        if attrs.get("password"):
            validate_password(attrs["password"], self.instance)
        return attrs

    def _next_employee_code(self):
        index = User.objects.count() + 1
        while User.objects.filter(employee_code=f"EMP{index:04d}").exists():
            index += 1
        return f"EMP{index:04d}"

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("password")
        if not validated_data.get("employee_code"):
            validated_data["employee_code"] = self._next_employee_code()
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user

    @transaction.atomic
    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class MeSerializer(UserSerializer):
    class Meta(UserSerializer.Meta):
        pass


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        identifier = attrs["username"].strip()
        password = attrs["password"]
        user = authenticate(self.context.get("request"), username=identifier, password=password)

        if user is None and "@" in identifier:
            match = User.objects.filter(email__iexact=identifier).first()
            if match:
                user = authenticate(
                    self.context.get("request"), username=match.username, password=password
                )

        if user is None:
            raise serializers.ValidationError({"detail": "Invalid username or password."})
        if not user.is_active:
            raise serializers.ValidationError({"detail": "This account has been deactivated."})

        attrs["user"] = user
        return attrs


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_current_password(self, value):
        if not self.context["request"].user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, self.context["request"].user)
        return value

    def save(self):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        blacklist_user_refresh_tokens(user)
        return user


class AdminSetPasswordSerializer(serializers.Serializer):
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_new_password(self, value):
        validate_password(value, self.context["request"].user)
        return value
