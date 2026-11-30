from unittest.mock import patch
from urllib.parse import urlencode

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core import signing
from django.test import TestCase, override_settings
from django.urls import reverse

from wagtail_jira_support.context import CONTEXT_SALT
from wagtail_jira_support.exceptions import JiraConnectionError

VALID_CONFIG = {
    "ENABLED": True,
    "BASE_URL": "https://example.atlassian.net",
    "EMAIL": "integration@example.com",
    "API_TOKEN": "test-token",
    "APPLICATION_NAME": "Example Website",
    "ENVIRONMENT": "development",
    "SERVICE_DESKS": [
        {
            "id": "12",
            "request_types": ["100"],
        },
        {
            "id": "52",
            "request_types": ["200"],
        },
    ],
}


SERVICE_DESKS = [
    {
        "id": "12",
        "projectName": "Website Development",
    },
    {
        "id": "52",
        "projectName": "Salesforce Service Desk",
    },
]


REQUEST_TYPES = {
    "12": [
        {
            "id": "100",
            "name": "Report a website problem",
            "description": "Report a problem with the website.",
        },
    ],
    "52": [
        {
            "id": "200",
            "name": "Report an application problem",
            "description": "Report a Salesforce application problem.",
        },
    ],
}


@override_settings(WAGTAIL_JIRA_SUPPORT=VALID_CONFIG)
class SupportIndexTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        user_model = get_user_model()

        cls.authorized_user = user_model.objects.create_user(
            username="editor",
            email="editor@example.com",
            password="test-password",
        )

        permission = Permission.objects.get(
            content_type__app_label="wagtailadmin",
            codename="access_admin",
        )

        cls.authorized_user.user_permissions.add(permission)

        cls.unauthorized_user = user_model.objects.create_user(
            username="regular-user",
            email="user@example.com",
            password="test-password",
        )

    def setUp(self):
        self.url = reverse("wagtail_jira_support:index")

        patcher = patch("wagtail_jira_support.views.JiraSupportService")

        self.service_class = patcher.start()
        self.addCleanup(patcher.stop)

        self.service = self.service_class.return_value

        self.service.get_service_desks.return_value = SERVICE_DESKS

        self.service.get_service_desk_config.side_effect = lambda desk_id: next(
            desk for desk in VALID_CONFIG["SERVICE_DESKS"] if desk["id"] == desk_id
        )

        self.service.get_request_types.side_effect = lambda desk_id: REQUEST_TYPES[
            desk_id
        ]

    def test_url_registration(self):
        self.assertEqual(
            self.url,
            "/admin/jira-support/",
        )

    def test_authorized_user_can_access_page(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)

        self.assertTemplateUsed(
            response,
            "wagtail_jira_support/index.html",
        )

    def test_anonymous_user_cannot_access_page(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 302)

        self.service_class.assert_not_called()

    def test_unauthorized_user_cannot_access_page(self):
        self.client.force_login(self.unauthorized_user)

        response = self.client.get(self.url)

        self.assertIn(response.status_code, (302, 403))

        self.service_class.assert_not_called()

    @override_settings(WAGTAIL_JIRA_SUPPORT={"ENABLED": False})
    def test_disabled_support_returns_404(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 404)

        self.service_class.assert_not_called()

    def test_application_name_is_displayed(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertContains(response, "Example Website")

    def test_service_desks_are_displayed(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertContains(response, "Website Development")
        self.assertContains(response, "Salesforce Service Desk")

    def test_request_types_are_displayed(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertContains(response, "Report a website problem")
        self.assertContains(response, "Report an application problem")

    def test_request_descriptions_are_displayed(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertContains(
            response,
            "Report a problem with the website.",
        )

        self.assertContains(
            response,
            "Report a Salesforce application problem.",
        )

    def test_no_service_desks_available(self):
        self.client.force_login(self.authorized_user)

        self.service.get_service_desks.return_value = []

        response = self.client.get(self.url)

        self.assertContains(
            response,
            "No support options are currently available.",
        )

    def test_no_request_types_available(self):
        self.client.force_login(self.authorized_user)

        self.service.get_request_types.side_effect = None
        self.service.get_request_types.return_value = []

        response = self.client.get(self.url)

        self.assertContains(
            response,
            "No request types are currently available.",
        )

    def test_jira_connection_failure(self):
        self.client.force_login(self.authorized_user)

        self.service.get_service_desks.side_effect = JiraConnectionError(
            "Connection failed."
        )

        with self.assertLogs(
            "wagtail_jira_support.views",
            level="WARNING",
        ):
            response = self.client.get(self.url)

        self.assertContains(
            response,
            "Support options are temporarily unavailable.",
        )

    def test_post_is_not_allowed(self):
        self.client.force_login(self.authorized_user)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 405)

        self.service_class.assert_not_called()

    def test_request_type_links_are_displayed(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        website_url = reverse(
            "wagtail_jira_support:request",
            args=[12, 100],
        )

        salesforce_url = reverse(
            "wagtail_jira_support:request",
            args=[52, 200],
        )

        self.assertContains(
            response,
            f'href="{website_url}"',
        )

        self.assertContains(
            response,
            f'href="{salesforce_url}"',
        )

    def make_context_token(self, user_id=None):
        if user_id is None:
            user_id = self.authorized_user.pk

        return signing.dumps(
            {
                "source_url": "https://example.com/events/",
                "user_id": str(user_id),
                "additional_context": {
                    "Salesforce context": {
                        "Record ID": "TEST-123",
                    },
                },
            },
            salt=CONTEXT_SALT,
        )

    def test_signed_context_is_preserved(self):
        self.client.force_login(self.authorized_user)

        token = self.make_context_token()

        response = self.client.get(
            self.url,
            {"context": token},
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.context["source_url"],
            "https://example.com/events/",
        )

        self.assertEqual(
            response.context["context_token"],
            token,
        )

        self.assertEqual(
            response.context["additional_context"],
            {
                "Salesforce context": {
                    "Record ID": "TEST-123",
                },
            },
        )

    def test_source_url_is_displayed(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(
            self.url,
            {"context": self.make_context_token()},
        )

        self.assertContains(
            response,
            "https://example.com/events/",
        )

    def test_request_type_links_preserve_context(self):
        self.client.force_login(self.authorized_user)

        token = self.make_context_token()

        response = self.client.get(
            self.url,
            {"context": token},
        )

        query = urlencode({"context": token})

        for desk_id, request_type_id in ((12, 100), (52, 200)):
            with self.subTest(
                desk_id=desk_id,
                request_type_id=request_type_id,
            ):
                request_url = reverse(
                    "wagtail_jira_support:request",
                    args=[desk_id, request_type_id],
                )

                self.assertContains(
                    response,
                    f'href="{request_url}?{query}"',
                )

    def test_invalid_context_is_discarded(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(
            self.url,
            {"context": "invalid-token"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["source_url"], "")
        self.assertEqual(response.context["context_token"], "")
        self.assertEqual(response.context["additional_context"], {})

        request_url = reverse(
            "wagtail_jira_support:request",
            args=[12, 100],
        )

        self.assertContains(
            response,
            f'href="{request_url}"',
        )

        self.assertNotContains(response, "invalid-token")

    def test_context_belonging_to_another_user_is_discarded(self):
        self.client.force_login(self.authorized_user)

        token = self.make_context_token(
            user_id=self.unauthorized_user.pk,
        )

        response = self.client.get(
            self.url,
            {"context": token},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["source_url"], "")
        self.assertEqual(response.context["context_token"], "")
        self.assertEqual(response.context["additional_context"], {})

    def test_request_type_metadata_is_not_modified(self):
        self.client.force_login(self.authorized_user)

        self.client.get(
            self.url,
            {"context": self.make_context_token()},
        )

        for request_types in REQUEST_TYPES.values():
            for request_type in request_types:
                self.assertNotIn(
                    "support_url",
                    request_type,
                )

    def test_default_introduction(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertContains(
            response,
            "through the Jira Service Desk.",
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            **VALID_CONFIG,
            "SUPPORT_ORGANIZATION": "Example Organization",
            "MENU_LABEL": "Request organization support",
        }
    )
    def test_organization_is_displayed(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertContains(
            response,
            "through the Example Organization Jira Service Desk.",
        )
        self.assertEqual(
            response.context["page_title"],
            "Request organization support",
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            **VALID_CONFIG,
            "SUPPORT_ORGANIZATION": "Example Organization",
            "INTRO_TEXT": "Requests may be handled by external consultants.",
        }
    )
    def test_custom_introduction(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertContains(
            response,
            "Requests may be handled by external consultants.",
        )
        self.assertNotContains(
            response,
            "Submit a support request for Example Website",
        )
        self.assertContains(
            response,
            "Select the service desk and request type",
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            **VALID_CONFIG,
            "INTRO_TEXT": "<script>alert('example')</script>",
        }
    )
    def test_custom_introduction_is_escaped(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(
            response,
            "<script>alert('example')</script>",
        )

    def test_request_types_without_icons(self):
        self.client.force_login(self.authorized_user)

        response = self.client.get(self.url)

        for desk in response.context["service_desks"]:
            for request_type in desk["request_types"]:
                self.assertEqual(request_type["icon"], "")

    def test_configured_request_type_icons(self):
        self.client.force_login(self.authorized_user)

        self.service.get_service_desk_config.side_effect = lambda desk_id: {
            "request_type_icons": {
                "100": "warning",
                "200": "edit",
            }
        }

        response = self.client.get(self.url)

        desks = response.context["service_desks"]

        self.assertEqual(
            desks[0]["request_types"][0]["icon"],
            "warning",
        )
        self.assertEqual(
            desks[1]["request_types"][0]["icon"],
            "edit",
        )

        self.assertContains(response, "#icon-warning")
        self.assertContains(response, "#icon-edit")

    def test_partial_request_type_icon_configuration(self):
        self.client.force_login(self.authorized_user)

        self.service.get_service_desk_config.side_effect = lambda desk_id: {
            "request_type_icons": {"100": "warning"}
        }

        response = self.client.get(self.url)

        desks = response.context["service_desks"]

        self.assertEqual(
            desks[0]["request_types"][0]["icon"],
            "warning",
        )
        self.assertEqual(
            desks[1]["request_types"][0]["icon"],
            "",
        )
