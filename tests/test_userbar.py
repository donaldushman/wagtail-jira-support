from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import reverse

from wagtail_jira_support.context import resolve_support_context
from wagtail_jira_support.userbar import JiraSupportUserbarItem


@override_settings(
    WAGTAIL_JIRA_SUPPORT={
        "ENABLED": True,
        "USERBAR_ENABLED": True,
        "CONTEXT_PROVIDER": None,
    }
)
class JiraSupportUserbarItemTests(SimpleTestCase):
    """Tests for the contextual Wagtail user bar item."""

    def setUp(self):
        self.request = RequestFactory().get("/events/")

        self.request.user = Mock(
            pk=123,
            is_authenticated=True,
            is_active=True,
        )

        self.request.user.has_perm.return_value = True

        self.page = Mock()
        self.support_url = reverse("wagtail_jira_support:index")

    def test_template_name(self):
        item = JiraSupportUserbarItem()

        self.assertEqual(
            item.template_name,
            "wagtail_jira_support/userbar_item.html",
        )

    def test_page_is_optional(self):
        item = JiraSupportUserbarItem()

        self.assertIsNone(item.page)

    def test_page_is_preserved(self):
        item = JiraSupportUserbarItem(page=self.page)

        self.assertIs(item.page, self.page)

    @patch("wagtail_jira_support.userbar.create_source_context")
    def test_context_without_request(self, mock_create_context):
        item = JiraSupportUserbarItem(page=self.page)

        context = item.get_context_data({})

        self.assertEqual(
            context["support_url"],
            self.support_url,
        )

        mock_create_context.assert_not_called()

    @patch("wagtail_jira_support.userbar.create_source_context")
    def test_request_and_page_are_passed_to_context_creator(
        self,
        mock_create_context,
    ):
        mock_create_context.return_value = "example-token"

        item = JiraSupportUserbarItem(page=self.page)

        item.get_context_data({"request": self.request})

        mock_create_context.assert_called_once_with(
            self.request,
            page=self.page,
        )

    @patch("wagtail_jira_support.userbar.create_source_context")
    def test_support_url_includes_context_token(
        self,
        mock_create_context,
    ):
        mock_create_context.return_value = "example-token"

        item = JiraSupportUserbarItem(page=self.page)

        context = item.get_context_data({"request": self.request})

        self.assertEqual(
            context["support_url"],
            f"{self.support_url}?context=example-token",
        )

    @patch("wagtail_jira_support.userbar.create_source_context")
    def test_context_token_is_url_encoded(
        self,
        mock_create_context,
    ):
        token = "example:token+with/special=characters&"

        mock_create_context.return_value = token

        item = JiraSupportUserbarItem()

        context = item.get_context_data({"request": self.request})

        parsed = urlsplit(context["support_url"])

        self.assertEqual(parsed.path, self.support_url)

        self.assertEqual(
            parse_qs(parsed.query),
            {"context": [token]},
        )

    @patch("wagtail_jira_support.userbar.create_source_context")
    def test_support_url_without_context_token(
        self,
        mock_create_context,
    ):
        mock_create_context.return_value = ""

        item = JiraSupportUserbarItem(page=self.page)

        context = item.get_context_data({"request": self.request})

        self.assertEqual(
            context["support_url"],
            self.support_url,
        )

    @patch("wagtail_jira_support.userbar.create_source_context")
    def test_non_wagtail_page(
        self,
        mock_create_context,
    ):
        mock_create_context.return_value = "example-token"

        item = JiraSupportUserbarItem()

        context = item.get_context_data({"request": self.request})

        mock_create_context.assert_called_once_with(
            self.request,
            page=None,
        )

        self.assertEqual(
            context["support_url"],
            f"{self.support_url}?context=example-token",
        )

    def test_generated_token_contains_valid_source_context(self):
        item = JiraSupportUserbarItem()

        context = item.get_context_data({"request": self.request})

        parsed = urlsplit(context["support_url"])
        token = parse_qs(parsed.query)["context"][0]

        self.assertEqual(
            resolve_support_context(self.request, token),
            {
                "source_url": "http://testserver/events/",
                "additional_context": {},
            },
        )

    def test_unauthorized_user_receives_no_context_token(self):
        self.request.user.has_perm.return_value = False

        item = JiraSupportUserbarItem()

        context = item.get_context_data({"request": self.request})

        self.assertEqual(
            context["support_url"],
            self.support_url,
        )

    def test_template_renders_support_link(self):
        item = JiraSupportUserbarItem()

        result = item.render_html({"request": self.request})

        self.assertIn("Request support", result)
        self.assertIn(self.support_url, result)
        self.assertIn("context=", result)
        self.assertIn('target="_parent"', result)
        self.assertIn('role="menuitem"', result)

    def test_default_userbar_label(self):
        item = JiraSupportUserbarItem()

        context = item.get_context_data({})

        self.assertEqual(
            context["userbar_label"],
            "Request support",
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "ENABLED": True,
            "USERBAR_LABEL": "Contact technical support",
            "MENU_LABEL": "Request Slipstream support",
        }
    )
    def test_custom_userbar_label(self):
        item = JiraSupportUserbarItem()

        context = item.get_context_data({})
        result = item.render_html({"request": self.request})

        self.assertEqual(
            context["userbar_label"],
            "Contact technical support",
        )

        self.assertIn("Contact technical support", result)
        self.assertNotIn("Request Slipstream support", result)

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "ENABLED": True,
            "USERBAR_LABEL": "Support <script>alert(1)</script>",
        }
    )
    def test_userbar_label_is_html_escaped(self):
        item = JiraSupportUserbarItem()

        result = item.render_html({"request": self.request})

        self.assertIn(
            "Support &lt;script&gt;alert(1)&lt;/script&gt;",
            result,
        )

        self.assertNotIn("<script>alert(1)</script>", result)
