from unittest.mock import Mock, patch

from django.test import RequestFactory, SimpleTestCase, override_settings

from wagtail_jira_support.providers import (
    MAX_CONTEXT_LENGTH,
    MAX_FIELDS_PER_SECTION,
    MAX_LABEL_LENGTH,
    MAX_SECTIONS,
    MAX_VALUE_LENGTH,
    get_additional_context,
    normalize_context,
)


class NormalizeContextTests(SimpleTestCase):
    """Tests for application-specific context normalization."""

    def test_valid_context(self):
        data = {
            "Salesforce context": {
                "Object": "Training Event",
                "Record ID": "TEST-123",
            },
            "Wagtail context": {
                "Page title": "Events",
            },
        }

        self.assertEqual(normalize_context(data), data)

    def test_empty_context(self):
        self.assertEqual(normalize_context({}), {})

    def test_invalid_context_types(self):
        for value in (None, [], "invalid", 123, True):
            with self.subTest(value=value):
                self.assertEqual(normalize_context(value), {})

    def test_invalid_section_name(self):
        data = {
            123: {"Field": "Value"},
            "Valid section": {"Field": "Value"},
        }

        self.assertEqual(
            normalize_context(data),
            {"Valid section": {"Field": "Value"}},
        )

    def test_empty_section_name(self):
        self.assertEqual(
            normalize_context({"   ": {"Field": "Value"}}),
            {},
        )

    def test_section_name_too_long(self):
        data = {
            "x" * (MAX_LABEL_LENGTH + 1): {
                "Field": "Value",
            },
        }

        self.assertEqual(normalize_context(data), {})

    def test_invalid_section_contents(self):
        data = {
            "Section one": "invalid",
            "Section two": [],
            "Section three": None,
        }

        self.assertEqual(normalize_context(data), {})

    def test_empty_section_is_omitted(self):
        self.assertEqual(
            normalize_context({"Empty section": {}}),
            {},
        )

    def test_invalid_field_label(self):
        data = {
            "Context": {
                123: "Invalid",
                "Valid field": "Value",
            },
        }

        self.assertEqual(
            normalize_context(data),
            {"Context": {"Valid field": "Value"}},
        )

    def test_empty_field_label(self):
        self.assertEqual(
            normalize_context({"Context": {"   ": "Value"}}),
            {},
        )

    def test_field_label_too_long(self):
        data = {
            "Context": {
                "x" * (MAX_LABEL_LENGTH + 1): "Value",
            },
        }

        self.assertEqual(normalize_context(data), {})

    def test_whitespace_is_removed(self):
        data = {
            "  Salesforce context  ": {
                "  Record ID  ": "  TEST-123  ",
            },
        }

        self.assertEqual(
            normalize_context(data),
            {
                "Salesforce context": {
                    "Record ID": "TEST-123",
                },
            },
        )

    def test_scalar_values_are_converted_to_strings(self):
        data = {
            "Context": {
                "Page ID": 298,
                "Decimal": 12.5,
                "Active": True,
                "Inactive": False,
                "Zero": 0,
            },
        }

        self.assertEqual(
            normalize_context(data),
            {
                "Context": {
                    "Page ID": "298",
                    "Decimal": "12.5",
                    "Active": "True",
                    "Inactive": "False",
                    "Zero": "0",
                },
            },
        )

    def test_unsupported_field_values_are_omitted(self):
        data = {
            "Context": {
                "None": None,
                "List": ["value"],
                "Dictionary": {"key": "value"},
                "Tuple": ("value",),
                "Object": object(),
                "Valid": "Value",
            },
        }

        self.assertEqual(
            normalize_context(data),
            {"Context": {"Valid": "Value"}},
        )

    def test_empty_field_values_are_omitted(self):
        data = {
            "Context": {
                "Empty": "",
                "Whitespace": "   ",
                "Valid": "Value",
            },
        }

        self.assertEqual(
            normalize_context(data),
            {"Context": {"Valid": "Value"}},
        )

    def test_field_value_too_long(self):
        data = {
            "Context": {
                "Too long": "x" * (MAX_VALUE_LENGTH + 1),
                "Valid": "Value",
            },
        }

        self.assertEqual(
            normalize_context(data),
            {"Context": {"Valid": "Value"}},
        )

    def test_maximum_label_and_value_lengths_are_accepted(self):
        section = "s" * MAX_LABEL_LENGTH
        label = "l" * MAX_LABEL_LENGTH
        value = "v" * MAX_VALUE_LENGTH

        data = {section: {label: value}}

        self.assertEqual(normalize_context(data), data)

    def test_maximum_number_of_sections(self):
        data = {
            f"Section {index}": {"Field": "Value"} for index in range(MAX_SECTIONS + 2)
        }

        result = normalize_context(data)

        self.assertEqual(len(result), MAX_SECTIONS)

        self.assertEqual(
            list(result),
            list(data)[:MAX_SECTIONS],
        )

    def test_maximum_number_of_fields(self):
        data = {
            "Context": {
                f"Field {index}": "Value" for index in range(MAX_FIELDS_PER_SECTION + 2)
            },
        }

        result = normalize_context(data)

        self.assertEqual(
            len(result["Context"]),
            MAX_FIELDS_PER_SECTION,
        )

        self.assertEqual(
            list(result["Context"]),
            list(data["Context"])[:MAX_FIELDS_PER_SECTION],
        )

    def test_maximum_total_context_length(self):
        data = {
            "Context": {
                f"Field {index}": "x" * MAX_VALUE_LENGTH
                for index in range(MAX_FIELDS_PER_SECTION)
            },
        }

        result = normalize_context(data)

        total_length = sum(
            len(section) + len(label) + len(value)
            for section, fields in result.items()
            for label, value in fields.items()
        )

        self.assertLessEqual(
            total_length,
            MAX_CONTEXT_LENGTH,
        )

        self.assertGreater(len(result["Context"]), 0)

        self.assertLess(
            len(result["Context"]),
            len(data["Context"]),
        )

    def test_original_context_is_not_modified(self):
        data = {
            " Context ": {
                " Page ID ": 298,
                "Empty": None,
            },
        }

        normalize_context(data)

        self.assertEqual(
            data,
            {
                " Context ": {
                    " Page ID ": 298,
                    "Empty": None,
                },
            },
        )


class AdditionalContextTests(SimpleTestCase):
    """Tests for loading host application context providers."""

    def setUp(self):
        self.request = RequestFactory().get("/events/")
        self.page = Mock()

    @override_settings(WAGTAIL_JIRA_SUPPORT={})
    def test_no_provider_configured(self):
        self.assertEqual(
            get_additional_context(self.request),
            {},
        )

    @override_settings(WAGTAIL_JIRA_SUPPORT={"CONTEXT_PROVIDER": None})
    def test_provider_explicitly_disabled(self):
        self.assertEqual(
            get_additional_context(self.request),
            {},
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "CONTEXT_PROVIDER": "example.support.provider",
        }
    )
    @patch("wagtail_jira_support.providers.import_string")
    def test_provider_is_loaded_and_called(self, mock_import):
        provider = Mock(
            return_value={
                "Salesforce context": {
                    "Record ID": "TEST-123",
                },
            },
        )
        mock_import.return_value = provider

        result = get_additional_context(
            self.request,
            page=self.page,
        )

        mock_import.assert_called_once_with(
            "example.support.provider",
        )

        provider.assert_called_once_with(
            request=self.request,
            page=self.page,
        )

        self.assertEqual(
            result,
            {
                "Salesforce context": {
                    "Record ID": "TEST-123",
                },
            },
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "CONTEXT_PROVIDER": "example.support.provider",
        }
    )
    @patch("wagtail_jira_support.providers.import_string")
    def test_provider_without_page(self, mock_import):
        provider = Mock(return_value={})
        mock_import.return_value = provider

        get_additional_context(self.request)

        provider.assert_called_once_with(
            request=self.request,
            page=None,
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "CONTEXT_PROVIDER": "example.support.provider",
        }
    )
    @patch("wagtail_jira_support.providers.import_string")
    def test_provider_result_is_normalized(self, mock_import):
        mock_import.return_value = Mock(
            return_value={
                " Context ": {
                    " Page ID ": 298,
                    "Empty": None,
                },
            },
        )

        self.assertEqual(
            get_additional_context(self.request),
            {"Context": {"Page ID": "298"}},
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "CONTEXT_PROVIDER": "example.support.provider",
        }
    )
    @patch("wagtail_jira_support.providers.import_string")
    def test_invalid_provider_result(self, mock_import):
        mock_import.return_value = Mock(
            return_value=["invalid"],
        )

        self.assertEqual(
            get_additional_context(self.request),
            {},
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "CONTEXT_PROVIDER": "example.support.provider",
        }
    )
    @patch("wagtail_jira_support.providers.import_string")
    def test_provider_import_failure(self, mock_import):
        mock_import.side_effect = ImportError(
            "Unable to import provider",
        )

        with self.assertLogs(
            "wagtail_jira_support.providers",
            level="WARNING",
        ) as logs:
            result = get_additional_context(self.request)

        self.assertEqual(result, {})
        self.assertIn("ImportError", logs.output[0])

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "CONTEXT_PROVIDER": "example.support.provider",
        }
    )
    @patch("wagtail_jira_support.providers.import_string")
    def test_provider_failure_is_isolated(self, mock_import):
        mock_import.return_value = Mock(
            side_effect=RuntimeError("Sensitive diagnostic data"),
        )

        with self.assertLogs(
            "wagtail_jira_support.providers",
            level="WARNING",
        ) as logs:
            result = get_additional_context(self.request)

        self.assertEqual(result, {})
        self.assertIn("RuntimeError", logs.output[0])

        self.assertNotIn(
            "Sensitive diagnostic data",
            logs.output[0],
        )
