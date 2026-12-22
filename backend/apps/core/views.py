from datetime import timedelta

from django.db.models import Count, Q, Sum
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.attendance.models import Attendance, AttendanceCorrection
from apps.leaves.models import LeaveBalance, LeaveRequest
from apps.leaves.services import attach_usage
from apps.projects.models import Project
from apps.worklogs.models import WorkLog

from .permissions import user_has_any_perm
from .utils import month_bounds, today


class DashboardSummaryView(APIView):
    """Role-aware dashboard payload. Sections the user cannot access are omitted."""

    def get(self, request):
        user = request.user
        day = today()
        month_start, month_end = month_bounds(day)
        week_start = day - timedelta(days=day.weekday())

        own_today = Attendance.objects.filter(user=user, date=day).first()
        month_records = Attendance.objects.filter(
            user=user, date__gte=month_start, date__lt=month_end
        )
        month_agg = month_records.aggregate(
            minutes=Sum("total_work_minutes"),
            break_minutes=Sum("total_break_minutes"),
            present=Count("id", filter=Q(status__in=["present", "half_day"])),
        )

        balance = LeaveBalance.objects.filter(
            user=user, year=day.year, month=day.month
        ).first()
        if balance:
            balance = attach_usage(balance)
        leave_balance = None
        if balance:
            leave_balance = {
                "full_available": balance.full_available,
                "half_available": balance.half_available,
                "full_used": balance.full_days_used,
                "half_used": balance.half_days_used,
            }

        payload = {
            "date": day.isoformat(),
            "me": {
                "id": user.id,
                "full_name": user.get_full_name() or user.username,
                "role": user.role.name if user.role else "Unassigned",
                "employee_code": user.employee_code,
            },
            "my_attendance_today": _attendance_payload(own_today),
            "my_month": {
                "work_minutes": month_agg["minutes"] or 0,
                "break_minutes": month_agg["break_minutes"] or 0,
                "present_days": month_agg["present"] or 0,
                "records": month_records.count(),
            },
            "my_leave_balance": leave_balance,
            "my_pending_corrections": AttendanceCorrection.objects.filter(
                user=user, status="pending"
            ).count(),
            "my_pending_leaves": LeaveRequest.objects.filter(
                user=user, status="pending"
            ).count(),
            "my_week_worklog_hours": round(
                float(
                    WorkLog.objects.filter(
                        user=user, date__gte=week_start, date__lte=day
                    ).aggregate(total=Sum("hours"))["total"]
                    or 0
                ),
                2,
            ),
            "permissions": user.permission_codenames,
        }

        if user_has_any_perm(user, "attendance.view_all_attendance"):
            payload["team_attendance_today"] = {
                "present": Attendance.objects.filter(
                    date=day, status__in=["present", "half_day"]
                ).count(),
                "on_leave": Attendance.objects.filter(date=day, status="on_leave").count(),
                "total_active_users": User.objects.filter(is_active=True).count(),
            }
            payload["pending_corrections"] = AttendanceCorrection.objects.filter(
                status="pending"
            ).count()

        if user_has_any_perm(user, "leaves.view_all_leave"):
            payload["pending_leaves"] = LeaveRequest.objects.filter(status="pending").count()

        if user_has_any_perm(user, "worklogs.view_all_worklogs"):
            payload["team_week_worklog_hours"] = round(
                float(
                    WorkLog.objects.filter(date__gte=week_start, date__lte=day)
                    .aggregate(total=Sum("hours"))["total"]
                    or 0
                ),
                2,
            )

        if user_has_any_perm(user, "projects.view_project"):
            qs = Project.objects.all()
            if not user_has_any_perm(user, "projects.view_all_projects"):
                qs = qs.filter(assignments__user=user, assignments__is_active=True)
            payload["projects"] = {
                "active": qs.filter(status="active").distinct().count(),
                "total": qs.distinct().count(),
            }

        if user_has_any_perm(user, "accounts.view_user"):
            payload["user_stats"] = {
                "total": User.objects.count(),
                "active": User.objects.filter(is_active=True).count(),
            }

        return Response(payload)


def _attendance_payload(record):
    if not record:
        return None
    return {
        "id": record.id,
        "date": record.date.isoformat(),
        "check_in": record.check_in.strftime("%H:%M") if record.check_in else None,
        "check_out": record.check_out.strftime("%H:%M") if record.check_out else None,
        "break_in": record.break_in.strftime("%H:%M") if record.break_in else None,
        "break_out": record.break_out.strftime("%H:%M") if record.break_out else None,
        "total_work_minutes": record.total_work_minutes,
        "total_break_minutes": record.total_break_minutes,
        "status": record.status,
    }
