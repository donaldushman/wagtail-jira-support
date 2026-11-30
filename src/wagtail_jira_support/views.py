import logging
from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_http_methods

from .conf import get_settings
from .context import resolve_support_context, validate_portal_url
from .exceptions import (
    JiraAPIError,
    JiraConfigurationError,
    JiraConnectionError,
    JiraPermissionError,
    JiraRequestTypeNotFoundError,
    JiraRequestValidationError,
    JiraServiceDeskNotFoundError,
    JiraSubmissionStateError,
    JiraSubmissionTokenError,
    JiraSubmissionUncertainError,
    JiraSupportError,
    JiraUserAmbiguousError,
    JiraUserNotFoundError,
)
from .forms import SupportRequestForm
from .models import SupportSubmission
from .services import JiraSupportService
from .submissions import (
    claim_submission,
    complete_submission,
    create_submission_token,
    get_submission,
    mark_submission_uncertain,
    release_submission,
    resolve_submission_token,
)

logger = logging.getLogger(__name__)


def check_support_access(request):
    """Verify that the current user can access support features."""
    config = get_settings()

    if not config["ENABLED"]:
        raise Http404

    if not (
        request.user.is_authenticated
        and request.user.is_active
        and request.user.has_perm("wagtailadmin.access_admin")
    ):
        raise PermissionDenied

    return config


def build_request_url(
    service_desk_id,
    request_type_id,
    context_token="",
):
    """Build a support request URL with optional source context."""
    url = reverse(
        "wagtail_jira_support:request",
        args=[service_desk_id, request_type_id],
    )

    if context_token:
        query = urlencode({"context": context_token})
        url = f"{url}?{query}"

    return url


def redirect_to_confirmation(token):
    """Redirect to an individual submission confirmation."""
    url = reverse("wagtail_jira_support:confirmation")
    query = urlencode({"submission": token})

    return redirect(f"{url}?{query}")


def set_submission_uncertain(context, form):
    """Prevent further submission attempts after an uncertain outcome."""
    context["submission_uncertain"] = True

    form.add_error(
        None,
        "Your request may have been created, but we "
        "could not confirm the result. Please check "
        "the Jira Service Desk before submitting "
        "another request.",
    )


def record_uncertain_submission(submission):
    """Attempt to record an uncertain submission outcome."""
    try:
        mark_submission_uncertain(submission)
    except JiraSubmissionStateError:
        logger.warning("Unable to record uncertain support submission.")


def handle_existing_submission(
    submission,
    token,
    context,
    form,
):
    """Handle a submission that has already been claimed."""
    if submission.status == SupportSubmission.Status.COMPLETED:
        return redirect_to_confirmation(token)

    if submission.status == SupportSubmission.Status.PENDING:
        context["submission_uncertain"] = True

        form.add_error(
            None,
            "This request is already being processed or its "
            "outcome could not be confirmed. Please check "
            "the Jira Service Desk before submitting "
            "another request.",
        )
    else:
        set_submission_uncertain(context, form)

    return None


def submit_support_request(
    request,
    service,
    request_data,
    context,
    form,
):
    """Claim and submit an individual support request."""
    token = context["submission_token"]

    try:
        submission, created = claim_submission(
            user=request.user,
            token=token,
            service_desk_id=request_data["service_desk_id"],
            request_type_id=request_data["request_type_id"],
        )

    except JiraSubmissionTokenError:
        context["submission_uncertain"] = True

        form.add_error(
            None,
            "The submission token has expired or is invalid. "
            "Please check the Jira Service Desk before "
            "starting another request.",
        )

        return None

    except JiraSubmissionStateError:
        logger.warning("Unable to claim support submission.")

        set_submission_uncertain(context, form)

        return None

    if not created:
        return handle_existing_submission(
            submission,
            token,
            context,
            form,
        )

    try:
        result = service.submit_request(
            requester_email=request.user.email,
            **request_data,
        )

    except JiraSubmissionUncertainError:
        logger.warning("Unable to confirm Jira support request submission.")

        record_uncertain_submission(submission)
        set_submission_uncertain(context, form)

        return None

    except (
        JiraAPIError,
        JiraConfigurationError,
        JiraConnectionError,
        JiraPermissionError,
        JiraRequestTypeNotFoundError,
        JiraRequestValidationError,
        JiraServiceDeskNotFoundError,
        JiraUserAmbiguousError,
        JiraUserNotFoundError,
    ):
        # Release the claim only after a known submission failure.
        try:
            release_submission(submission)

        except JiraSubmissionStateError:
            logger.warning("Unable to release failed support submission.")

            set_submission_uncertain(context, form)

            return None

        # Preserve the existing view-level error handling.
        raise

    except Exception as exc:  # noqa: BLE001
        # Unexpected failures must never release the claim.
        logger.error(
            "Unexpected support submission failure: %s",
            type(exc).__name__,
        )

        record_uncertain_submission(submission)
        set_submission_uncertain(context, form)

        return None

    try:
        complete_submission(
            submission,
            issue_key=result["issue_key"],
            portal_url=result["portal_url"],
            service_desk_name=context["service_desk"]["projectName"],
            request_type_name=context["request_type"]["name"],
            application_name=context["application_name"],
        )

    except Exception as exc:  # noqa: BLE001
        # Jira may have created the ticket successfully.
        # Never release the claim after reaching this point.
        logger.error(
            "Unable to record completed support submission: %s",
            type(exc).__name__,
        )

        record_uncertain_submission(submission)
        set_submission_uncertain(context, form)

        return None

    return redirect_to_confirmation(token)


@never_cache
@require_GET
def index(request):
    """Display available service desks and support request types."""
    config = check_support_access(request)

    context_token = request.GET.get("context", "")

    support_context = resolve_support_context(
        request,
        context_token,
    )

    source_url = support_context.get("source_url", "")

    additional_context = support_context.get(
        "additional_context",
        {},
    )

    if not source_url:
        context_token = ""

    service_desks = []
    error = None

    try:
        service = JiraSupportService()

        for desk in service.get_service_desks():
            request_types = []

            desk_config = service.get_service_desk_config(desk["id"])
            request_type_icons = desk_config.get("request_type_icons", {})

            for request_type in service.get_request_types(desk["id"]):
                request_types.append(
                    {
                        **request_type,
                        "icon": request_type_icons.get(request_type["id"], ""),
                        "support_url": build_request_url(
                            service_desk_id=desk["id"],
                            request_type_id=request_type["id"],
                            context_token=context_token,
                        ),
                    }
                )

            service_desks.append(
                {
                    "id": desk["id"],
                    "name": desk["projectName"],
                    "request_types": request_types,
                }
            )

    except JiraSupportError as exc:
        logger.warning(
            "Unable to retrieve Jira support metadata: %s",
            type(exc).__name__,
        )

        service_desks = []

        error = "Support options are temporarily unavailable. Please try again later."

    return render(
        request,
        "wagtail_jira_support/index.html",
        {
            "page_title": config["MENU_LABEL"],
            "application_name": config["APPLICATION_NAME"],
            "support_organization": config["SUPPORT_ORGANIZATION"].strip(),
            "intro_text": config["INTRO_TEXT"].strip(),
            "environment": config["ENVIRONMENT"],
            "service_desks": service_desks,
            "source_url": source_url,
            "context_token": context_token,
            "error": error,
            "additional_context": additional_context,
        },
    )


@transaction.non_atomic_requests
@never_cache
@require_http_methods(["GET", "POST"])
def support_request(request, service_desk_id, request_type_id):
    """Display, validate, and submit a support request."""
    config = check_support_access(request)

    service_desk_id = str(service_desk_id)
    request_type_id = str(request_type_id)

    if request.method == "POST":
        context_token = request.POST.get("context", "")
    else:
        context_token = request.GET.get("context", "")

    support_context = resolve_support_context(
        request,
        context_token,
    )

    source_url = support_context.get("source_url", "")

    additional_context = support_context.get(
        "additional_context",
        {},
    )

    context_invalid = bool(context_token and not source_url)

    if context_invalid:
        context_token = ""

    context = {
        "page_title": config["MENU_LABEL"],
        "application_name": config["APPLICATION_NAME"],
        "environment": config["ENVIRONMENT"],
        "submission_enabled": config["SUBMISSION_ENABLED"],
        "requester_name": request.user.get_full_name(),
        "requester_email": request.user.email,
        "source_url": source_url,
        "context_token": context_token,
        "context_invalid": context_invalid,
        "form": None,
        "error": None,
        "prepared": False,
        "submission_uncertain": False,
        "submission_token": "",
        "additional_context": additional_context,
    }

    # Check previously submitted requests before retrieving Jira metadata.
    if config["SUBMISSION_ENABLED"] and request.method == "POST":
        context["submission_token"] = request.POST.get(
            "submission_token",
            "",
        )

        try:
            resolve_submission_token(
                user=request.user,
                token=context["submission_token"],
                service_desk_id=service_desk_id,
                request_type_id=request_type_id,
            )

            existing = get_submission(
                request.user,
                context["submission_token"],
            )

        except JiraSubmissionTokenError:
            context["error"] = (
                "The submission token has expired or is invalid. "
                "Please check the Jira Service Desk before "
                "starting another request."
            )

        except JiraSubmissionStateError:
            logger.warning("Unable to retrieve support submission.")

            context["error"] = (
                "Unable to determine the status of your support "
                "request. Please check the Jira Service Desk "
                "before submitting another request."
            )

        else:
            if existing is not None:
                if existing.status == SupportSubmission.Status.COMPLETED:
                    return redirect_to_confirmation(context["submission_token"])

                context["error"] = (
                    "This request is already being processed or "
                    "may have been created. Please check the "
                    "Jira Service Desk before submitting "
                    "another request."
                )

        if context["error"]:
            return render(
                request,
                "wagtail_jira_support/request.html",
                context,
            )

    try:
        service = JiraSupportService()

        desk_config = service.get_service_desk_config(service_desk_id)

        request_type = service.get_request_type(
            service_desk_id,
            request_type_id,
        )

        service_desk = next(
            (
                desk
                for desk in service.get_service_desks()
                if str(desk["id"]) == service_desk_id
            ),
            None,
        )

        if service_desk is None:
            raise JiraServiceDeskNotFoundError(
                "The requested service desk is unavailable."
            )

        metadata = service.get_request_type_fields(
            service_desk_id,
            request_type_id,
        )

        available_fields = {field["fieldId"] for field in metadata["requestTypeFields"]}

        show_billing_code = desk_config.get("billing_code_field") in available_fields

        form = SupportRequestForm(
            request.POST if request.method == "POST" else None,
            show_billing_code=show_billing_code,
        )

        context.update(
            {
                "service_desk": service_desk,
                "request_type": request_type,
                "form": form,
            }
        )

        # Generate a new token only after validating the request type.
        if config["SUBMISSION_ENABLED"] and request.method == "GET":
            context["submission_token"] = create_submission_token(
                request.user,
                service_desk_id,
                request_type_id,
            )

        if request.method == "POST" and context_invalid:
            form.add_error(
                None,
                "The original page context has expired or is "
                "invalid. Please review your request and submit "
                "it again without the original page URL.",
            )

        if request.method == "POST" and form.is_valid():
            request_data = {
                "service_desk_id": service_desk_id,
                "request_type_id": request_type_id,
                "summary": form.cleaned_data["summary"],
                "description": form.cleaned_data["description"],
                "billing_code": form.cleaned_data.get(
                    "billing_code",
                    "",
                ),
                "source_url": source_url,
                "additional_context": additional_context,
            }

            try:
                if config["SUBMISSION_ENABLED"]:
                    response = submit_support_request(
                        request=request,
                        service=service,
                        request_data=request_data,
                        context=context,
                        form=form,
                    )

                    if response is not None:
                        return response

                else:
                    service.prepare_request(**request_data)
                    context["prepared"] = True

            except JiraRequestValidationError as exc:
                form.add_error(None, str(exc))

            except JiraUserAmbiguousError:
                form.add_error(
                    None,
                    "We could not uniquely identify your Jira "
                    "account. Please contact support for assistance.",
                )

            except JiraUserNotFoundError:
                form.add_error(
                    None,
                    "We could not identify your Jira account. "
                    "Please contact support for assistance.",
                )

            except JiraSupportError as exc:
                logger.warning(
                    "Unable to submit Jira support request: %s",
                    type(exc).__name__,
                )

                form.add_error(
                    None,
                    "Unable to submit your support request. "
                    "Please try again later or contact support.",
                )

    except (
        JiraServiceDeskNotFoundError,
        JiraRequestTypeNotFoundError,
    ):
        raise Http404 from None

    except JiraSupportError as exc:
        logger.warning(
            "Unable to retrieve Jira support metadata: %s",
            type(exc).__name__,
        )

        context["error"] = (
            "Support options are temporarily unavailable. Please try again later."
        )

    return render(
        request,
        "wagtail_jira_support/request.html",
        context,
    )


@never_cache
@require_GET
def confirmation(request):
    """Display an individual completed support submission."""
    config = check_support_access(request)

    token = request.GET.get("submission", "")

    try:
        submission = get_submission(
            request.user,
            token,
        )

    except JiraSubmissionTokenError:
        return redirect("wagtail_jira_support:index")

    except JiraSubmissionStateError:
        logger.warning("Unable to retrieve support submission confirmation.")

        return render(
            request,
            "wagtail_jira_support/confirmation.html",
            {
                "page_title": config["MENU_LABEL"],
                "error": (
                    "Your support request confirmation is temporarily "
                    "unavailable. Please try again later."
                ),
            },
            status=503,
        )

    if submission is None or submission.status != SupportSubmission.Status.COMPLETED:
        return redirect("wagtail_jira_support:index")

    return render(
        request,
        "wagtail_jira_support/confirmation.html",
        {
            "page_title": config["MENU_LABEL"],
            "support_organization": config["SUPPORT_ORGANIZATION"].strip(),
            "result": {
                "issue_key": submission.issue_key,
                "portal_url": validate_portal_url(
                    submission.portal_url,
                    config["BASE_URL"],
                ),
                "service_desk": submission.service_desk_name,
                "request_type": submission.request_type_name,
                "application_name": submission.application_name,
            },
        },
    )
