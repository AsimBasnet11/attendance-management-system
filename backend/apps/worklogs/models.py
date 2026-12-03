from decimal import Decimal

from django.conf import settings
from django.db import models

from apps.projects.models import Project


class WorkLog(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="work_logs"
    )
    project = models.ForeignKey(Project, on_delete=models.PROTECT, related_name="work_logs")
    date = models.DateField()
    hours = models.DecimalField(max_digits=4, decimal_places=2, default=Decimal("0.00"))
    description = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "project", "date"], name="unique_worklog_per_user_project_day"
            ),
        ]
        indexes = [
            models.Index(fields=["user", "date"]),
            models.Index(fields=["project", "date"]),
        ]
        permissions = [
            ("view_all_worklogs", "Can view work logs of all users"),
            ("manage_worklogs", "Can edit or delete work logs of any user"),
        ]

    def __str__(self):
        return f"{self.user} {self.date} {self.project.code} ({self.hours}h)"
