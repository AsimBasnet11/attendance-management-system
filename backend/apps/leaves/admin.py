from django.contrib import admin

from .models import LeaveBalance, LeaveRequest


@admin.register(LeaveBalance)
class LeaveBalanceAdmin(admin.ModelAdmin):
    list_display = ("user", "year", "month", "full_entitlement", "half_entitlement", "adjustment_full_days", "adjustment_half_days")
    list_filter = ("year", "month")
    search_fields = ("user__username", "user__employee_code", "user__first_name", "user__last_name")
    autocomplete_fields = ("user",)


@admin.register(LeaveRequest)
class LeaveRequestAdmin(admin.ModelAdmin):
    list_display = ("user", "leave_type", "start_date", "end_date", "days", "status", "reviewed_by")
    list_filter = ("status", "leave_type", "start_date")
    search_fields = ("user__username", "user__employee_code", "reason")
    autocomplete_fields = ("user", "reviewed_by")
