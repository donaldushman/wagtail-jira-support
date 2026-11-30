import time
import uuid
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch

from django.core import signing
from django.db import DatabaseError, connection, transaction
from django.test import (
    SimpleTestCase,
    TestCase,
    TransactionTestCase,
    override_settings,
)

from wagtail_jira_support.exceptions import (
    JiraSubmissionStateError,
    JiraSubmissionTokenError,
)
from wagtail_jira_support.models import SupportSubmission
from wagtail_jira_support.submissions import (
    MAX_SUBMISSION_TOKEN_LENGTH,
    SUBMISSION_SALT,
    claim_submission,
    complete_submission,
    create_submission_token,
    get_submission,
    get_user_identifier,
    mark_submission_uncertain,
    release_submission,
    resolve_submission_token,
)

VALID_CONFIG = {
    "ENABLED": True,
    "BASE_URL": "https://example.atlassian.net",
    "EMAIL": "integration@example.com",
    "API_TOKEN": "test-token",
    "APPLICATION_NAME": "Example Website",
    "SUBMISSION_TOKEN_MAX_AGE": 86400,
    "SERVICE_DESKS": [
        {
            "id": "12",
            "request_types": ["100", "101"],
        },
        {
            "id": "52",
            "request_types": ["200"],
        },
    ],
}


CONFIRMATION_DATA = {
    "issue_key": "WD-123",
    "portal_url": (
        "https://example.atlassian.net/servicedesk/customer/portal/12/WD-123"
    ),
    "service_desk_name": "Website Development",
    "request_type_name": "Report a problem",
    "application_name": "Example Website",
}


def make_user(pk=42, **overrides):
    """Create a mock authorized Wagtail user."""
    user = Mock()
    user.pk = pk
    user.is_authenticated = True
    user.is_active = True
    user.has_perm.return_value = True

    for key, value in overrides.items():
        setattr(user, key, value)

    return user


@override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
class SubmissionTokenTests(SimpleTestCase):
    def setUp(self):
        self.user = make_user()

    def make_token(self, **overrides):
        data = {
            "submission_id": str(uuid.uuid4()),
            "expires_at": int(time.time()) + 86400,
            "user_id": str(self.user.pk),
            "service_desk_id": "12",
            "request_type_id": "100",
        }

        data.update(overrides)

        return signing.dumps(
            data,
            salt=SUBMISSION_SALT,
        )

    def test_get_user_identifier(self):
        self.assertEqual(
            get_user_identifier(self.user),
            "42",
        )

        self.user.has_perm.assert_called_once_with("wagtailadmin.access_admin")

    def test_uuid_user_identifier(self):
        user_id = uuid.uuid4()
        user = make_user(pk=user_id)

        self.assertEqual(
            get_user_identifier(user),
            str(user_id),
        )

    def test_anonymous_user_is_rejected(self):
        user = make_user(is_authenticated=False)

        with self.assertRaises(JiraSubmissionTokenError):
            get_user_identifier(user)

    def test_inactive_user_is_rejected(self):
        user = make_user(is_active=False)

        with self.assertRaises(JiraSubmissionTokenError):
            get_user_identifier(user)

    def test_unauthorized_user_is_rejected(self):
        user = make_user()
        user.has_perm.return_value = False

        with self.assertRaises(JiraSubmissionTokenError):
            get_user_identifier(user)

    def test_missing_user_identifier(self):
        user = make_user(pk=None)

        with self.assertRaises(JiraSubmissionTokenError):
            get_user_identifier(user)

    def test_invalid_user_identifier(self):
        for value in ("", "x" * 256):
            with self.subTest(value=value):
                user = make_user(pk=value)

                with self.assertRaises(JiraSubmissionTokenError):
                    get_user_identifier(user)

    def test_create_submission_token(self):
        token = create_submission_token(
            self.user,
            "12",
            "100",
        )

        data = signing.loads(
            token,
            salt=SUBMISSION_SALT,
        )

        self.assertEqual(data["user_id"], "42")
        self.assertEqual(data["service_desk_id"], "12")
        self.assertEqual(data["request_type_id"], "100")

        submission_id = uuid.UUID(data["submission_id"])

        self.assertEqual(submission_id.version, 4)

    def test_submission_tokens_are_unique(self):
        first = create_submission_token(
            self.user,
            "12",
            "100",
        )

        second = create_submission_token(
            self.user,
            "12",
            "100",
        )

        self.assertNotEqual(first, second)

        first_data = resolve_submission_token(
            self.user,
            first,
        )

        second_data = resolve_submission_token(
            self.user,
            second,
        )

        self.assertNotEqual(
            first_data["submission_id"],
            second_data["submission_id"],
        )

    def test_numeric_request_identifiers_are_converted(self):
        token = create_submission_token(
            self.user,
            12,
            100,
        )

        data = resolve_submission_token(
            self.user,
            token,
        )

        self.assertEqual(data["service_desk_id"], "12")
        self.assertEqual(data["request_type_id"], "100")

    def test_invalid_request_identifiers_are_rejected(self):
        for desk_id, type_id in (
            ("invalid", "100"),
            ("12", "invalid"),
            ("012", "100"),
            ("12", "0100"),
            (None, "100"),
            ("12", None),
        ):
            with (
                self.subTest(
                    desk_id=desk_id,
                    type_id=type_id,
                ),
                self.assertRaises(JiraSubmissionTokenError),
            ):
                create_submission_token(
                    self.user,
                    desk_id,
                    type_id,
                )

    def test_resolve_submission_token(self):
        submission_id = uuid.uuid4()

        token = self.make_token(
            submission_id=str(submission_id),
        )

        data = resolve_submission_token(
            self.user,
            token,
            service_desk_id="12",
            request_type_id="100",
        )

        self.assertEqual(
            data,
            {
                "submission_id": submission_id,
                "expires_at": datetime.fromtimestamp(
                    signing.loads(token, salt=SUBMISSION_SALT)["expires_at"], tz=UTC
                ),
                "user_id": "42",
                "service_desk_id": "12",
                "request_type_id": "100",
            },
        )

    def test_missing_or_invalid_token(self):
        for token in (
            None,
            "",
            123,
            [],
            "invalid-token",
            "x" * (MAX_SUBMISSION_TOKEN_LENGTH + 1),
        ):
            with (
                self.subTest(token_type=type(token)),
                self.assertRaises(JiraSubmissionTokenError),
            ):
                resolve_submission_token(
                    self.user,
                    token,
                )

    def test_tampered_token_is_rejected(self):
        token = self.make_token() + "modified"

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
            )

    def test_expired_token_is_rejected(self):
        expired_time = time.time() - 86401

        with patch(
            "django.core.signing.time.time",
            return_value=expired_time,
        ):
            token = self.make_token()

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
            )

    def test_token_with_incorrect_salt_is_rejected(self):
        token = signing.dumps(
            {"user_id": "42"},
            salt="incorrect-salt",
        )

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
            )

    def test_non_dictionary_token_data_is_rejected(self):
        token = signing.dumps(
            ["invalid"],
            salt=SUBMISSION_SALT,
        )

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
            )

    def test_token_belonging_to_another_user_is_rejected(self):
        token = self.make_token(user_id="99")

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
            )

    def test_token_belonging_to_another_desk_is_rejected(self):
        token = self.make_token(service_desk_id="52")

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
                service_desk_id="12",
            )

    def test_token_belonging_to_another_type_is_rejected(self):
        token = self.make_token(request_type_id="101")

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
                request_type_id="100",
            )

    def test_invalid_submission_uuid_is_rejected(self):
        for value in ("invalid", None, 123):
            with self.subTest(value=value):
                token = self.make_token(
                    submission_id=value,
                )

                with self.assertRaises(JiraSubmissionTokenError):
                    resolve_submission_token(
                        self.user,
                        token,
                    )

    def test_missing_submission_uuid_is_rejected(self):
        token = signing.dumps(
            {
                "user_id": "42",
                "service_desk_id": "12",
                "request_type_id": "100",
                "expires_at": int(time.time()) + 86400,
            },
            salt=SUBMISSION_SALT,
        )

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
            )

    def test_invalid_signed_request_identifiers(self):
        for overrides in (
            {"service_desk_id": "invalid"},
            {"request_type_id": "invalid"},
            {"service_desk_id": None},
            {"request_type_id": None},
        ):
            with self.subTest(overrides=overrides):
                token = self.make_token(**overrides)

                with self.assertRaises(JiraSubmissionTokenError):
                    resolve_submission_token(
                        self.user,
                        token,
                    )

    def test_permission_is_rechecked_when_resolving_token(self):
        token = self.make_token()

        self.user.has_perm.return_value = False

        with self.assertRaises(JiraSubmissionTokenError):
            resolve_submission_token(
                self.user,
                token,
            )

    def test_absolute_expiration_is_signed(self):
        with patch("django.core.signing.time.time", return_value=100000):
            token = create_submission_token(self.user, "12", "100")
            data = resolve_submission_token(self.user, token)
        self.assertEqual(data["expires_at"], datetime.fromtimestamp(186400, tz=UTC))

    def test_missing_expiration_is_rejected(self):
        data = signing.loads(self.make_token(), salt=SUBMISSION_SALT)
        del data["expires_at"]
        token = signing.dumps(data, salt=SUBMISSION_SALT)
        with self.assertRaisesMessage(JiraSubmissionTokenError, "invalid expiration"):
            resolve_submission_token(self.user, token)

    def test_invalid_expiration_is_rejected(self):
        for value in (None, True, "123", 1.5, 10**30):
            with self.subTest(value=value):
                token = self.make_token(expires_at=value)
                with self.assertRaisesMessage(
                    JiraSubmissionTokenError, "invalid expiration"
                ):
                    resolve_submission_token(self.user, token)

    def test_expiration_cannot_be_extended(self):
        with patch("django.core.signing.time.time", return_value=100000):
            token = create_submission_token(self.user, "12", "100")
        with (
            override_settings(
                WAGTAIL_JIRA_SUPPORT={
                    **VALID_CONFIG,
                    "SUBMISSION_TOKEN_MAX_AGE": 172800,
                }
            ),
            patch("django.core.signing.time.time", return_value=186400),
            self.assertRaisesMessage(JiraSubmissionTokenError, "has expired"),
        ):
            resolve_submission_token(self.user, token)


@override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
class SubmissionStateTests(TestCase):
    def setUp(self):
        self.user = make_user()

        self.token = create_submission_token(
            self.user,
            "12",
            "100",
        )

    def claim(self, token=None):
        return claim_submission(
            user=self.user,
            token=self.token if token is None else token,
            service_desk_id="12",
            request_type_id="100",
        )

    def test_token_creation_does_not_create_database_record(self):
        self.assertFalse(SupportSubmission.objects.exists())

    def test_claim_creates_pending_submission(self):
        submission, created = self.claim()

        self.assertTrue(created)

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.PENDING,
        )

        self.assertEqual(submission.user_id, "42")
        self.assertEqual(submission.service_desk_id, "12")
        self.assertEqual(submission.request_type_id, "100")

        self.assertEqual(
            SupportSubmission.objects.count(),
            1,
        )

    def test_duplicate_claim_returns_existing_submission(self):
        first, first_created = self.claim()
        second, second_created = self.claim()

        self.assertTrue(first_created)
        self.assertFalse(second_created)
        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            SupportSubmission.objects.count(),
            1,
        )

    def test_independent_tokens_create_independent_submissions(self):
        first, first_created = self.claim()

        second_token = create_submission_token(
            self.user,
            "12",
            "100",
        )

        second, second_created = self.claim(
            token=second_token,
        )

        self.assertTrue(first_created)
        self.assertTrue(second_created)
        self.assertNotEqual(first.pk, second.pk)

        self.assertEqual(
            SupportSubmission.objects.count(),
            2,
        )

    def test_invalid_token_does_not_create_submission(self):
        with self.assertRaises(JiraSubmissionTokenError):
            self.claim(token="invalid-token")

        self.assertFalse(SupportSubmission.objects.exists())

    def test_claim_rejects_mismatched_stored_identity(self):
        data = resolve_submission_token(
            self.user,
            self.token,
        )

        SupportSubmission.objects.create(
            pk=data["submission_id"],
            expires_at=data["expires_at"],
            user_id="99",
            service_desk_id="12",
            request_type_id="100",
        )

        with self.assertRaises(JiraSubmissionTokenError):
            self.claim()

    def test_claim_database_failure(self):
        with (
            patch(
                "wagtail_jira_support.submissions."
                "SupportSubmission.objects.get_or_create",
                side_effect=DatabaseError("Database unavailable"),
            ),
            self.assertRaises(JiraSubmissionStateError),
        ):
            self.claim()

        self.assertFalse(SupportSubmission.objects.exists())

    def test_get_submission(self):
        submission, _ = self.claim()

        retrieved = get_submission(
            self.user,
            self.token,
        )

        self.assertEqual(retrieved.pk, submission.pk)

    def test_get_missing_submission(self):
        self.assertIsNone(
            get_submission(
                self.user,
                self.token,
            )
        )

    def test_get_submission_rejects_another_user(self):
        self.claim()

        with self.assertRaises(JiraSubmissionTokenError):
            get_submission(
                make_user(pk=99),
                self.token,
            )

    def test_get_submission_rejects_mismatched_identity(self):
        submission, _ = self.claim()

        SupportSubmission.objects.filter(
            pk=submission.pk,
        ).update(
            request_type_id="101",
        )

        with self.assertRaises(JiraSubmissionTokenError):
            get_submission(
                self.user,
                self.token,
            )

    def test_get_submission_database_failure(self):
        with (
            patch(
                "wagtail_jira_support.submissions.SupportSubmission.objects.filter",
                side_effect=DatabaseError("Database unavailable"),
            ),
            self.assertRaises(JiraSubmissionStateError),
        ):
            get_submission(
                self.user,
                self.token,
            )

    def test_complete_submission(self):
        submission, _ = self.claim()

        complete_submission(
            submission,
            **CONFIRMATION_DATA,
        )

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.COMPLETED,
        )

        submission.refresh_from_db()

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.COMPLETED,
        )

        for key, value in CONFIRMATION_DATA.items():
            with self.subTest(field=key):
                self.assertEqual(
                    getattr(submission, key),
                    value,
                )

    def test_complete_submission_requires_issue_key(self):
        submission, _ = self.claim()

        for value in ("", " ", None, 123):
            with self.subTest(value=value):
                data = {
                    **CONFIRMATION_DATA,
                    "issue_key": value,
                }

                with self.assertRaises(JiraSubmissionStateError):
                    complete_submission(
                        submission,
                        **data,
                    )

        submission.refresh_from_db()

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.PENDING,
        )

    def test_issue_key_is_trimmed(self):
        submission, _ = self.claim()

        complete_submission(
            submission,
            **{
                **CONFIRMATION_DATA,
                "issue_key": " WD-123 ",
            },
        )

        submission.refresh_from_db()

        self.assertEqual(
            submission.issue_key,
            "WD-123",
        )

    def test_completed_submission_cannot_be_claimed_again(self):
        submission, _ = self.claim()

        complete_submission(
            submission,
            **CONFIRMATION_DATA,
        )

        duplicate, created = self.claim()

        self.assertFalse(created)

        self.assertEqual(
            duplicate.status,
            SupportSubmission.Status.COMPLETED,
        )

        self.assertEqual(
            duplicate.issue_key,
            "WD-123",
        )

    def test_completed_submission_cannot_be_completed_again(self):
        submission, _ = self.claim()

        complete_submission(
            submission,
            **CONFIRMATION_DATA,
        )

        with self.assertRaises(JiraSubmissionStateError):
            complete_submission(
                submission,
                **{
                    **CONFIRMATION_DATA,
                    "issue_key": "WD-456",
                },
            )

        submission.refresh_from_db()

        self.assertEqual(
            submission.issue_key,
            "WD-123",
        )

    def test_mark_submission_uncertain(self):
        submission, _ = self.claim()

        mark_submission_uncertain(submission)

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.UNCERTAIN,
        )

        submission.refresh_from_db()

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.UNCERTAIN,
        )

    def test_uncertain_submission_cannot_be_claimed_again(self):
        submission, _ = self.claim()

        mark_submission_uncertain(submission)

        duplicate, created = self.claim()

        self.assertFalse(created)

        self.assertEqual(
            duplicate.status,
            SupportSubmission.Status.UNCERTAIN,
        )

    def test_uncertain_submission_cannot_be_completed(self):
        submission, _ = self.claim()

        mark_submission_uncertain(submission)

        with self.assertRaises(JiraSubmissionStateError):
            complete_submission(
                submission,
                **CONFIRMATION_DATA,
            )

    def test_completed_submission_cannot_be_marked_uncertain(self):
        submission, _ = self.claim()

        complete_submission(
            submission,
            **CONFIRMATION_DATA,
        )

        with self.assertRaises(JiraSubmissionStateError):
            mark_submission_uncertain(submission)

    def test_state_update_refreshes_timestamp(self):
        submission, _ = self.claim()

        original_timestamp = submission.updated_at

        mark_submission_uncertain(submission)

        submission.refresh_from_db()

        self.assertGreaterEqual(
            submission.updated_at,
            original_timestamp,
        )

    def test_state_update_database_failure(self):
        submission, _ = self.claim()

        with (
            patch(
                "wagtail_jira_support.submissions.SupportSubmission.objects.filter",
                side_effect=DatabaseError("Database unavailable"),
            ),
            self.assertRaises(JiraSubmissionStateError),
        ):
            mark_submission_uncertain(submission)

        submission.refresh_from_db()

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.PENDING,
        )

    def test_release_pending_submission(self):
        submission, _ = self.claim()

        release_submission(submission)

        self.assertFalse(
            SupportSubmission.objects.filter(
                pk=submission.pk,
            ).exists()
        )

    def test_released_submission_can_be_claimed_again(self):
        first, _ = self.claim()

        release_submission(first)

        second, created = self.claim()

        self.assertTrue(created)
        self.assertEqual(first.pk, second.pk)

        self.assertEqual(
            second.status,
            SupportSubmission.Status.PENDING,
        )

    def test_completed_submission_cannot_be_released(self):
        submission, _ = self.claim()

        complete_submission(
            submission,
            **CONFIRMATION_DATA,
        )

        with self.assertRaises(JiraSubmissionStateError):
            release_submission(submission)

        self.assertTrue(
            SupportSubmission.objects.filter(
                pk=submission.pk,
            ).exists()
        )

    def test_uncertain_submission_cannot_be_released(self):
        submission, _ = self.claim()

        mark_submission_uncertain(submission)

        with self.assertRaises(JiraSubmissionStateError):
            release_submission(submission)

        self.assertTrue(
            SupportSubmission.objects.filter(
                pk=submission.pk,
            ).exists()
        )

    def test_release_database_failure(self):
        submission, _ = self.claim()

        with (
            patch(
                "wagtail_jira_support.submissions.SupportSubmission.objects.filter",
                side_effect=DatabaseError("Database unavailable"),
            ),
            self.assertRaises(JiraSubmissionStateError),
        ):
            release_submission(submission)

        self.assertTrue(
            SupportSubmission.objects.filter(
                pk=submission.pk,
            ).exists()
        )

    def test_independent_submission_confirmations(self):
        first, _ = self.claim()

        second_token = create_submission_token(
            self.user,
            "12",
            "100",
        )

        second, _ = self.claim(token=second_token)

        complete_submission(
            first,
            **CONFIRMATION_DATA,
        )

        complete_submission(
            second,
            **{
                **CONFIRMATION_DATA,
                "issue_key": "WD-456",
                "portal_url": (
                    "https://example.atlassian.net/"
                    "servicedesk/customer/portal/12/WD-456"
                ),
            },
        )

        first_result = get_submission(
            self.user,
            self.token,
        )

        second_result = get_submission(
            self.user,
            second_token,
        )

        self.assertEqual(first_result.issue_key, "WD-123")
        self.assertEqual(second_result.issue_key, "WD-456")

    def test_claim_persists_expiration(self):
        submission, _ = self.claim()
        submission.refresh_from_db()
        self.assertEqual(
            submission.expires_at,
            resolve_submission_token(self.user, self.token)["expires_at"],
        )

    def test_mismatched_expiration_is_rejected(self):
        submission, _ = self.claim()
        SupportSubmission.objects.filter(pk=submission.pk).update(
            expires_at=submission.expires_at + timedelta(seconds=1),
        )
        with self.assertRaises(JiraSubmissionTokenError):
            get_submission(self.user, self.token)


@override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
class SubmissionTransactionTests(TransactionTestCase):
    def setUp(self):
        self.user = make_user()

        self.token = create_submission_token(
            self.user,
            "12",
            "100",
        )

    def claim(self):
        return claim_submission(
            user=self.user,
            token=self.token,
            service_desk_id="12",
            request_type_id="100",
        )

    def test_claim_finishes_outside_atomic_transaction(self):
        self.assertFalse(connection.in_atomic_block)

        submission, created = self.claim()

        self.assertTrue(created)
        self.assertFalse(connection.in_atomic_block)
        self.assertTrue(connection.get_autocommit())

        self.assertTrue(
            SupportSubmission.objects.filter(
                pk=submission.pk,
            ).exists()
        )

    def test_claim_inside_outer_transaction_is_rejected(self):
        with transaction.atomic(), self.assertRaises(JiraSubmissionStateError):
            self.claim()

        self.assertFalse(SupportSubmission.objects.exists())

    def test_committed_claim_survives_unrelated_rollback(self):
        submission, _ = self.claim()

        with transaction.atomic():
            SupportSubmission.objects.filter(
                pk=submission.pk,
            ).update(
                status=SupportSubmission.Status.COMPLETED,
            )

            transaction.set_rollback(True)

        submission.refresh_from_db()

        self.assertEqual(
            submission.status,
            SupportSubmission.Status.PENDING,
        )

        duplicate, created = self.claim()

        self.assertFalse(created)
        self.assertEqual(duplicate.pk, submission.pk)

    def test_claim_with_autocommit_disabled_is_rejected(self):
        self.assertFalse(connection.in_atomic_block)
        self.assertTrue(connection.get_autocommit())

        connection.set_autocommit(False)

        try:
            with self.assertRaisesMessage(
                JiraSubmissionStateError,
                "Database autocommit must be enabled",
            ):
                self.claim()
        finally:
            connection.rollback()
            connection.set_autocommit(True)

        self.assertFalse(SupportSubmission.objects.exists())
        self.assertTrue(connection.get_autocommit())
