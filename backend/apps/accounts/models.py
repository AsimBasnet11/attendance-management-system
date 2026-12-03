from django.contrib.auth.models import AbstractUser, Permission, UserManager as DjangoUserManager
from django.db import models


class Role(models.Model):
    """A configurable bundle of permissions assigned to users."""

    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=60, unique=True)
    description = models.CharField(max_length=255, blank=True)
    is_system = models.BooleanField(
        default=False, help_text="System roles cannot be deleted."
    )
    permissions = models.ManyToManyField(
        Permission, blank=True, related_name="roles"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        permissions = [("manage_roles", "Can manage roles and permissions")]

    def __str__(self):
        return self.name


class UserManager(DjangoUserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields.get("employee_code"):
            extra_fields["employee_code"] = self._next_employee_code()
        return super().create_superuser(username, email, password, **extra_fields)

    def _next_employee_code(self):
        last = (
            User.objects.filter(employee_code__startswith="EMP")
            .order_by("-id")
            .values_list("employee_code", flat=True)
            .first()
        )
        if last and last[3:].isdigit():
            return f"EMP{int(last[3:]) + 1:04d}"
        return f"EMP{User.objects.count() + 1:04d}"


class User(AbstractUser):
    email = models.EmailField(unique=True)
    employee_code = models.CharField(max_length=20, unique=True)
    role = models.ForeignKey(
        Role, null=True, blank=True, on_delete=models.PROTECT, related_name="users"
    )
    phone = models.CharField(max_length=20, blank=True)
    department = models.CharField(max_length=80, blank=True)
    designation = models.CharField(max_length=80, blank=True)
    date_of_joining = models.DateField(null=True, blank=True)

    objects = UserManager()

    REQUIRED_FIELDS = ["email", "employee_code"]

    class Meta:
        ordering = ["first_name", "last_name", "username"]

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.employee_code})"

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        super().save(*args, **kwargs)

    def get_all_permissions(self, obj=None):
        if not self.is_active:
            return set()
        perms = super().get_all_permissions(obj)
        if self.role_id:
            role_perms = self.role.permissions.select_related("content_type").all()
            perms = perms | {
                f"{p.content_type.app_label}.{p.codename}" for p in role_perms
            }
        return perms

    def has_perm(self, perm, obj=None):
        # Resolve role permissions directly: Django's ModelBackend caches the
        # base user/group permissions and would ignore the role M2M otherwise.
        if self.is_active and self.is_superuser:
            return True
        return self.is_active and perm in self.get_all_permissions()

    @property
    def permission_codenames(self):
        if self.is_superuser:
            return sorted(
                f"{p.content_type.app_label}.{p.codename}"
                for p in Permission.objects.select_related("content_type")
            )
        return sorted(self.get_all_permissions())

    @property
    def role_name(self):
        return self.role.name if self.role_id else "Unassigned"
