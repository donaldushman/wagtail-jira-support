from copy import deepcopy
from urllib.parse import urlsplit

from django.conf import settings

from .exceptions import JiraConfigurationError

DEFAULTS = {
    "ENABLED": False,
    "SUBMISSION_ENABLED": False,
    "BASE_URL": "",
    "EMAIL": "",
    "API_TOKEN": "",
    "APPLICATION_NAME": "",
    "SUPPORT_ORGANIZATION": "",
    "INTRO_TEXT": "",
    "ENVIRONMENT": "",
    "TIMEOUT": 10,
    "CACHE_TIMEOUT": 3600,
    "MENU_LABEL": "Request support",
    "MENU_ORDER": 10000,
    "SERVICE_DESKS": [],
    "USERBAR_ENABLED": True,
    "USERBAR_LABEL": "Request support",
    "CONTEXT_MAX_AGE": 3600,
    "CONTEXT_PROVIDER": None,
    "SUBMISSION_TOKEN_MAX_AGE": 86400,
    "SUBMISSION_RETENTION_DAYS": 7,
}


def get_settings():
    """Return the merged package configuration."""
    config = deepcopy(DEFAULTS)

    overrides = getattr(settings, "WAGTAIL_JIRA_SUPPORT", {})

    if not isinstance(overrides, dict):
        raise JiraConfigurationError("WAGTAIL_JIRA_SUPPORT must be a dictionary.")

    config.update(deepcopy(overrides))

    return config


def is_enabled():
    """Return whether Jira support is enabled."""
    return get_settings()["ENABLED"]


def is_valid_jira_id(value):
    """Return whether a value is a canonical numeric Jira ID."""
    return (
        isinstance(value, str)
        and 0 < len(value) <= 32
        and value.isascii()
        and value.isdigit()
        and not value.startswith("0")
    )


def validate_settings(config=None):
    """Validate the package configuration."""
    if config is None:
        config = get_settings()

    if type(config["ENABLED"]) is not bool:
        raise JiraConfigurationError("ENABLED must be a boolean.")

    if not config["ENABLED"]:
        return

    for key in ("SUBMISSION_ENABLED", "USERBAR_ENABLED"):
        if type(config[key]) is not bool:
            raise JiraConfigurationError(f"{key} must be a boolean.")

    required_settings = (
        "BASE_URL",
        "EMAIL",
        "API_TOKEN",
        "APPLICATION_NAME",
        "SERVICE_DESKS",
    )

    for key in required_settings:
        if not config.get(key):
            raise JiraConfigurationError(f"WAGTAIL_JIRA_SUPPORT requires {key}.")

    for key in (
        "BASE_URL",
        "EMAIL",
        "API_TOKEN",
        "APPLICATION_NAME",
        "MENU_LABEL",
        "USERBAR_LABEL",
    ):
        value = config[key]

        if not isinstance(value, str) or not value.strip():
            raise JiraConfigurationError(f"{key} must be a non-empty string.")

    if not isinstance(config["ENVIRONMENT"], str):
        raise JiraConfigurationError("ENVIRONMENT must be a string.")

    for key in ("SUPPORT_ORGANIZATION", "INTRO_TEXT"):
        if not isinstance(config[key], str):
            raise JiraConfigurationError(f"{key} must be a string.")

    if len(config["APPLICATION_NAME"]) > 255:
        raise JiraConfigurationError("APPLICATION_NAME cannot exceed 255 characters.")

    try:
        parsed_url = urlsplit(config["BASE_URL"])
        port = parsed_url.port
    except ValueError:
        raise JiraConfigurationError("BASE_URL must be a valid HTTPS URL.") from None

    if (
        parsed_url.scheme != "https"
        or not parsed_url.hostname
        or parsed_url.username is not None
        or parsed_url.password is not None
        or parsed_url.query
        or parsed_url.fragment
        or parsed_url.path not in ("", "/")
        or port == 0
        or any(char.isspace() for char in config["BASE_URL"])
    ):
        raise JiraConfigurationError("BASE_URL must be a valid HTTPS URL.")

    for key in (
        "TIMEOUT",
        "CACHE_TIMEOUT",
        "CONTEXT_MAX_AGE",
        "SUBMISSION_TOKEN_MAX_AGE",
        "SUBMISSION_RETENTION_DAYS",
    ):
        value = config[key]

        if type(value) is not int or value <= 0:
            raise JiraConfigurationError(f"{key} must be a positive integer.")

    if type(config["MENU_ORDER"]) is not int:
        raise JiraConfigurationError("MENU_ORDER must be an integer.")

    retention_seconds = config["SUBMISSION_RETENTION_DAYS"] * 86400

    if retention_seconds <= config["SUBMISSION_TOKEN_MAX_AGE"]:
        raise JiraConfigurationError(
            "SUBMISSION_RETENTION_DAYS must exceed SUBMISSION_TOKEN_MAX_AGE."
        )

    provider = config["CONTEXT_PROVIDER"]

    if provider is not None and (
        not isinstance(provider, str) or not provider.strip() or "." not in provider
    ):
        raise JiraConfigurationError(
            "CONTEXT_PROVIDER must be a dotted import path or None."
        )

    service_desks = config["SERVICE_DESKS"]

    if not isinstance(service_desks, list):
        raise JiraConfigurationError("SERVICE_DESKS must be a list.")

    seen_ids = set()

    for desk in service_desks:
        if not isinstance(desk, dict):
            raise JiraConfigurationError("Each service desk must be a dictionary.")

        desk_id = desk.get("id")

        if not is_valid_jira_id(desk_id):
            raise JiraConfigurationError(
                "Each service desk requires a numeric string ID."
            )

        if desk_id in seen_ids:
            raise JiraConfigurationError("Duplicate service desk ID.")

        seen_ids.add(desk_id)

        request_types = desk.get("request_types")

        if (
            not isinstance(request_types, list)
            or not request_types
            or not all(is_valid_jira_id(value) for value in request_types)
        ):
            raise JiraConfigurationError(
                f"Service desk {desk_id} requires valid request type IDs."
            )

        if len(request_types) != len(set(request_types)):
            raise JiraConfigurationError(
                f"Service desk {desk_id} contains duplicate request type IDs."
            )

        request_type_icons = desk.get("request_type_icons", {})

        if not isinstance(request_type_icons, dict):
            raise JiraConfigurationError(
                f"Service desk {desk_id} request_type_icons must be a dictionary."
            )

        for request_type_id, icon_name in request_type_icons.items():
            if request_type_id not in request_types:
                raise JiraConfigurationError(
                    f"Service desk {desk_id} contains an icon mapping "
                    "for an unconfigured request type."
                )

            if (
                not isinstance(icon_name, str)
                or not icon_name.strip()
                or icon_name != icon_name.strip()
            ):
                raise JiraConfigurationError(
                    f"Service desk {desk_id} contains an invalid icon name."
                )

        default_fields = desk.get("default_fields", {})

        if not isinstance(default_fields, dict):
            raise JiraConfigurationError(
                f"Service desk {desk_id} default_fields must be a dictionary."
            )

        reserved_fields = {
            "summary",
            "description",
            "raiseOnBehalfOf",
        }

        for field_id in default_fields:
            if (
                not isinstance(field_id, str)
                or not field_id.strip()
                or field_id in reserved_fields
            ):
                raise JiraConfigurationError(
                    f"Service desk {desk_id} contains an invalid default field."
                )

        mapped_fields = set()

        for key in ("url_field", "billing_code_field"):
            field_id = desk.get(key)

            if field_id is None:
                continue

            if (
                not isinstance(field_id, str)
                or not field_id.strip()
                or field_id in reserved_fields
            ):
                raise JiraConfigurationError(
                    f"Service desk {desk_id} has an invalid {key}."
                )

            if field_id in mapped_fields:
                raise JiraConfigurationError(
                    f"Service desk {desk_id} contains duplicate field mappings."
                )

            if field_id in default_fields:
                raise JiraConfigurationError(
                    f"Service desk {desk_id} maps a field that also "
                    "has a configured default."
                )

            mapped_fields.add(field_id)
