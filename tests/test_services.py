from datetime import UTC, datetime
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings

from wagtail_jira_support.exceptions import (
    JiraAPIError,
    JiraConfigurationError,
    JiraConnectionError,
    JiraRequestTypeNotFoundError,
    JiraServiceDeskNotFoundError,
)
from wagtail_jira_support.services import JiraSupportService

VALID_CONFIG = {
    "ENABLED": True,
    "BASE_URL": "https://example.atlassian.net",
    "EMAIL": "integration@example.com",
    "API_TOKEN": "test-token",
    "APPLICATION_NAME": "Example Website",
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


SERVICE_DESKS = [
    {"id": "52", "projectName": "Second Desk"},
    {"id": "99", "projectName": "Unconfigured Desk"},
    {"id": "12", "projectName": "First Desk"},
]


REQUEST_TYPES = [
    {"id": "101", "name": "Request a change"},
    {"id": "999", "name": "Unconfigured request type"},
    {
        "id": "100",
        "name": "Report a problem",
        "description": "Report an application problem.",
        "helpText": "Describe the problem.",
    },
]


REQUEST_TYPE_FIELDS = {
    "canRaiseOnBehalfOf": True,
    "canAddRequestParticipants": True,
    "requestTypeFields": [
        {
            "fieldId": "summary",
            "name": "Summary",
            "required": True,
        },
        {
            "fieldId": "description",
            "name": "Description",
            "required": False,
        },
    ],
}


@override_settings(
    WAGTAIL_JIRA_SUPPORT=VALID_CONFIG,
    CACHES={
        "default": {
            "BACKEND": ("django.core.cache.backends.locmem.LocMemCache"),
            "LOCATION": "wagtail-jira-support-tests",
        },
    },
)
class JiraSupportServiceTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

        self.service = JiraSupportService()

        patcher = patch("wagtail_jira_support.services.JiraClient")

        self.client_class = patcher.start()
        self.addCleanup(patcher.stop)

        self.client = self.client_class.return_value.__enter__.return_value

        self.client.get_service_desks.return_value = SERVICE_DESKS

        self.client.get_request_types.return_value = REQUEST_TYPES

        self.client.get_request_type_fields.return_value = REQUEST_TYPE_FIELDS

    @override_settings(WAGTAIL_JIRA_SUPPORT={})
    def test_disabled_service(self):
        with self.assertRaises(JiraConfigurationError):
            JiraSupportService()

    def test_client_configuration(self):
        self.service.get_service_desks()

        self.client_class.assert_called_once_with(
            base_url="https://example.atlassian.net",
            email="integration@example.com",
            api_token="test-token",
            timeout=10,
        )

    def test_get_service_desk_config(self):
        desk = self.service.get_service_desk_config("12")

        self.assertEqual(desk["id"], "12")
        self.assertEqual(
            desk["request_types"],
            ["100", "101"],
        )

    def test_unconfigured_service_desk(self):
        with self.assertRaises(JiraServiceDeskNotFoundError):
            self.service.get_service_desk_config("99")

    def test_service_desks_are_filtered_and_ordered(self):
        desks = self.service.get_service_desks()

        self.assertEqual(
            [desk["id"] for desk in desks],
            ["12", "52"],
        )

    def test_unavailable_service_desk_is_excluded(self):
        self.client.get_service_desks.return_value = [
            SERVICE_DESKS[0],
        ]

        desks = self.service.get_service_desks()

        self.assertEqual(
            [desk["id"] for desk in desks],
            ["52"],
        )

    def test_service_desks_are_cached(self):
        self.service.get_service_desks()
        self.service.get_service_desks()

        self.client.get_service_desks.assert_called_once()

    def test_empty_service_desk_results_are_cached(self):
        self.client.get_service_desks.return_value = []

        self.assertEqual(
            self.service.get_service_desks(),
            [],
        )

        self.assertEqual(
            self.service.get_service_desks(),
            [],
        )

        self.client.get_service_desks.assert_called_once()

    def test_request_types_are_filtered_and_ordered(self):
        types = self.service.get_request_types("12")

        self.assertEqual(
            [item["id"] for item in types],
            ["100", "101"],
        )

    def test_request_types_are_cached(self):
        self.service.get_request_types("12")
        self.service.get_request_types("12")

        self.client.get_request_types.assert_called_once_with("12")

    def test_request_type_caches_are_separate(self):
        self.service.get_request_types("12")
        self.service.get_request_types("52")

        self.assertEqual(
            self.client.get_request_types.call_count,
            2,
        )

    def test_unconfigured_desk_does_not_call_jira(self):
        with self.assertRaises(JiraServiceDeskNotFoundError):
            self.service.get_request_types("99")

        self.client.get_request_types.assert_not_called()

    def test_get_request_type(self):
        item = self.service.get_request_type(
            "12",
            "100",
        )

        self.assertEqual(item["name"], "Report a problem")
        self.assertEqual(
            item["helpText"],
            "Describe the problem.",
        )

    def test_unconfigured_request_type(self):
        with self.assertRaises(JiraRequestTypeNotFoundError):
            self.service.get_request_type("12", "999")

        self.client.get_request_types.assert_not_called()

    def test_unavailable_request_type(self):
        self.client.get_request_types.return_value = []

        with self.assertRaises(JiraRequestTypeNotFoundError):
            self.service.get_request_type("12", "100")

    def test_get_request_type_fields(self):
        fields = self.service.get_request_type_fields(
            "12",
            "100",
        )

        self.assertEqual(fields, REQUEST_TYPE_FIELDS)

        self.client.get_request_type_fields.assert_called_once_with(
            "12",
            "100",
        )

    def test_request_type_fields_are_cached(self):
        self.service.get_request_type_fields("12", "100")
        self.service.get_request_type_fields("12", "100")

        self.client.get_request_type_fields.assert_called_once()

    def test_request_type_field_caches_are_separate(self):
        self.service.get_request_type_fields("12", "100")
        self.service.get_request_type_fields("12", "101")

        self.assertEqual(
            self.client.get_request_type_fields.call_count,
            2,
        )

    def test_unconfigured_request_type_fields(self):
        with self.assertRaises(JiraRequestTypeNotFoundError):
            self.service.get_request_type_fields(
                "12",
                "999",
            )

        self.client.get_request_type_fields.assert_not_called()

    def test_invalid_field_response(self):
        self.client.get_request_type_fields.return_value = {}

        with self.assertRaises(JiraAPIError):
            self.service.get_request_type_fields(
                "12",
                "100",
            )

    def test_api_errors_are_not_cached(self):
        self.client.get_service_desks.side_effect = [
            JiraConnectionError("Connection failed."),
            SERVICE_DESKS,
        ]

        with self.assertRaises(JiraConnectionError):
            self.service.get_service_desks()

        desks = self.service.get_service_desks()

        self.assertEqual(len(desks), 2)
        self.assertEqual(
            self.client.get_service_desks.call_count,
            2,
        )

    def test_allowlist_changes_apply_to_cached_metadata(self):
        self.service.get_request_types("12")

        self.service.config["SERVICE_DESKS"][0]["request_types"] = ["101"]

        types = self.service.get_request_types("12")

        self.assertEqual(
            [item["id"] for item in types],
            ["101"],
        )

        self.client.get_request_types.assert_called_once()

    def test_cache_key_is_scoped_to_credentials(self):
        original = self.service._cache_key("service_desks")

        self.service.config["API_TOKEN"] = "different-token"

        changed = self.service._cache_key("service_desks")

        self.assertNotEqual(original, changed)
        self.assertNotIn("different-token", changed)
        self.assertNotIn("test-token", original)

    def configure_context_fields(self):
        """Configure optional Jira fields for contextual requests."""
        desk = self.service.config["SERVICE_DESKS"][0]

        desk.update(
            {
                "default_fields": {
                    "customfield_10078": {"id": "10172"},
                },
                "url_field": "customfield_10080",
                "billing_code_field": "customfield_10093",
            }
        )

        self.client.get_request_type_fields.return_value = {
            **REQUEST_TYPE_FIELDS,
            "requestTypeFields": [
                *REQUEST_TYPE_FIELDS["requestTypeFields"],
                {
                    "fieldId": "customfield_10078",
                    "name": "Website / Application",
                    "required": True,
                },
                {
                    "fieldId": "customfield_10080",
                    "name": "URL",
                    "required": False,
                },
                {
                    "fieldId": "customfield_10093",
                    "name": "Billing Code",
                    "required": False,
                },
            ],
        }

    @patch("wagtail_jira_support.context.datetime")
    def test_prepare_request_includes_additional_context(self, mock_datetime):
        mock_datetime.now.return_value = datetime(2026, 12, 2, 11, 30, 45, tzinfo=UTC)
        payload = self.service.prepare_request(
            service_desk_id="12",
            request_type_id="100",
            summary="Example problem",
            description="Something is not working.",
            source_url="https://example.com/events/",
            additional_context={
                "Salesforce context": {
                    "Object": "Training Event",
                    "Record ID": "TEST-123",
                    "Record name": "Example training",
                },
                "Wagtail context": {
                    "Page ID": 298,
                    "Page title": "Events",
                },
            },
        )

        self.assertEqual(
            payload,
            {
                "serviceDeskId": "12",
                "requestTypeId": "100",
                "requestFieldValues": {
                    "summary": "Example problem",
                    "description": (
                        "Something is not working.\n"
                        "\n"
                        "---\n"
                        "Application context\n"
                        "\n"
                        "Application: Example Website\n"
                        "Submitted at: 2026-12-02 11:30:45 UTC\n"
                        "Source URL: https://example.com/events/\n"
                        "\n"
                        "Salesforce context\n"
                        "\n"
                        "Object: Training Event\n"
                        "Record ID: TEST-123\n"
                        "Record name: Example training\n"
                        "\n"
                        "Wagtail context\n"
                        "\n"
                        "Page ID: 298\n"
                        "Page title: Events"
                    ),
                },
            },
        )

        self.client.create_request.assert_not_called()

    def test_context_coexists_with_configured_fields(self):
        self.configure_context_fields()

        payload = self.service.prepare_request(
            service_desk_id="12",
            request_type_id="100",
            summary="Example problem",
            description="Something is not working.",
            billing_code="ABC-123",
            source_url="https://example.com/events/",
            additional_context={
                "Salesforce context": {
                    "Record ID": "TEST-123",
                },
            },
        )

        fields = payload["requestFieldValues"]

        self.assertEqual(
            fields["customfield_10078"],
            {"id": "10172"},
        )

        self.assertEqual(
            fields["customfield_10080"],
            "https://example.com/events/",
        )

        self.assertEqual(
            fields["customfield_10093"],
            "ABC-123",
        )

        self.assertIn(
            "Source URL: https://example.com/events/",
            fields["description"],
        )

        self.assertIn(
            "Record ID: TEST-123",
            fields["description"],
        )

        self.assertEqual(
            set(fields),
            {
                "summary",
                "description",
                "customfield_10078",
                "customfield_10080",
                "customfield_10093",
            },
        )

    def test_source_url_is_sanitized_in_all_payload_fields(self):
        self.configure_context_fields()

        payload = self.service.prepare_request(
            service_desk_id="12",
            request_type_id="100",
            summary="Example problem",
            description="Something is not working.",
            source_url=("https://example.com/events/?token=sensitive-value#example"),
        )

        fields = payload["requestFieldValues"]

        self.assertEqual(
            fields["customfield_10080"],
            "https://example.com/events/",
        )

        self.assertIn(
            "Source URL: https://example.com/events/",
            fields["description"],
        )

        self.assertNotIn(
            "sensitive-value",
            fields["description"],
        )

        self.assertNotIn(
            "#example",
            fields["description"],
        )

    def test_invalid_source_url_is_excluded_from_payload(self):
        self.configure_context_fields()

        payload = self.service.prepare_request(
            service_desk_id="12",
            request_type_id="100",
            summary="Example problem",
            description="Something is not working.",
            source_url="https://user:secret@example.com/events/",
        )

        fields = payload["requestFieldValues"]

        self.assertNotIn("customfield_10080", fields)
        self.assertNotIn("Source URL:", fields["description"])
        self.assertNotIn("secret", fields["description"])

    def test_invalid_additional_context_is_excluded(self):
        payload = self.service.prepare_request(
            service_desk_id="12",
            request_type_id="100",
            summary="Example problem",
            description="Something is not working.",
            additional_context={
                "Salesforce context": {
                    "Record ID": "TEST-123",
                    "Invalid dictionary": {
                        "value": "discard-me",
                    },
                    "Invalid list": ["discard-me"],
                    "Empty value": "",
                    "Oversized value": "x" * 501,
                },
                "Invalid section": "discard-me",
                "Empty section": {},
            },
        )

        description = payload["requestFieldValues"]["description"]

        self.assertIn("Salesforce context", description)
        self.assertIn("Record ID: TEST-123", description)

        for invalid_value in (
            "Invalid dictionary",
            "Invalid list",
            "Empty value",
            "Oversized value",
            "Invalid section",
            "Empty section",
            "discard-me",
        ):
            with self.subTest(value=invalid_value):
                self.assertNotIn(invalid_value, description)

    def test_context_cannot_override_request_fields(self):
        self.configure_context_fields()

        payload = self.service.prepare_request(
            service_desk_id="12",
            request_type_id="100",
            summary="Original summary",
            description="Original description.",
            billing_code="ABC-123",
            source_url="https://example.com/events/",
            additional_context={
                "Diagnostic context": {
                    "summary": "Different summary",
                    "description": "Different description",
                    "customfield_10078": "Different application",
                    "customfield_10080": "Different URL",
                    "customfield_10093": "Different billing code",
                    "raiseOnBehalfOf": "Different account",
                },
            },
        )

        fields = payload["requestFieldValues"]

        self.assertEqual(
            fields["summary"],
            "Original summary",
        )

        self.assertTrue(fields["description"].startswith("Original description."))

        self.assertEqual(
            fields["customfield_10078"],
            {"id": "10172"},
        )

        self.assertEqual(
            fields["customfield_10080"],
            "https://example.com/events/",
        )

        self.assertEqual(
            fields["customfield_10093"],
            "ABC-123",
        )

        self.assertNotIn("raiseOnBehalfOf", fields)
        self.assertNotIn("raiseOnBehalfOf", payload)

    @patch("wagtail_jira_support.context.datetime")
    def test_empty_context_preserves_existing_description(self, mock_datetime):
        mock_datetime.now.return_value = datetime(2026, 12, 2, 11, 30, 45, tzinfo=UTC)

        expected = self.service.prepare_request(
            service_desk_id="12",
            request_type_id="100",
            summary="Example problem",
            description="Something is not working.",
        )

        for additional_context in (None, {}, {"Empty section": {}}):
            with self.subTest(
                additional_context=additional_context,
            ):
                payload = self.service.prepare_request(
                    service_desk_id="12",
                    request_type_id="100",
                    summary="Example problem",
                    description="Something is not working.",
                    additional_context=additional_context,
                )

                self.assertEqual(payload, expected)

    @patch("wagtail_jira_support.context.datetime")
    def test_submit_request_sends_complete_context_to_jira(self, mock_datetime):
        mock_datetime.now.return_value = datetime(2026, 12, 2, 11, 30, 45, tzinfo=UTC)
        self.configure_context_fields()

        self.client.search_users.return_value = [
            {
                "accountId": "example-account-id",
                "emailAddress": "editor@example.com",
                "active": True,
            },
        ]

        self.client.create_request.return_value = {
            "issueKey": "WD-123",
            "issueId": "12345",
            "_links": {
                "web": (
                    "https://example.atlassian.net/"
                    "servicedesk/customer/portal/12/WD-123"
                ),
            },
        }

        result = self.service.submit_request(
            service_desk_id="12",
            request_type_id="100",
            requester_email="editor@example.com",
            summary="Example problem",
            description="Something is not working.",
            billing_code="ABC-123",
            source_url="https://example.com/events/",
            additional_context={
                "Salesforce context": {
                    "Object": "Training Event",
                    "Record ID": "TEST-123",
                },
            },
        )

        self.client.search_users.assert_called_once_with(
            "editor@example.com",
        )

        self.client.create_request.assert_called_once_with(
            service_desk_id="12",
            request_type_id="100",
            raise_on_behalf_of="example-account-id",
            fields={
                "summary": "Example problem",
                "description": (
                    "Something is not working.\n"
                    "\n"
                    "---\n"
                    "Application context\n"
                    "\n"
                    "Application: Example Website\n"
                    "Submitted at: 2026-12-02 11:30:45 UTC\n"
                    "Source URL: https://example.com/events/\n"
                    "\n"
                    "Salesforce context\n"
                    "\n"
                    "Object: Training Event\n"
                    "Record ID: TEST-123"
                ),
                "customfield_10078": {"id": "10172"},
                "customfield_10080": "https://example.com/events/",
                "customfield_10093": "ABC-123",
            },
        )

        self.assertEqual(
            result,
            {
                "issue_key": "WD-123",
                "issue_id": "12345",
                "portal_url": (
                    "https://example.atlassian.net/"
                    "servicedesk/customer/portal/12/WD-123"
                ),
            },
        )
