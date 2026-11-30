from typing import ClassVar

from django.db import models


class SupportSubmission(models.Model):
    """Track support submissions and prevent duplicate Jira requests."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        COMPLETED = "completed", "Completed"
        UNCERTAIN = "uncertain", "Uncertain"

    id = models.UUIDField(
        primary_key=True,
        editable=False,
    )

    user_id = models.CharField(
        max_length=255,
        editable=False,
    )

    service_desk_id = models.CharField(
        max_length=32,
        editable=False,
    )

    request_type_id = models.CharField(
        max_length=32,
        editable=False,
    )

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )

    issue_key = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    portal_url = models.URLField(
        max_length=2048,
        blank=True,
        default="",
    )

    service_desk_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    request_type_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    application_name = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
        db_index=True,
    )

    expires_at = models.DateTimeField(
        db_index=True,
        editable=False,
    )

    class Meta:
        verbose_name = "Support submission"
        verbose_name_plural = "Support submissions"
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=models.Q(
                    status__in=[
                        "pending",
                        "completed",
                        "uncertain",
                    ],
                ),
                name="jira_support_valid_status",
            ),
        ]

    def __str__(self):
        return self.issue_key or str(self.pk)
