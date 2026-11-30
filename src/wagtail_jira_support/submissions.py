import time
import uuid
from datetime import UTC, datetime

from django.core import signing
from django.db import DatabaseError, connection, transaction
from django.utils import timezone

from .conf import get_settings, is_valid_jira_id
from .exceptions import (
    JiraSubmissionStateError,
    JiraSubmissionTokenError,
)
from .models import SupportSubmission

SUBMISSION_SALT = "wagtail_jira_support.submission"
MAX_SUBMISSION_TOKEN_LENGTH = 2048


def get_user_identifier(user):
    """Return the identifier of an authorized support requester."""
    if not (
        user.is_authenticated
        and user.is_active
        and user.has_perm("wagtailadmin.access_admin")
    ):
        raise JiraSubmissionTokenError("An authorized user is required.")

    if user.pk is None:
        raise JiraSubmissionTokenError("The requester has no valid user identifier.")

    user_id = str(user.pk)

    if not user_id or len(user_id) > 255:
        raise JiraSubmissionTokenError("The requester has no valid user identifier.")

    return user_id


def create_submission_token(
    user,
    service_desk_id,
    request_type_id,
):
    """Create a signed, user-bound support submission token."""
    user_id = get_user_identifier(user)

    service_desk_id = str(service_desk_id)
    request_type_id = str(request_type_id)

    if not (is_valid_jira_id(service_desk_id) and is_valid_jira_id(request_type_id)):
        raise JiraSubmissionTokenError("Invalid support request identifiers.")

    expires_at = int(time.time()) + get_settings()["SUBMISSION_TOKEN_MAX_AGE"]

    return signing.dumps(
        {
            "submission_id": str(uuid.uuid4()),
            "user_id": user_id,
            "service_desk_id": service_desk_id,
            "request_type_id": request_type_id,
            "expires_at": expires_at,
        },
        salt=SUBMISSION_SALT,
    )


def resolve_submission_token(
    user,
    token,
    service_desk_id=None,
    request_type_id=None,
):
    """Validate and resolve a signed support submission token."""
    user_id = get_user_identifier(user)

    if (
        not isinstance(token, str)
        or not token
        or len(token) > MAX_SUBMISSION_TOKEN_LENGTH
    ):
        raise JiraSubmissionTokenError("The submission token is missing or invalid.")

    try:
        data = signing.loads(
            token,
            salt=SUBMISSION_SALT,
            max_age=get_settings()["SUBMISSION_TOKEN_MAX_AGE"],
        )

    except signing.BadSignature:
        raise JiraSubmissionTokenError(
            "The submission token has expired or is invalid."
        ) from None

    if not isinstance(data, dict):
        raise JiraSubmissionTokenError("The submission token is invalid.")

    # The original expiration cannot be extended by changing
    # SUBMISSION_TOKEN_MAX_AGE after the token has been issued.
    expires_at = data.get("expires_at")

    if type(expires_at) is not int:
        raise JiraSubmissionTokenError(
            "The submission token has an invalid expiration."
        )

    if time.time() >= expires_at:
        raise JiraSubmissionTokenError("The submission token has expired.")

    try:
        expiration = datetime.fromtimestamp(
            expires_at,
            tz=UTC,
        )

    except (OverflowError, OSError, ValueError):
        raise JiraSubmissionTokenError(
            "The submission token has an invalid expiration."
        ) from None

    if data.get("user_id") != user_id:
        raise JiraSubmissionTokenError("The submission token belongs to another user.")

    try:
        submission_id = uuid.UUID(data["submission_id"])

    except (KeyError, ValueError, TypeError, AttributeError):
        raise JiraSubmissionTokenError(
            "The submission identifier is invalid."
        ) from None

    token_desk_id = data.get("service_desk_id")
    token_type_id = data.get("request_type_id")

    if not (is_valid_jira_id(token_desk_id) and is_valid_jira_id(token_type_id)):
        raise JiraSubmissionTokenError("Invalid support request identifiers.")

    if service_desk_id is not None and token_desk_id != str(service_desk_id):
        raise JiraSubmissionTokenError(
            "The submission token belongs to another service desk."
        )

    if request_type_id is not None and token_type_id != str(request_type_id):
        raise JiraSubmissionTokenError(
            "The submission token belongs to another request type."
        )

    return {
        "submission_id": submission_id,
        "user_id": user_id,
        "service_desk_id": token_desk_id,
        "request_type_id": token_type_id,
        "expires_at": expiration,
    }


def claim_submission(
    user,
    token,
    service_desk_id,
    request_type_id,
):
    """Atomically claim a submission before contacting Jira."""
    data = resolve_submission_token(
        user=user,
        token=token,
        service_desk_id=service_desk_id,
        request_type_id=request_type_id,
    )

    try:
        # A durable atomic block cannot guarantee a committed
        # claim when database autocommit is manually disabled.
        if not connection.in_atomic_block and not connection.get_autocommit():
            raise JiraSubmissionStateError(
                "Database autocommit must be enabled for support submissions."
            )

        # Commit the claim before the caller contacts Jira.
        # The primary key prevents competing workers from
        # independently claiming the same submission.
        with transaction.atomic(durable=True):
            submission, created = SupportSubmission.objects.get_or_create(
                pk=data["submission_id"],
                defaults={
                    "user_id": data["user_id"],
                    "service_desk_id": data["service_desk_id"],
                    "request_type_id": data["request_type_id"],
                    "expires_at": data["expires_at"],
                },
            )

            validate_submission_identity(
                submission,
                data,
            )

    except (DatabaseError, RuntimeError):
        raise JiraSubmissionStateError(
            "Unable to safely claim the support submission."
        ) from None

    return submission, created


def validate_submission_identity(submission, data):
    """Verify that a stored submission matches its signed token."""
    if (
        submission.user_id != data["user_id"]
        or submission.service_desk_id != data["service_desk_id"]
        or submission.request_type_id != data["request_type_id"]
        or submission.expires_at != data["expires_at"]
    ):
        raise JiraSubmissionTokenError(
            "The submission does not match the original request."
        )


def get_submission(user, token):
    """Retrieve a submission belonging to the current requester."""
    data = resolve_submission_token(
        user=user,
        token=token,
    )

    try:
        submission = SupportSubmission.objects.filter(
            pk=data["submission_id"],
        ).first()

    except DatabaseError:
        raise JiraSubmissionStateError(
            "Unable to retrieve the support submission."
        ) from None

    if submission is not None:
        validate_submission_identity(
            submission,
            data,
        )

    return submission


def complete_submission(
    submission,
    issue_key,
    portal_url,
    service_desk_name,
    request_type_name,
    application_name,
):
    """Record a successfully created Jira support request."""
    if not isinstance(issue_key, str) or not issue_key.strip():
        raise JiraSubmissionStateError("A valid Jira issue key is required.")

    update_pending_submission(
        submission,
        status=SupportSubmission.Status.COMPLETED,
        issue_key=issue_key.strip(),
        portal_url=portal_url,
        service_desk_name=service_desk_name,
        request_type_name=request_type_name,
        application_name=application_name,
    )


def mark_submission_uncertain(submission):
    """Retain a claim when the Jira submission outcome is unknown."""
    update_pending_submission(
        submission,
        status=SupportSubmission.Status.UNCERTAIN,
    )


def update_pending_submission(submission, **values):
    """Update a submission only while it remains pending."""
    values["updated_at"] = timezone.now()

    try:
        updated = SupportSubmission.objects.filter(
            pk=submission.pk,
            status=SupportSubmission.Status.PENDING,
        ).update(**values)

    except DatabaseError:
        raise JiraSubmissionStateError(
            "Unable to update the support submission."
        ) from None

    if updated != 1:
        raise JiraSubmissionStateError("The support submission is no longer pending.")

    for key, value in values.items():
        setattr(submission, key, value)


def release_submission(submission):
    """Release a pending claim following a definite failure."""
    try:
        deleted, _ = SupportSubmission.objects.filter(
            pk=submission.pk,
            status=SupportSubmission.Status.PENDING,
        ).delete()

    except DatabaseError:
        raise JiraSubmissionStateError(
            "Unable to release the support submission."
        ) from None

    if deleted != 1:
        raise JiraSubmissionStateError("The support submission is no longer pending.")
