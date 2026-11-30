from unittest.mock import Mock

from django.core.exceptions import PermissionDenied
from django.test import RequestFactory, SimpleTestCase, override_settings
from django.urls import reverse
from wagtail import hooks

from wagtail_jira_support.userbar import JiraSupportUserbarItem
from wagtail_jira_support.views import index
from wagtail_jira_support.wagtail_hooks import (
    add_jira_support_userbar_item,
    register_jira_support_menu_item,
)


@override_settings(WAGTAIL_JIRA_SUPPORT={"ENABLED": True})
class SupportMenuTests(SimpleTestCase):
    def setUp(self):
        self.request = RequestFactory().get("/admin/")
        self.request.user = Mock()
        self.request.user.is_authenticated = True
        self.request.user.is_active = True
        self.request.user.has_perm.return_value = True

        self.menu_item = register_jira_support_menu_item()

    def test_menu_label(self):
        self.assertEqual(
            self.menu_item.label,
            "Request support",
        )

    def test_menu_url(self):
        self.assertEqual(
            self.menu_item.url,
            reverse("wagtail_jira_support:index"),
        )

    def test_menu_order(self):
        self.assertEqual(self.menu_item.order, 10000)

    def test_menu_visible_to_authorized_user(self):
        self.assertTrue(self.menu_item.is_shown(self.request))

        self.request.user.has_perm.assert_called_once_with("wagtailadmin.access_admin")

    def test_menu_hidden_from_anonymous_user(self):
        self.request.user.is_authenticated = False

        self.assertFalse(self.menu_item.is_shown(self.request))

    def test_menu_hidden_from_inactive_user(self):
        self.request.user.is_active = False

        self.assertFalse(self.menu_item.is_shown(self.request))

    def test_menu_hidden_from_unauthorized_user(self):
        self.request.user.has_perm.return_value = False

        self.assertFalse(self.menu_item.is_shown(self.request))

    @override_settings(WAGTAIL_JIRA_SUPPORT={"ENABLED": False})
    def test_menu_hidden_when_disabled(self):
        self.assertFalse(self.menu_item.is_shown(self.request))

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "ENABLED": True,
            "MENU_LABEL": "Technical support",
            "MENU_ORDER": 500,
        }
    )
    def test_custom_menu_configuration(self):
        menu_item = register_jira_support_menu_item()

        self.assertEqual(menu_item.label, "Technical support")
        self.assertEqual(menu_item.order, 500)

    def test_view_rejects_anonymous_user(self):
        self.request.user.is_authenticated = False

        with self.assertRaises(PermissionDenied):
            index(self.request)

    def test_view_rejects_inactive_user(self):
        self.request.user.is_active = False

        with self.assertRaises(PermissionDenied):
            index(self.request)

    def test_view_rejects_unauthorized_user(self):
        self.request.user.has_perm.return_value = False

        with self.assertRaises(PermissionDenied):
            index(self.request)

    def test_menu_item_uses_comment_icon(self):
        self.assertEqual(
            self.menu_item.icon_name,
            "comment",
        )

    def test_menu_item_is_registered_in_help_menu(self):
        self.assertIn(
            register_jira_support_menu_item,
            hooks.get_hooks("register_help_menu_item"),
        )

        self.assertNotIn(
            register_jira_support_menu_item,
            hooks.get_hooks("register_admin_menu_item"),
        )


@override_settings(
    WAGTAIL_JIRA_SUPPORT={
        "ENABLED": True,
        "USERBAR_ENABLED": True,
    }
)
class SupportUserbarHookTests(SimpleTestCase):
    """Tests for contextual support item registration."""

    def setUp(self):
        self.request = RequestFactory().get("/events/")

        self.request.user = Mock(
            pk=123,
            is_authenticated=True,
            is_active=True,
        )

        self.request.user.has_perm.return_value = True

        self.page = Mock()
        self.items = []

    def test_userbar_item_is_added_for_authorized_user(self):
        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertEqual(len(self.items), 1)

        self.assertIsInstance(
            self.items[0],
            JiraSupportUserbarItem,
        )

        self.request.user.has_perm.assert_called_once_with(
            "wagtailadmin.access_admin",
        )

    def test_wagtail_page_is_passed_to_userbar_item(self):
        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertIs(
            self.items[0].page,
            self.page,
        )

    def test_userbar_item_supports_non_wagtail_pages(self):
        add_jira_support_userbar_item(
            self.request,
            self.items,
            None,
        )

        self.assertEqual(len(self.items), 1)
        self.assertIsNone(self.items[0].page)

    def test_existing_userbar_items_are_preserved(self):
        existing_item = Mock()
        self.items.append(existing_item)

        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertEqual(len(self.items), 2)
        self.assertIs(self.items[0], existing_item)

        self.assertIsInstance(
            self.items[1],
            JiraSupportUserbarItem,
        )

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "ENABLED": False,
            "USERBAR_ENABLED": True,
        }
    )
    def test_userbar_item_is_not_added_when_package_disabled(self):
        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertEqual(self.items, [])
        self.request.user.has_perm.assert_not_called()

    @override_settings(
        WAGTAIL_JIRA_SUPPORT={
            "ENABLED": True,
            "USERBAR_ENABLED": False,
        }
    )
    def test_userbar_item_is_not_added_when_userbar_disabled(self):
        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertEqual(self.items, [])
        self.request.user.has_perm.assert_not_called()

    @override_settings(WAGTAIL_JIRA_SUPPORT={"ENABLED": True})
    def test_userbar_is_enabled_by_default(self):
        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertEqual(len(self.items), 1)

    def test_userbar_item_is_not_added_for_anonymous_user(self):
        self.request.user.is_authenticated = False

        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertEqual(self.items, [])
        self.request.user.has_perm.assert_not_called()

    def test_userbar_item_is_not_added_for_inactive_user(self):
        self.request.user.is_active = False

        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertEqual(self.items, [])
        self.request.user.has_perm.assert_not_called()

    def test_userbar_item_is_not_added_for_unauthorized_user(self):
        self.request.user.has_perm.return_value = False

        add_jira_support_userbar_item(
            self.request,
            self.items,
            self.page,
        )

        self.assertEqual(self.items, [])

        self.request.user.has_perm.assert_called_once_with(
            "wagtailadmin.access_admin",
        )
