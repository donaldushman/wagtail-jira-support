from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.db import connection, connections
from django.test import TransactionTestCase, override_settings

from wagtail_jira_support.models import SupportSubmission
from wagtail_jira_support.submissions import (
    claim_submission,
    create_submission_token,
    mark_submission_uncertain,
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
