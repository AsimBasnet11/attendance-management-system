from django.contrib import admin

from .models import Attendance, AttendanceCorrection


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("user", "date", "check_in", "check_out", "status", "total_work_minutes", "source")
    list_filter = ("status", "source", "date")
    search_fields = ("user__username", "user__employee_code", "user__first_name", "user__last_name")
    date_hierarchy = "date"
    autocomplete_fields = ("user",)


@admin.register(AttendanceCorrection)
class AttendanceCorrectionAdmin(admin.ModelAdmin):
    list_display = ("user", "date", "status", "reviewed_by", "created_at")
    list_filter = ("status", "date")
    search_fields = ("user__username", "user__employee_code", "reason")
    autocomplete_fields = ("user", "reviewed_by")
