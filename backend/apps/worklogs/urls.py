from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import WorkLogViewSet

router = DefaultRouter()
router.register("worklogs", WorkLogViewSet, basename="worklog")

urlpatterns = [path("", include(router.urls))]
