from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.db import connection, connections
from django.test import TransactionTestCase, override_settings
from django.urls import reverse

from wagtail_jira_support.models import SupportSubmission
from wagtail_jira_support.submissions import (
    claim_submission,
    create_submission_token,
    mark_submission_uncertain,
    resolve_submission_token,
)

from .test_request_views import (
    REQUEST_TYPE,
    REQUEST_TYPE_FIELDS,
    SERVICE_DESK,
    VALID_FORM_DATA,
)
from .test_request_views import (
    VALID_CONFIG as VIEW_CONFIG,
)
from .test_submissions import VALID_CONFIG, make_user


@skipUnless(
    connection.vendor == "postgresql",
    "PostgreSQL is required for concurrency tests.",
)
@override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
class SubmissionConcurrencyTests(TransactionTestCase):
    def setUp(self):
        self.user = make_user()

        self.token = create_submission_token(
            self.user,
            "12",
            "100",
        )

    def claim(self):
        return claim_submission(
            user=make_user(),
            token=self.token,
            service_desk_id="12",
            request_type_id="100",
        )

    def test_concurrent_claims_create_only_one_submission(self):
        barrier = Barrier(2)

        def worker():
            try:
                barrier.wait(timeout=10)

                submission, created = self.claim()

                return submission.pk, created

            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(worker) for _ in range(2)]

            results = [future.result(timeout=30) for future in futures]

        self.assertEqual(
            results[0][0],
            results[1][0],
        )

        self.assertEqual(
            sum(created for _, created in results),
            1,
        )

        self.assertEqual(
            SupportSubmission.objects.count(),
            1,
        )

    def test_claim_is_visible_to_another_connection(self):
        submission, created = self.claim()

        self.assertTrue(created)
        self.assertFalse(connection.in_atomic_block)
        self.assertTrue(connection.get_autocommit())

        def worker():
            try:
                return SupportSubmission.objects.filter(
                    pk=submission.pk,
                    status=SupportSubmission.Status.PENDING,
                ).exists()

            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as executor:
            visible = executor.submit(worker).result(timeout=30)

        self.assertTrue(visible)

    def test_uncertain_submission_cannot_be_reclaimed(self):
        submission, created = self.claim()

        self.assertTrue(created)

        mark_submission_uncertain(submission)

        def worker():
            try:
                duplicate, created = self.claim()

                return duplicate.pk, duplicate.status, created

            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=1) as executor:
            pk, status, created = executor.submit(
                worker,
            ).result(timeout=30)

        self.assertFalse(created)
        self.assertEqual(pk, submission.pk)

        self.assertEqual(
            status,
            SupportSubmission.Status.UNCERTAIN,
        )

        self.assertEqual(
            SupportSubmission.objects.count(),
            1,
        )


@skipUnless(
    connection.vendor == "postgresql",
    "PostgreSQL is required for transaction integration tests.",
)
@override_settings(
    WAGTAIL_JIRA_SUPPORT={
        **VIEW_CONFIG,
        "SUBMISSION_ENABLED": True,
    }
)
class SupportSubmissionTransactionTests(TransactionTestCase):
    def setUp(self):
        self.assertTrue(
            connection.settings_dict["ATOMIC_REQUESTS"],
            "These tests require ATOMIC_REQUESTS=True.",
        )

        self.user = get_user_model().objects.create_user(
            username="editor",
            email="editor@example.com",
            password="test-password",
        )

        permission = Permission.objects.get(
            content_type__app_label="wagtailadmin",
            codename="access_admin",
        )

        self.user.user_permissions.add(permission)
        self.client.force_login(self.user)

        self.url = reverse(
            "wagtail_jira_support:request",
            args=[12, 100],
        )

        patcher = patch("wagtail_jira_support.views.JiraSupportService")

        self.service_class = patcher.start()
        self.addCleanup(patcher.stop)

        self.service = self.service_class.return_value

        self.service.get_service_desk_config.return_value = VIEW_CONFIG[
            "SERVICE_DESKS"
        ][0].copy()

        self.service.get_service_desks.return_value = [
            SERVICE_DESK,
        ]

        self.service.get_request_type.return_value = REQUEST_TYPE

        self.service.get_request_type_fields.return_value = REQUEST_TYPE_FIELDS

        self.result = {
            "issue_key": "WD-123",
            "issue_id": "12345",
            "portal_url": (
                "https://example.atlassian.net/servicedesk/customer/portal/12/WD-123"
            ),
        }

        self.service.submit_request.return_value = self.result

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        self.token = response.context["submission_token"]

        self.submission_id = resolve_submission_token(
            self.user,
            self.token,
        )["submission_id"]

        self.submission_data = {
            **VALID_FORM_DATA,
            "submission_token": self.token,
        }

        self.assertFalse(SupportSubmission.objects.exists())

    def test_submission_executes_outside_atomic_transaction(self):
        transaction_state = []

        def submit_request(**kwargs):
            transaction_state.append(
                (
                    connection.in_atomic_block,
                    connection.get_autocommit(),
                )
            )

            return self.result

        self.service.submit_request.side_effect = submit_request

        response = self.client.post(
            self.url,
            self.submission_data,
        )

        self.assertEqual(response.status_code, 302)

        self.service.submit_request.assert_called_once()

        self.assertEqual(
            transaction_state,
            [(False, True)],
        )

        submission = SupportSubmission.objects.get(
            pk=self.submission_id,
        )

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.COMPLETED,
        )

    def test_claim_is_committed_before_jira_submission(self):
        observed_statuses = []

        def read_submission_status():
            try:
                return (
                    SupportSubmission.objects.filter(
                        pk=self.submission_id,
                    )
                    .values_list("status", flat=True)
                    .first()
                )

            finally:
                connections.close_all()

        def submit_request(**kwargs):
            with ThreadPoolExecutor(max_workers=1) as executor:
                status = executor.submit(
                    read_submission_status,
                ).result(timeout=30)

            observed_statuses.append(status)

            return self.result

        self.service.submit_request.side_effect = submit_request

        response = self.client.post(
            self.url,
            self.submission_data,
        )

        self.assertEqual(response.status_code, 302)

        self.service.submit_request.assert_called_once()

        self.assertEqual(
            observed_statuses,
            [SupportSubmission.Status.PENDING],
        )

        submission = SupportSubmission.objects.get(
            pk=self.submission_id,
        )

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.COMPLETED,
        )

        self.assertEqual(submission.issue_key, "WD-123")

        # Replaying the original POST must not submit again.
        duplicate_response = self.client.post(
            self.url,
            self.submission_data,
        )

        self.assertEqual(duplicate_response.status_code, 302)
        self.assertEqual(duplicate_response.url, response.url)

        self.service.submit_request.assert_called_once()

        self.assertEqual(
            SupportSubmission.objects.count(),
            1,
        )
