from urllib.parse import urlencode

from django.urls import reverse
from wagtail.admin.userbar import BaseItem

from .conf import get_settings
from .context import create_source_context


class JiraSupportUserbarItem(BaseItem):
    """Contextual support request link for the Wagtail user bar."""

    template_name = "wagtail_jira_support/userbar_item.html"

    def __init__(self, page=None):
        self.page = page

    def get_context_data(self, parent_context):
        context = super().get_context_data(parent_context)

        request = parent_context.get("request")

        support_url = reverse("wagtail_jira_support:index")

        if request is not None:
            token = create_source_context(
                request,
                page=self.page,
            )

            if token:
                query = urlencode({"context": token})
                support_url = f"{support_url}?{query}"

        context["support_url"] = support_url
        context["userbar_label"] = get_settings()["USERBAR_LABEL"]

        return context
