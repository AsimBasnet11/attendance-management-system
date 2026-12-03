from django.contrib import admin

from .models import Project, ProjectAssignment


class ProjectAssignmentInline(admin.TabularInline):
    model = ProjectAssignment
    extra = 0
    autocomplete_fields = ("user",)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "client", "status", "manager", "start_date", "end_date")
    list_filter = ("status",)
    search_fields = ("code", "name", "client")
    autocomplete_fields = ("manager", "created_by")
    inlines = [ProjectAssignmentInline]


@admin.register(ProjectAssignment)
class ProjectAssignmentAdmin(admin.ModelAdmin):
    list_display = ("project", "user", "project_role", "is_active", "assigned_on")
    list_filter = ("is_active", "project")
    search_fields = ("project__name", "user__username", "user__employee_code")
    autocomplete_fields = ("project", "user", "assigned_by")
