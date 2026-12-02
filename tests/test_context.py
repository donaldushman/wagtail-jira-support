from datetime import UTC, datetime
from unittest.mock import Mock, patch

from django.core import signing
from django.test import RequestFactory, SimpleTestCase, override_settings

from wagtail_jira_support.context import (
    CONTEXT_SALT,
    MAX_CONTEXT_TOKEN_LENGTH,
    build_description,
    create_source_context,
    resolve_source_context,
    resolve_support_context,
    sanitize_source_url,
    validate_portal_url,
)


class SanitizeSourceURLTests(SimpleTestCase):
    def test_valid_https_url(self):
        self.assertEqual(
            sanitize_source_url("https://example.com/events/"),
            "https://example.com/events/",
        )

    def test_valid_http_url(self):
        self.assertEqual(
            sanitize_source_url("http://localhost:8000/events/"),
            "http://localhost:8000/events/",
        )

    def test_query_string_is_removed(self):
        self.assertEqual(
            sanitize_source_url("https://example.com/events/?token=secret"),
            "https://example.com/events/",
        )

    def test_fragment_is_removed(self):
        self.assertEqual(
            sanitize_source_url("https://example.com/events/#registration"),
            "https://example.com/events/",
        )

    def test_missing_path(self):
        self.assertEqual(
            sanitize_source_url("https://example.com"),
            "https://example.com/",
        )

    def test_relative_url_is_rejected(self):
        self.assertEqual(
            sanitize_source_url("/events/"),
            "",
        )

    def test_unsupported_scheme_is_rejected(self):
        self.assertEqual(
            sanitize_source_url("javascript:alert(1)"),
            "",
        )

    def test_embedded_credentials_are_rejected(self):
        self.assertEqual(
            sanitize_source_url("https://user:password@example.com/"),
            "",
        )

    def test_missing_hostname(self):
        self.assertEqual(
            sanitize_source_url("https:///events/"),
            "",
        )

    def test_invalid_port(self):
        self.assertEqual(
            sanitize_source_url("https://example.com:invalid/"),
            "",
        )

    def test_empty_url(self):
        self.assertEqual(sanitize_source_url(""), "")

    def test_none_url(self):
        self.assertEqual(sanitize_source_url(None), "")

    def test_malformed_url(self):
        self.assertEqual(
            sanitize_source_url("https://[invalid/"),
            "",
        )


class BuildDescriptionTests(SimpleTestCase):
    def setUp(self):
        super().setUp()

        patcher = patch("wagtail_jira_support.context.datetime")
        self.mock_datetime = patcher.start()
        self.addCleanup(patcher.stop)

        self.mock_datetime.now.return_value = datetime(
            2026, 12, 2, 11, 30, 45, tzinfo=UTC
        )

    def test_description_with_application_context(self):
        result = build_description(
            description="Example problem.",
            application_name="Example Website",
            environment="production",
            source_url="https://example.com/events/",
        )

        self.assertEqual(
            result,
            (
                "Example problem.\n"
                "\n"
                "---\n"
                "Application context\n"
                "\n"
                "Application: Example Website\n"
                "Environment: production\n"
                "Submitted at: 2026-12-02 11:30:45 UTC\n"
                "Source URL: https://example.com/events/"
            ),
        )

    def test_optional_context_is_omitted(self):
        result = build_description(
            description="Example problem.",
            application_name="Example Website",
        )

        self.assertIn(
            "Application: Example Website",
            result,
        )

        self.assertNotIn("Environment:", result)
        self.assertNotIn("Source URL:", result)

    def test_description_is_trimmed(self):
        result = build_description(
            description="  Example problem.  ",
            application_name="Example Website",
        )

        self.assertTrue(result.startswith("Example problem.\n"))

    def test_source_url_is_sanitized(self):
        result = build_description(
            description="Example problem.",
            application_name="Example Website",
            source_url="https://example.com/?token=secret",
        )

        self.assertIn(
            "Source URL: https://example.com/",
            result,
        )

        self.assertNotIn("token=secret", result)

    def test_submission_timestamp_is_included_without_optional_context(self):
        result = build_description(
            description="Example problem.",
            application_name="Example Website",
        )

        self.assertIn(
            "Submitted at: 2026-12-02 11:30:45 UTC",
            result.splitlines(),
        )

    @override_settings(TIME_ZONE="America/Chicago")
    def test_submission_timestamp_is_always_utc(self):
        result = build_description(
            description="Example problem.",
            application_name="Example Website",
        )

        self.mock_datetime.now.assert_called_once_with(UTC)

        self.assertIn(
            "Submitted at: 2026-12-02 11:30:45 UTC",
            result.splitlines(),
        )


class PortalURLTests(SimpleTestCase):
    base_url = "https://example.atlassian.net"

    portal_url = "https://example.atlassian.net/servicedesk/customer/portal/12/WD-123"

    def test_valid_portal_url(self):
        self.assertEqual(
            validate_portal_url(
                self.portal_url,
                self.base_url,
            ),
            self.portal_url,
        )

    def test_query_string_and_fragment_removed(self):
        self.assertEqual(
            validate_portal_url(
                self.portal_url + "?token=secret#section",
                self.base_url,
            ),
            self.portal_url,
        )

    def test_invalid_portal_urls(self):
        urls = [
            None,
            "",
            123,
            "/servicedesk/customer/portal/12/WD-123",
            "javascript:alert(1)",
            self.portal_url.replace("https:", "http:"),
            self.portal_url.replace(
                "example.atlassian.net",
                "other.example.com",
            ),
            self.portal_url.replace(
                "example.atlassian.net",
                "example.atlassian.net:8443",
            ),
            self.portal_url.replace(
                "example.atlassian.net",
                "user:password@example.atlassian.net",
            ),
            self.portal_url.replace(
                "example.atlassian.net",
                "example.atlassian.net:invalid",
            ),
            "https://example.atlassian.net/browse/WD-123",
        ]

        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(
                    validate_portal_url(
                        url,
                        self.base_url,
                    ),
                    "",
                )


class AdditionalDescriptionContextTests(SimpleTestCase):
    """Tests for application-specific context in Jira descriptions."""

    def setUp(self):
        super().setUp()

        patcher = patch("wagtail_jira_support.context.datetime")
        self.mock_datetime = patcher.start()
        self.addCleanup(patcher.stop)

        self.mock_datetime.now.return_value = datetime(
            2026, 12, 2, 11, 30, 45, tzinfo=UTC
        )

    def test_additional_context_is_included(self):
        result = build_description(
            description="Example problem.",
            application_name="Example Website",
            environment="development",
            source_url="https://example.com/events/",
            additional_context={
                "Salesforce context": {
                    "Object": "Training Event",
                    "Record ID": "TEST-123",
                },
                "Wagtail context": {
                    "Page ID": 298,
                },
            },
        )

        self.assertEqual(
            result,
            (
                "Example problem.\n"
                "\n"
                "---\n"
                "Application context\n"
                "\n"
                "Application: Example Website\n"
                "Environment: development\n"
                "Submitted at: 2026-12-02 11:30:45 UTC\n"
                "Source URL: https://example.com/events/\n"
                "\n"
                "Salesforce context\n"
                "\n"
                "Object: Training Event\n"
                "Record ID: TEST-123\n"
                "\n"
                "Wagtail context\n"
                "\n"
                "Page ID: 298"
            ),
        )

    def test_additional_context_is_normalized(self):
        result = build_description(
            description="Example problem.",
            application_name="Example Website",
            additional_context={
                " Salesforce context ": {
                    " Record ID ": " TEST-123 ",
                    "Empty": None,
                    "Invalid": ["value"],
                },
            },
        )

        self.assertIn("Salesforce context", result)
        self.assertIn("Record ID: TEST-123", result)
        self.assertNotIn("Empty:", result)
        self.assertNotIn("Invalid:", result)

    def test_invalid_additional_context_is_ignored(self):
        expected = build_description(
            description="Example problem.",
            application_name="Example Website",
        )

        for value in (None, {}, [], "invalid", 123):
            with self.subTest(value=value):
                result = build_description(
                    description="Example problem.",
                    application_name="Example Website",
                    additional_context=value,
                )

                self.assertEqual(result, expected)

    def test_empty_context_sections_are_omitted(self):
        result = build_description(
            description="Example problem.",
            application_name="Example Website",
            additional_context={
                "Empty section": {
                    "Empty field": None,
                },
            },
        )

        self.assertNotIn("Empty section", result)
        self.assertNotIn("Empty field", result)


@override_settings(
    WAGTAIL_JIRA_SUPPORT={
        "CONTEXT_MAX_AGE": 3600,
        "CONTEXT_PROVIDER": None,
    },
)
class SignedContextTests(SimpleTestCase):
    """Tests for signed, user-specific support context."""

    def setUp(self):
        self.factory = RequestFactory()

        self.request = self.make_request("/events/?token=secret")

    def make_request(self, path="/events/", user_id=123):
        request = self.factory.get(path)

        request.user = Mock(
            pk=user_id,
            is_authenticated=True,
            is_active=True,
        )

        request.user.has_perm.return_value = True

        return request

    def make_token(self, data):
        return signing.dumps(
            data,
            salt=CONTEXT_SALT,
        )

    def test_create_source_context(self):
        token = create_source_context(self.request)

        self.assertTrue(token)

        data = signing.loads(
            token,
            salt=CONTEXT_SALT,
        )

        self.assertEqual(
            data,
            {
                "source_url": "http://testserver/events/",
                "user_id": "123",
                "additional_context": {},
            },
        )

        self.request.user.has_perm.assert_called_with(
            "wagtailadmin.access_admin",
        )

    def test_query_string_is_not_in_signed_context(self):
        token = create_source_context(self.request)

        data = signing.loads(
            token,
            salt=CONTEXT_SALT,
        )

        self.assertNotIn(
            "token=secret",
            data["source_url"],
        )

    def test_anonymous_user_cannot_create_context(self):
        self.request.user.is_authenticated = False

        self.assertEqual(
            create_source_context(self.request),
            "",
        )

    def test_inactive_user_cannot_create_context(self):
        self.request.user.is_active = False

        self.assertEqual(
            create_source_context(self.request),
            "",
        )

    def test_unauthorized_user_cannot_create_context(self):
        self.request.user.has_perm.return_value = False

        self.assertEqual(
            create_source_context(self.request),
            "",
        )

    @patch("wagtail_jira_support.context.get_additional_context")
    def test_provider_is_not_called_for_unauthorized_user(
        self,
        mock_provider,
    ):
        self.request.user.has_perm.return_value = False

        self.assertEqual(
            create_source_context(self.request),
            "",
        )

        mock_provider.assert_not_called()

    def test_invalid_source_url_prevents_token_creation(self):
        self.request.build_absolute_uri = Mock(
            return_value="invalid-url",
        )

        self.assertEqual(
            create_source_context(self.request),
            "",
        )

    @patch("wagtail_jira_support.context.get_additional_context")
    def test_additional_context_is_preserved(
        self,
        mock_provider,
    ):
        page = Mock()

        additional_context = {
            "Salesforce context": {
                "Record ID": "TEST-123",
                "Record name": "Example training",
            },
            "Wagtail context": {
                "Page ID": "298",
            },
        }

        mock_provider.return_value = additional_context

        token = create_source_context(
            self.request,
            page=page,
        )

        mock_provider.assert_called_once_with(
            request=self.request,
            page=page,
        )

        result = resolve_support_context(
            self.request,
            token,
        )

        self.assertEqual(
            result,
            {
                "source_url": "http://testserver/events/",
                "additional_context": additional_context,
            },
        )

    def test_valid_context_is_resolved(self):
        token = create_source_context(self.request)

        self.assertEqual(
            resolve_support_context(self.request, token),
            {
                "source_url": "http://testserver/events/",
                "additional_context": {},
            },
        )

    def test_missing_or_invalid_token(self):
        for token in (None, "", 123, [], {}, "invalid"):
            with self.subTest(token=token):
                self.assertEqual(
                    resolve_support_context(
                        self.request,
                        token,
                    ),
                    {},
                )

    def test_tampered_token_is_rejected(self):
        token = create_source_context(self.request)

        tampered_token = token + "modified"

        self.assertEqual(
            resolve_support_context(
                self.request,
                tampered_token,
            ),
            {},
        )

    def test_token_signed_with_different_salt_is_rejected(self):
        token = signing.dumps(
            {
                "source_url": "https://example.com/",
                "user_id": "123",
            },
            salt="another.application",
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

    def test_expired_token_is_rejected(self):
        with patch(
            "django.core.signing.time.time",
            return_value=100000,
        ):
            token = create_source_context(self.request)

        with patch(
            "django.core.signing.time.time",
            return_value=103601,
        ):
            self.assertEqual(
                resolve_support_context(
                    self.request,
                    token,
                ),
                {},
            )

    def test_unexpired_token_is_accepted(self):
        with patch(
            "django.core.signing.time.time",
            return_value=100000,
        ):
            token = create_source_context(self.request)

        with patch(
            "django.core.signing.time.time",
            return_value=103599,
        ):
            self.assertEqual(
                resolve_source_context(
                    self.request,
                    token,
                ),
                "http://testserver/events/",
            )

    def test_token_cannot_be_used_by_another_user(self):
        token = create_source_context(self.request)

        other_request = self.make_request(
            user_id=456,
        )

        self.assertEqual(
            resolve_support_context(
                other_request,
                token,
            ),
            {},
        )

    def test_anonymous_user_cannot_resolve_context(self):
        token = create_source_context(self.request)

        self.request.user.is_authenticated = False

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

    def test_inactive_user_cannot_resolve_context(self):
        token = create_source_context(self.request)

        self.request.user.is_active = False

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

    def test_unauthorized_user_cannot_resolve_context(self):
        token = create_source_context(self.request)

        self.request.user.has_perm.return_value = False

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

    def test_signed_non_dictionary_payload_is_rejected(self):
        for data in (None, [], "invalid", 123):
            with self.subTest(data=data):
                token = self.make_token(data)

                self.assertEqual(
                    resolve_support_context(self.request, token),
                    {},
                )

    def test_missing_user_id_is_rejected(self):
        token = self.make_token(
            {
                "source_url": "https://example.com/events/",
            },
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

    def test_missing_source_url_is_rejected(self):
        token = self.make_token(
            {"user_id": "123"},
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

    def test_invalid_signed_source_url_is_rejected(self):
        token = self.make_token(
            {
                "source_url": "javascript:alert(1)",
                "user_id": "123",
            },
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

    def test_signed_source_url_is_sanitized_again(self):
        token = self.make_token(
            {
                "source_url": ("https://example.com/events/?token=secret#registration"),
                "user_id": "123",
            },
        )

        self.assertEqual(
            resolve_source_context(self.request, token),
            "https://example.com/events/",
        )

    def test_signed_additional_context_is_normalized(self):
        token = self.make_token(
            {
                "source_url": "https://example.com/events/",
                "user_id": "123",
                "additional_context": {
                    " Salesforce context ": {
                        " Record ID ": 123,
                        "Invalid": ["value"],
                        "Empty": None,
                    },
                },
            },
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {
                "source_url": "https://example.com/events/",
                "additional_context": {
                    "Salesforce context": {
                        "Record ID": "123",
                    },
                },
            },
        )

    def test_invalid_additional_context_is_ignored(self):
        token = self.make_token(
            {
                "source_url": "https://example.com/events/",
                "user_id": "123",
                "additional_context": ["invalid"],
            },
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {
                "source_url": "https://example.com/events/",
                "additional_context": {},
            },
        )

    def test_legacy_token_without_additional_context(self):
        token = self.make_token(
            {
                "source_url": "https://example.com/events/",
                "user_id": "123",
            },
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {
                "source_url": "https://example.com/events/",
                "additional_context": {},
            },
        )

    def test_resolve_source_context_wrapper(self):
        token = create_source_context(self.request)

        self.assertEqual(
            resolve_source_context(self.request, token),
            "http://testserver/events/",
        )

    def test_resolve_source_context_with_invalid_token(self):
        self.assertEqual(
            resolve_source_context(self.request, "invalid"),
            "",
        )

    def test_contexts_are_independent_between_requests(self):
        first_request = self.make_request("/events/first/")
        second_request = self.make_request("/events/second/")

        first_token = create_source_context(first_request)
        second_token = create_source_context(second_request)

        self.assertNotEqual(first_token, second_token)

        self.assertEqual(
            resolve_support_context(
                second_request,
                first_token,
            ),
            {
                "source_url": "http://testserver/events/first/",
                "additional_context": {},
            },
        )

        self.assertEqual(
            resolve_support_context(
                first_request,
                second_token,
            ),
            {
                "source_url": "http://testserver/events/second/",
                "additional_context": {},
            },
        )


@override_settings(
    WAGTAIL_JIRA_SUPPORT={
        "CONTEXT_MAX_AGE": 3600,
        "CONTEXT_PROVIDER": None,
    },
)
class ContextTokenSizeTests(SimpleTestCase):
    """Tests for encoded context token size restrictions."""

    def setUp(self):
        self.request = RequestFactory().get("/events/")

        self.request.user = Mock(
            pk=123,
            is_authenticated=True,
            is_active=True,
        )

        self.request.user.has_perm.return_value = True

    def test_normal_token_is_within_limit(self):
        token = create_source_context(self.request)

        self.assertTrue(token)

        self.assertLessEqual(
            len(token),
            MAX_CONTEXT_TOKEN_LENGTH,
        )

    @patch("wagtail_jira_support.context.get_additional_context")
    def test_oversized_additional_context_is_discarded(
        self,
        mock_provider,
    ):
        mock_provider.return_value = {
            "Context": {
                "Large value": "x" * MAX_CONTEXT_TOKEN_LENGTH,
            },
        }

        token = create_source_context(self.request)

        self.assertTrue(token)

        self.assertLessEqual(
            len(token),
            MAX_CONTEXT_TOKEN_LENGTH,
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {
                "source_url": "http://testserver/events/",
                "additional_context": {},
            },
        )

    def test_oversized_source_url_prevents_token_creation(self):
        self.request.build_absolute_uri = Mock(
            return_value=("https://example.com/" + "x" * MAX_CONTEXT_TOKEN_LENGTH),
        )

        self.assertEqual(
            create_source_context(self.request),
            "",
        )

    def test_oversized_incoming_token_is_rejected(self):
        token = signing.dumps(
            {
                "source_url": "https://example.com/events/",
                "user_id": "123",
                "additional_context": {
                    "Context": {
                        "Large value": ("x" * MAX_CONTEXT_TOKEN_LENGTH),
                    },
                },
            },
            salt=CONTEXT_SALT,
        )

        self.assertGreater(
            len(token),
            MAX_CONTEXT_TOKEN_LENGTH,
        )

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

    @patch("wagtail_jira_support.context.signing.loads")
    def test_oversized_token_is_rejected_before_decoding(
        self,
        mock_loads,
    ):
        token = "x" * (MAX_CONTEXT_TOKEN_LENGTH + 1)

        self.assertEqual(
            resolve_support_context(self.request, token),
            {},
        )

        mock_loads.assert_not_called()
