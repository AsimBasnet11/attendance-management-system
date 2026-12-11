from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path

def home(request):
    return JsonResponse({
        "status": "success",
        "message": "Attendance Management System API is running",
        "version": "1.0",
    })

urlpatterns = [
    path("", home, name="home"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("apps.accounts.urls_auth")),
    path("api/", include("apps.accounts.urls")),
    path("api/attendance/", include("apps.attendance.urls")),
    path("api/", include("apps.leaves.urls")),
    path("api/", include("apps.projects.urls")),
    path("api/", include("apps.worklogs.urls")),
    path("api/", include("apps.core.urls")),
]


def health(request):
    return JsonResponse({"status": "ok", "service": "attendance-management-system"})


urlpatterns += [path("api/health/", health)]
