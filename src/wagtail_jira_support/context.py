from datetime import UTC, datetime
from urllib.parse import urlsplit, urlunsplit

from django.core import signing

from .conf import get_settings
from .providers import get_additional_context, normalize_context


def sanitize_source_url(url):
    """Remove potentially sensitive components from a source URL."""
    if not isinstance(url, str) or not url.strip():
        return ""

    try:
        parsed = urlsplit(url.strip())

        if parsed.scheme not in ("http", "https"):
            return ""

        if not parsed.hostname:
            return ""

        if parsed.username is not None or parsed.password is not None:
            return ""

        # Accessing port also validates its format.
        _ = parsed.port

        return urlunsplit(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path or "/",
                "",
                "",
            )
        )
    except ValueError:
        return ""


def build_description(
    description,
    application_name,
    environment="",
    source_url="",
    additional_context=None,
):
    """Build a Jira description with application-specific context."""
    submitted_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")

    lines = [
        description.strip(),
        "",
        "---",
        "Application context",
        "",
        f"Application: {application_name}",
    ]

    if environment:
        lines.append(f"Environment: {environment}")

    lines.append(f"Submitted at: {submitted_at}")

    source_url = sanitize_source_url(source_url)

    if source_url:
        lines.append(f"Source URL: {source_url}")

    for section, fields in normalize_context(additional_context).items():
        lines.extend(["", section, ""])

        for label, value in fields.items():
            lines.append(f"{label}: {value}")

    return "\n".join(lines)


CONTEXT_SALT = "wagtail_jira_support.source_context"
MAX_CONTEXT_TOKEN_LENGTH = 4096


def create_source_context(request, page=None):
    """Create a signed token containing the current page context."""
    if not (
        request.user.is_authenticated
        and request.user.is_active
        and request.user.has_perm("wagtailadmin.access_admin")
    ):
        return ""

    source_url = sanitize_source_url(request.build_absolute_uri(request.path))

    if not source_url:
        return ""

    additional_context = get_additional_context(
        request=request,
        page=page,
    )

    data = {
        "source_url": source_url,
        "user_id": str(request.user.pk),
        "additional_context": additional_context,
    }

    token = signing.dumps(
        data,
        salt=CONTEXT_SALT,
    )

    if len(token) <= MAX_CONTEXT_TOKEN_LENGTH:
        return token

    # Preserve the source URL if additional context is too large.
    data["additional_context"] = {}

    token = signing.dumps(
        data,
        salt=CONTEXT_SALT,
    )

    if len(token) <= MAX_CONTEXT_TOKEN_LENGTH:
        return token

    return ""


def resolve_support_context(request, token):
    """Return validated support context from a signed token."""
    if not isinstance(token, str) or not token or len(token) > MAX_CONTEXT_TOKEN_LENGTH:
        return {}

    if not (
        request.user.is_authenticated
        and request.user.is_active
        and request.user.has_perm("wagtailadmin.access_admin")
    ):
        return {}

    try:
        data = signing.loads(
            token,
            salt=CONTEXT_SALT,
            max_age=get_settings()["CONTEXT_MAX_AGE"],
        )
    except signing.BadSignature:
        return {}

    if not isinstance(data, dict):
        return {}

    if data.get("user_id") != str(request.user.pk):
        return {}

    source_url = sanitize_source_url(data.get("source_url"))

    if not source_url:
        return {}

    return {
        "source_url": source_url,
        "additional_context": normalize_context(data.get("additional_context", {})),
    }


def resolve_source_context(request, token):
    """Return the source URL from a valid signed context token."""
    return resolve_support_context(
        request,
        token,
    ).get("source_url", "")


def validate_portal_url(url, base_url):
    """Return a portal URL only if it belongs to the configured Jira instance."""
    if not isinstance(url, str) or not url:
        return ""

    try:
        parsed = urlsplit(url)
        base = urlsplit(base_url)

        if (
            parsed.scheme != "https"
            or parsed.hostname != base.hostname
            or parsed.port != base.port
            or parsed.username is not None
            or parsed.password is not None
            or not parsed.path.startswith("/servicedesk/customer/portal/")
        ):
            return ""

        return urlunsplit(
            (
                parsed.scheme,
                parsed.netloc,
                parsed.path,
                "",
                "",
            )
        )

    except ValueError:
        return ""
