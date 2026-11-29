import logging

from django.utils.module_loading import import_string

from .conf import get_settings

logger = logging.getLogger(__name__)

MAX_SECTIONS = 5
MAX_FIELDS_PER_SECTION = 10
MAX_LABEL_LENGTH = 100
MAX_VALUE_LENGTH = 500
MAX_CONTEXT_LENGTH = 2000


def normalize_context(data):
    """Validate and normalize application-specific support context."""
    if not isinstance(data, dict):
        return {}

    result = {}
    total_length = 0

    for section, fields in data.items():
        if len(result) >= MAX_SECTIONS:
            break

        if not isinstance(section, str):
            continue

        section = section.strip()

        if not section or len(section) > MAX_LABEL_LENGTH:
            continue

        if not isinstance(fields, dict):
            continue

        normalized_fields = {}

        for label, value in fields.items():
            if len(normalized_fields) >= MAX_FIELDS_PER_SECTION:
                break

            if not isinstance(label, str):
                continue

            label = label.strip()

            if not label or len(label) > MAX_LABEL_LENGTH:
                continue

            if not isinstance(value, (str, int, float, bool)):
                continue

            value = str(value).strip()

            if not value or len(value) > MAX_VALUE_LENGTH:
                continue

            field_length = len(section) + len(label) + len(value)

            if total_length + field_length > MAX_CONTEXT_LENGTH:
                continue

            normalized_fields[label] = value
            total_length += field_length

        if normalized_fields:
            result[section] = normalized_fields

    return result


def get_additional_context(request, page=None):
    """Retrieve optional context from the configured provider."""
    provider_path = get_settings()["CONTEXT_PROVIDER"]

    if not provider_path:
        return {}

    try:
        provider = import_string(provider_path)

        data = provider(
            request=request,
            page=page,
        )

        return normalize_context(data)

    # A host application's context provider must not prevent
    # the page or support interface from rendering.
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "Unable to retrieve additional support context: %s",
            type(exc).__name__,
        )

        return {}
