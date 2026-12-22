from pathlib import Path

from django.conf import settings
from django.db import connection
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.urls import include, path, re_path
from django.contrib import admin


def _frontend_index():
    """Path to the built React entry page, or None when it has not been built."""
    index = Path(settings.FRONTEND_DIST_DIR) / "index.html"
    return index if index.is_file() else None


def _file_response(file_path, cache_control=None):
    response = FileResponse(open(file_path, "rb"))
    if cache_control:
        response.headers["Cache-Control"] = cache_control
    return response


def home(request):
    # Single-service production deployment: the site root is the React app.
    # Without a frontend build (API-only / local backend) keep the JSON banner.
    index = _frontend_index()
    if index is not None:
        return _file_response(index, cache_control="no-cache")
    return JsonResponse({
        "status": "success",
        "message": "Attendance Management System API is running",
        "version": "1.0",
    })


def health(request):
    """Liveness probe used by Render (healthCheckPath: /api/health/)."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        return JsonResponse(
            {"status": "error", "service": "attendance-management-system",
             "database": "unavailable"},
            status=503,
        )
    return JsonResponse({
        "status": "ok",
        "service": "attendance-management-system",
        "database": "ok",
    })


def serve_frontend(request, path=""):
    """Serve the built React SPA (and its hashed assets) for client routes."""
    dist = Path(settings.FRONTEND_DIST_DIR).resolve()
    index = _frontend_index()
    if index is None:
        raise Http404("Frontend build not found")
    if path.startswith(("api/", "admin/", "static/", "media/")):
        raise Http404

    # Static asset requests (e.g. assets/index-abc123.js): serve the real file.
    candidate = (dist / path).resolve() if path else index.resolve()
    if candidate.is_file() and candidate.is_relative_to(dist):
        if path.startswith("assets/"):
            # Vite hashes these filenames, so they can be cached forever.
            return _file_response(
                candidate,
                cache_control="public, max-age=31536000, immutable",
            )
        return _file_response(candidate)

    # A missing file-with-extension is a genuine 404, not a page route.
    if path and "." in Path(path).name:
        raise Http404

    # Everything else (/, /login, /attendance, ...) is a React Router route.
    return _file_response(index, cache_control="no-cache")


def api_not_found(request, exception=None):
    """Unmatched /api/ paths return the standard JSON error envelope."""
    if request.path.startswith("/api/"):
        return JsonResponse({"detail": "Not found.", "errors": None}, status=404)
    return HttpResponse("Not Found", status=404)


handler404 = api_not_found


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
    path("api/health/", health, name="health"),
]

# SPA fallback must stay last so every real API/admin route wins first.
urlpatterns += [re_path(r"^(?P<path>.*)$", serve_frontend)]
