from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AttendanceCorrectionViewSet, AttendanceViewSet

router = DefaultRouter()
router.register("records", AttendanceViewSet, basename="attendance")
router.register("corrections", AttendanceCorrectionViewSet, basename="correction")

urlpatterns = [path("", include(router.urls))]
