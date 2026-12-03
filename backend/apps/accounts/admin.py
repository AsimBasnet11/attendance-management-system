from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import Role, User


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "is_system", "user_count")
    search_fields = ("name", "slug")
    filter_horizontal = ("permissions",)

    def user_count(self, obj):
        return obj.users.count()


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = (
        "username", "employee_code", "get_full_name", "email", "role", "is_active"
    )
    list_filter = ("role", "is_active", "department")
    search_fields = ("username", "employee_code", "first_name", "last_name", "email")
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "Employment",
            {"fields": ("employee_code", "role", "phone", "department", "designation", "date_of_joining")},
        ),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("Employment", {"fields": ("email", "employee_code", "role")}),
    )
