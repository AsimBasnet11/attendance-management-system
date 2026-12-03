from django.contrib import admin

from .models import WorkLog


@admin.register(WorkLog)
class WorkLogAdmin(admin.ModelAdmin):
    list_display = ("user", "project", "date", "hours")
    list_filter = ("project", "date")
    search_fields = ("user__username", "user__employee_code", "description", "project__name")
    autocomplete_fields = ("user", "project")
