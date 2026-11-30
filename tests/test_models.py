import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from wagtail_jira_support.models import SupportSubmission


class SupportSubmissionModelTests(TestCase):
    def setUp(self):
        self.submission_id = uuid.uuid4()
        self.expires_at = timezone.now() + timedelta(days=1)

    def create_submission(self, **overrides):
        values = {
            "id": self.submission_id,
            "expires_at": self.expires_at,
            "user_id": "42",
            "service_desk_id": "12",
            "request_type_id": "100",
        }

        values.update(overrides)

        return SupportSubmission.objects.create(**values)

    def test_create_submission(self):
        submission = self.create_submission()

        self.assertEqual(submission.pk, self.submission_id)
        self.assertEqual(submission.user_id, "42")
        self.assertEqual(submission.service_desk_id, "12")
        self.assertEqual(submission.request_type_id, "100")

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.PENDING,
        )

        self.assertEqual(submission.issue_key, "")
        self.assertEqual(submission.portal_url, "")
        self.assertEqual(submission.service_desk_name, "")
        self.assertEqual(submission.request_type_name, "")
        self.assertEqual(submission.application_name, "")

        self.assertIsNotNone(submission.created_at)
        self.assertIsNotNone(submission.updated_at)
        submission.refresh_from_db()
        self.assertEqual(submission.expires_at, self.expires_at)

    def test_duplicate_submission_id_is_rejected(self):
        self.create_submission()

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_submission()

        self.assertEqual(
            SupportSubmission.objects.count(),
            1,
        )

    def test_independent_submission_ids_are_allowed(self):
        self.create_submission()
        self.create_submission(id=uuid.uuid4())

        self.assertEqual(
            SupportSubmission.objects.count(),
            2,
        )

    def test_invalid_status_is_rejected(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_submission(status="invalid")

        self.assertFalse(SupportSubmission.objects.exists())

    def test_supported_statuses(self):
        for status in SupportSubmission.Status.values:
            with self.subTest(status=status):
                submission = self.create_submission(
                    id=uuid.uuid4(),
                    status=status,
                )

                submission.refresh_from_db()

                self.assertEqual(
                    submission.status,
                    status,
                )

    def test_completed_submission(self):
        submission = self.create_submission()

        submission.status = SupportSubmission.Status.COMPLETED
        submission.issue_key = "WD-123"
        submission.portal_url = (
            "https://example.atlassian.net/servicedesk/customer/portal/12/WD-123"
        )
        submission.service_desk_name = "Website Development"
        submission.request_type_name = "Report a problem"
        submission.application_name = "Example Website"

        submission.save()
        submission.refresh_from_db()

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.COMPLETED,
        )

        self.assertEqual(submission.issue_key, "WD-123")

        self.assertEqual(
            submission.service_desk_name,
            "Website Development",
        )

        self.assertEqual(
            submission.request_type_name,
            "Report a problem",
        )

        self.assertEqual(
            submission.application_name,
            "Example Website",
        )

    def test_string_representation_without_issue_key(self):
        submission = self.create_submission()

        self.assertEqual(
            str(submission),
            str(self.submission_id),
        )

    def test_string_representation_with_issue_key(self):
        submission = self.create_submission(
            status=SupportSubmission.Status.COMPLETED,
            issue_key="WD-123",
        )

        self.assertEqual(str(submission), "WD-123")

    def test_uuid_user_identifier(self):
        user_id = str(uuid.uuid4())

        submission = self.create_submission(
            user_id=user_id,
        )

        submission.refresh_from_db()

        self.assertEqual(submission.user_id, user_id)
