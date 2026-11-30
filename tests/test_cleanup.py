import uuid
from datetime import timedelta
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from wagtail_jira_support.models import SupportSubmission


@override_settings(WAGTAIL_JIRA_SUPPORT={"SUBMISSION_RETENTION_DAYS": 7})
class CleanupTests(TestCase):
    def setUp(self):
        self.now = timezone.now()

    def create_submission(self, *, updated_days=10, expired_days=9, **kwargs):
        submission = SupportSubmission.objects.create(
            id=uuid.uuid4(),
            user_id="42",
            service_desk_id="12",
            request_type_id="100",
            expires_at=self.now - timedelta(days=expired_days),
            **kwargs,
        )
        SupportSubmission.objects.filter(pk=submission.pk).update(
            updated_at=self.now - timedelta(days=updated_days),
        )
        return submission

    def cleanup(self, **kwargs):
        output = StringIO()
        call_command("cleanup_jira_submissions", stdout=output, **kwargs)
        return output.getvalue()

    def test_all_old_statuses_deleted(self):
        for status in SupportSubmission.Status.values:
            self.create_submission(status=status)
        self.assertIn("Deleted 3", self.cleanup())
        self.assertFalse(SupportSubmission.objects.exists())

    def test_recent_records_retained(self):
        self.create_submission(updated_days=1)
        self.create_submission(expired_days=1)
        self.create_submission(expired_days=-1)
        self.assertIn("Deleted 0", self.cleanup())
        self.assertEqual(SupportSubmission.objects.count(), 3)

    def test_dry_run(self):
        self.create_submission()
        self.assertIn("Dry run: 1", self.cleanup(dry_run=True))
        self.assertEqual(SupportSubmission.objects.count(), 1)

    @override_settings(WAGTAIL_JIRA_SUPPORT={"SUBMISSION_RETENTION_DAYS": 14})
    def test_custom_retention(self):
        self.create_submission()
        self.create_submission(updated_days=16, expired_days=15)
        self.assertIn("Deleted 1", self.cleanup())
        self.assertEqual(SupportSubmission.objects.count(), 1)

    def test_empty_database(self):
        self.assertIn("Deleted 0", self.cleanup())

    def test_invalid_retention_is_rejected(self):
        self.create_submission()
        self.create_submission(expired_days=-1)

        for value in (0, -1, -30, True, False, None, "7", 7.5):
            with (
                self.subTest(value=value),
                override_settings(
                    WAGTAIL_JIRA_SUPPORT={
                        "SUBMISSION_RETENTION_DAYS": value,
                    }
                ),
                self.assertRaisesMessage(
                    CommandError,
                    "SUBMISSION_RETENTION_DAYS must be a positive integer.",
                ),
            ):
                self.cleanup()

            self.assertEqual(
                SupportSubmission.objects.count(),
                2,
            )

    def test_invalid_retention_is_rejected_in_dry_run(self):
        self.create_submission()

        with (
            override_settings(
                WAGTAIL_JIRA_SUPPORT={
                    "SUBMISSION_RETENTION_DAYS": -1,
                }
            ),
            self.assertRaisesMessage(
                CommandError,
                "SUBMISSION_RETENTION_DAYS must be a positive integer.",
            ),
        ):
            self.cleanup(dry_run=True)

        self.assertEqual(
            SupportSubmission.objects.count(),
            1,
        )
