from django.test import SimpleTestCase, override_settings

from wagtail_jira_support.conf import (
    get_settings,
    is_enabled,
    validate_settings,
)
from wagtail_jira_support.exceptions import JiraConfigurationError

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
            "default_fields": {
                "customfield_10000": {
                    "id": "20000",
                },
            },
        },
    ],
}


class ConfigurationTests(SimpleTestCase):
    @override_settings(WAGTAIL_JIRA_SUPPORT={})
    def test_disabled_by_default(self):
        self.assertFalse(is_enabled())

    @override_settings(WAGTAIL_JIRA_SUPPORT={})
    def test_default_settings(self):
        config = get_settings()

        self.assertEqual(config["TIMEOUT"], 10)
        self.assertEqual(config["CACHE_TIMEOUT"], 3600)
        self.assertEqual(config["MENU_LABEL"], "Request support")
        self.assertEqual(config["USERBAR_LABEL"], "Request support")
        self.assertEqual(config["SUPPORT_ORGANIZATION"], "")
        self.assertEqual(config["INTRO_TEXT"], "")
        self.assertEqual(
            config["SUBMISSION_TOKEN_MAX_AGE"],
            86400,
        )

        self.assertEqual(
            config["SUBMISSION_RETENTION_DAYS"],
            7,
        )

    @override_settings(WAGTAIL_JIRA_SUPPORT={"TIMEOUT": 20})
    def test_settings_override_defaults(self):
        self.assertEqual(get_settings()["TIMEOUT"], 20)

    @override_settings(WAGTAIL_JIRA_SUPPORT={})
    def test_disabled_configuration_does_not_require_credentials(self):
        validate_settings()

    @override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
    def test_valid_configuration(self):
        self.assertTrue(is_enabled())
        validate_settings()

    @override_settings(WAGTAIL_JIRA_SUPPORT={"ENABLED": True})
    def test_missing_required_settings(self):
        with self.assertRaises(JiraConfigurationError):
            validate_settings()

    @override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
    def test_invalid_base_url(self):
        config = get_settings()
        config["BASE_URL"] = "http://example.atlassian.net"

        with self.assertRaises(JiraConfigurationError):
            validate_settings(config)

    @override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
    def test_invalid_timeout(self):
        config = get_settings()
        config["TIMEOUT"] = 0

        with self.assertRaises(JiraConfigurationError):
            validate_settings(config)

    @override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
    def test_invalid_service_desk(self):
        config = get_settings()
        config["SERVICE_DESKS"] = [{}]

        with self.assertRaises(JiraConfigurationError):
            validate_settings(config)

    @override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
    def test_missing_request_types(self):
        config = get_settings()
        config["SERVICE_DESKS"][0]["request_types"] = []

        with self.assertRaises(JiraConfigurationError):
            validate_settings(config)

    @override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
    def test_duplicate_service_desks(self):
        config = get_settings()
        config["SERVICE_DESKS"].append(config["SERVICE_DESKS"][0].copy())

        with self.assertRaises(JiraConfigurationError):
            validate_settings(config)

    @override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
    def test_configuration_is_independent(self):
        config = get_settings()
        config["SERVICE_DESKS"][0]["request_types"].append("999")

        fresh_config = get_settings()

        self.assertNotIn(
            "999",
            fresh_config["SERVICE_DESKS"][0]["request_types"],
        )

    @override_settings(WAGTAIL_JIRA_SUPPORT="invalid")
    def test_invalid_settings_type(self):
        with self.assertRaises(JiraConfigurationError):
            get_settings()


@override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
class ConfigurationValidationTests(SimpleTestCase):
    def test_invalid_boolean_settings(self):
        for key in (
            "ENABLED",
            "SUBMISSION_ENABLED",
            "USERBAR_ENABLED",
        ):
            for value in ("true", 1, None):
                with self.subTest(key=key, value=value):
                    config = get_settings()
                    config[key] = value

                    with self.assertRaisesRegex(
                        JiraConfigurationError,
                        key,
                    ):
                        validate_settings(config)

    def test_invalid_string_settings(self):
        for key in (
            "BASE_URL",
            "EMAIL",
            "API_TOKEN",
            "APPLICATION_NAME",
            "MENU_LABEL",
            "USERBAR_LABEL",
        ):
            for value in (123, " ", ["example"]):
                with self.subTest(key=key, value=value):
                    config = get_settings()
                    config[key] = value

                    with self.assertRaisesRegex(
                        JiraConfigurationError,
                        key,
                    ):
                        validate_settings(config)

    def test_invalid_environment(self):
        config = get_settings()
        config["ENVIRONMENT"] = 123

        with self.assertRaisesRegex(
            JiraConfigurationError,
            "ENVIRONMENT",
        ):
            validate_settings(config)

    def test_valid_optional_string_settings(self):
        for key in ("SUPPORT_ORGANIZATION", "INTRO_TEXT"):
            for value in ("", " ", "Example text"):
                with self.subTest(key=key, value=value):
                    config = get_settings()
                    config[key] = value

                    validate_settings(config)

    def test_invalid_optional_string_settings(self):
        for key in ("SUPPORT_ORGANIZATION", "INTRO_TEXT"):
            for value in (None, 123, True, [], {}):
                with self.subTest(key=key, value=value):
                    config = get_settings()
                    config[key] = value

                    with self.assertRaisesRegex(
                        JiraConfigurationError,
                        key,
                    ):
                        validate_settings(config)

    def test_oversized_application_name(self):
        config = get_settings()
        config["APPLICATION_NAME"] = "x" * 256

        with self.assertRaisesRegex(
            JiraConfigurationError,
            "APPLICATION_NAME",
        ):
            validate_settings(config)

    def test_invalid_base_urls(self):
        for url in (
            "http://example.atlassian.net",
            "https://",
            "https://user@example.atlassian.net",
            "https://user:password@example.atlassian.net",
            "https://example.atlassian.net?token=secret",
            "https://example.atlassian.net#fragment",
            "https://example.atlassian.net:invalid",
            "https://example.atlassian.net:99999",
            "https://example.atlassian.net:0",
            "https://example.atlassian.net/jira/",
            "https://example .atlassian.net",
            "https://[invalid",
        ):
            with self.subTest(url=url):
                config = get_settings()
                config["BASE_URL"] = url

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "BASE_URL",
                ):
                    validate_settings(config)

    def test_valid_base_urls(self):
        for url in (
            "https://example.atlassian.net",
            "https://example.atlassian.net/",
            "https://example.atlassian.net:443",
        ):
            with self.subTest(url=url):
                config = get_settings()
                config["BASE_URL"] = url

                validate_settings(config)

    def test_invalid_positive_integer_settings(self):
        for key in (
            "TIMEOUT",
            "CACHE_TIMEOUT",
            "CONTEXT_MAX_AGE",
            "SUBMISSION_TOKEN_MAX_AGE",
            "SUBMISSION_RETENTION_DAYS",
        ):
            for value in (0, -1, True, "3600", 1.5, None):
                with self.subTest(key=key, value=value):
                    config = get_settings()
                    config[key] = value

                    with self.assertRaisesRegex(
                        JiraConfigurationError,
                        key,
                    ):
                        validate_settings(config)

    def test_invalid_menu_order(self):
        for value in (True, "10000", None):
            with self.subTest(value=value):
                config = get_settings()
                config["MENU_ORDER"] = value

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "MENU_ORDER",
                ):
                    validate_settings(config)

    def test_retention_must_exceed_token_lifetime(self):
        for token_age in (86400, 172800):
            with self.subTest(token_age=token_age):
                config = get_settings()
                config["SUBMISSION_TOKEN_MAX_AGE"] = token_age
                config["SUBMISSION_RETENTION_DAYS"] = 1

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "SUBMISSION_RETENTION_DAYS",
                ):
                    validate_settings(config)

    def test_custom_submission_settings(self):
        config = get_settings()
        config["SUBMISSION_TOKEN_MAX_AGE"] = 3600
        config["SUBMISSION_RETENTION_DAYS"] = 1

        validate_settings(config)

    def test_invalid_context_provider(self):
        for value in ("", " ", "provider", 123, True):
            with self.subTest(value=value):
                config = get_settings()
                config["CONTEXT_PROVIDER"] = value

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "CONTEXT_PROVIDER",
                ):
                    validate_settings(config)

    def test_valid_context_provider(self):
        config = get_settings()
        config["CONTEXT_PROVIDER"] = "example.support.get_support_context"

        validate_settings(config)

    def test_service_desks_must_be_a_list(self):
        config = get_settings()
        config["SERVICE_DESKS"] = {"id": "12"}

        with self.assertRaisesRegex(
            JiraConfigurationError,
            "SERVICE_DESKS must be a list",
        ):
            validate_settings(config)

    def test_service_desk_must_be_a_dictionary(self):
        config = get_settings()
        config["SERVICE_DESKS"] = ["12"]

        with self.assertRaisesRegex(
            JiraConfigurationError,
            "Each service desk must be a dictionary",
        ):
            validate_settings(config)

    def test_invalid_service_desk_ids(self):
        for value in (
            12,
            "",
            "0",
            "012",
            "-12",
            "12.5",
            "１２",
            "²",
            "1" * 33,
        ):
            with self.subTest(value=value):
                config = get_settings()
                config["SERVICE_DESKS"][0]["id"] = value

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "numeric string ID",
                ):
                    validate_settings(config)

    def test_invalid_request_type_ids(self):
        for value in (
            100,
            "",
            "0",
            "0100",
            "-100",
            "１００",
            "²",
            "1" * 33,
        ):
            with self.subTest(value=value):
                config = get_settings()

                config["SERVICE_DESKS"][0]["request_types"] = [
                    value,
                ]

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "valid request type IDs",
                ):
                    validate_settings(config)

    def test_duplicate_request_type_ids(self):
        config = get_settings()

        config["SERVICE_DESKS"][0]["request_types"] = [
            "100",
            "100",
        ]

        with self.assertRaisesRegex(
            JiraConfigurationError,
            "duplicate request type IDs",
        ):
            validate_settings(config)

    def test_valid_request_type_icons(self):
        for icons in (
            {},
            {"100": "warning"},
            {"100": "warning", "101": "edit"},
            {"100": "custom-support-icon"},
        ):
            with self.subTest(icons=icons):
                config = get_settings()

                config["SERVICE_DESKS"][0]["request_type_icons"] = icons

                validate_settings(config)

    def test_request_type_icons_must_be_a_dictionary(self):
        for value in (None, [], "warning", 123, True):
            with self.subTest(value=value):
                config = get_settings()

                config["SERVICE_DESKS"][0]["request_type_icons"] = value

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "request_type_icons must be a dictionary",
                ):
                    validate_settings(config)

    def test_icons_for_unconfigured_request_types(self):
        for request_type_id in ("999", 100, "", "0100"):
            with self.subTest(request_type_id=request_type_id):
                config = get_settings()

                config["SERVICE_DESKS"][0]["request_type_icons"] = {
                    request_type_id: "warning",
                }

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "unconfigured request type",
                ):
                    validate_settings(config)

    def test_invalid_request_type_icon_names(self):
        for value in (
            None,
            123,
            True,
            [],
            {},
            "",
            " ",
            " warning",
            "warning ",
        ):
            with self.subTest(value=value):
                config = get_settings()

                config["SERVICE_DESKS"][0]["request_type_icons"] = {
                    "100": value,
                }

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "invalid icon name",
                ):
                    validate_settings(config)

    def test_default_fields_must_be_a_dictionary(self):
        config = get_settings()
        config["SERVICE_DESKS"][0]["default_fields"] = []

        with self.assertRaisesRegex(
            JiraConfigurationError,
            "default_fields must be a dictionary",
        ):
            validate_settings(config)

    def test_invalid_default_field_ids(self):
        for field_id in (
            "",
            " ",
            123,
            "summary",
            "description",
            "raiseOnBehalfOf",
        ):
            with self.subTest(field_id=field_id):
                config = get_settings()

                config["SERVICE_DESKS"][0]["default_fields"] = {
                    field_id: "example",
                }

                with self.assertRaisesRegex(
                    JiraConfigurationError,
                    "invalid default field",
                ):
                    validate_settings(config)

    def test_invalid_optional_field_mappings(self):
        for key in ("url_field", "billing_code_field"):
            for value in (
                "",
                " ",
                123,
                "summary",
                "description",
                "raiseOnBehalfOf",
            ):
                with self.subTest(key=key, value=value):
                    config = get_settings()
                    config["SERVICE_DESKS"][0][key] = value

                    with self.assertRaisesRegex(
                        JiraConfigurationError,
                        f"invalid {key}",
                    ):
                        validate_settings(config)

    def test_duplicate_optional_field_mappings(self):
        config = get_settings()
        desk = config["SERVICE_DESKS"][0]

        desk["url_field"] = "customfield_10080"
        desk["billing_code_field"] = "customfield_10080"

        with self.assertRaisesRegex(
            JiraConfigurationError,
            "duplicate field mappings",
        ):
            validate_settings(config)

    def test_optional_mapping_conflicts_with_default_field(self):
        config = get_settings()

        config["SERVICE_DESKS"][0]["url_field"] = "customfield_10000"

        with self.assertRaisesRegex(
            JiraConfigurationError,
            "configured default",
        ):
            validate_settings(config)

    def test_valid_optional_field_mappings(self):
        config = get_settings()
        desk = config["SERVICE_DESKS"][0]

        desk["url_field"] = "customfield_10080"
        desk["billing_code_field"] = "customfield_10093"

        validate_settings(config)

    def test_none_optional_field_mappings(self):
        config = get_settings()
        desk = config["SERVICE_DESKS"][0]

        desk["url_field"] = None
        desk["billing_code_field"] = None

        validate_settings(config)
