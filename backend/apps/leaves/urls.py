from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import LeaveBalanceViewSet, LeaveRequestViewSet

router = DefaultRouter()
router.register("leaves", LeaveRequestViewSet, basename="leave")
router.register("leave-balances", LeaveBalanceViewSet, basename="leave-balance")

urlpatterns = [path("", include(router.urls))]
