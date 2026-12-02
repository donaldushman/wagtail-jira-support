Context providers
=================

Context providers allow consuming applications to include
application-specific diagnostic information with support
requests.

The package does not need to understand the architecture,
data models, or external integrations of the consuming
application.

Instead, applications can supply relevant information
through a configurable Python callable.

Overview
--------

When an authorized user opens the support interface through
the Wagtail userbar, the package can collect:

* The originating page URL.
* Application-specific diagnostic information supplied
  by a context provider.

The diagnostic information is associated with the
authenticated user through a signed context token.

When the user submits a support request, the diagnostic
information is appended to the request description.

Context providers are optional. The package can operate
without any application-specific diagnostic information.

Configuring a context provider
------------------------------

Configure the dotted Python import path of a callable
using the ``CONTEXT_PROVIDER`` setting.

For example:

.. code-block:: python

   WAGTAIL_JIRA_SUPPORT = {
       # Existing configuration
       "CONTEXT_PROVIDER": (
           "example.support.get_support_context"
       ),
   }

In this example, the callable is defined in the consuming
application's ``example/support.py`` module.

No changes to the support package are required.

Callable interface
------------------

The context provider is called with two keyword arguments:

``request``
    The current Django HTTP request.

``page``
    The associated Wagtail page, when available.
    This value may be ``None``.

A context provider should use the following signature:

.. code-block:: python

   def get_support_context(request, page=None):
       return {}

The callable should return a dictionary containing named
sections of diagnostic information.

Each section contains a dictionary of descriptive labels
and their associated values.

For example:

.. code-block:: python

   {
       "Application details": {
           "Application version": "1.2.0",
           "Deployment region": "us-east-1",
       },
       "Record details": {
           "Record ID": "12345",
           "Record type": "Training event",
       },
   }

Returning an empty dictionary indicates that no additional
diagnostic information is available.

Supported values
----------------

Diagnostic field values may be:

* Strings.
* Integers.
* Floating-point numbers.
* Boolean values.

Values are normalized into text for display and inclusion
in the support request description.

Complex objects, nested field values, lists, and other
unsupported values are ignored.

Convert dates, model instances, and other application
objects into appropriate descriptive strings before
returning them.

For example:

.. code-block:: python

   {
       "Record details": {
           "Record ID": str(record.pk),
           "Record name": record.name,
           "Last modified": record.updated_at.isoformat(),
       },
   }

Context limits
--------------

To prevent excessive diagnostic information from being
included in support requests, the package applies limits
to provider output.

.. list-table::
   :header-rows: 1
   :widths: 65 35

   * - Constraint
     - Maximum
   * - Diagnostic sections
     - 5
   * - Fields per section
     - 10
   * - Section names and field labels
     - 100 characters
   * - Individual field values
     - 500 characters
   * - Total diagnostic text
     - 2,000 characters
   * - Signed context token
     - 4,096 characters

Invalid or excessive diagnostic information may be
truncated or omitted.

If the signed context token would exceed its maximum
length, additional diagnostic information may be omitted
to preserve the originating URL.

Context providers should return concise, relevant
information rather than complete application records.

Example: Application information
--------------------------------

A simple context provider can include application
information from Django settings.

.. code-block:: python

   from django.conf import settings


   def get_support_context(request, page=None):
       return {
           "Application details": {
               "Version": getattr(
                   settings,
                   "APPLICATION_VERSION",
                   "Unknown",
               ),
           },
       }

This information can help the support team determine
which application release was in use when a problem
was reported.

The package already includes the configured application
name, environment, and a server-generated submission
timestamp automatically. These values do not need to be
duplicated by the context provider.

The submission timestamp is recorded in UTC with
second-level precision to help support teams correlate
requests with application logs and other system events.

Example: Wagtail page information
-----------------------------------

When a Wagtail page is available, the context provider
can include its identifier and title.

.. code-block:: python

   def get_support_context(request, page=None):
       if page is None:
           return {}

       return {
           "Wagtail context": {
               "Page ID": page.pk,
               "Page title": page.title,
           },
       }

The page identifier can help administrators locate the
associated page in the Wagtail administration interface.

Always account for the possibility that ``page`` is
``None``.

Websites may render the Wagtail userbar on conventional
Django views that are not associated with a Wagtail
page instance.

Example: External application records
-------------------------------------

Applications that integrate with external systems often
maintain local representations of external records.

When a user reports a problem with one of these records,
it can be useful to include the external record identifier,
record name, and other relevant information.

Rather than requiring the context provider to retrieve
the record again, the consuming application's view can
attach diagnostic information to the current request.

For example:

.. code-block:: python

   from django.shortcuts import get_object_or_404, render

   from .models import Event


   def event_detail(request, pk):
       event = get_object_or_404(Event, pk=pk)

       if (
           request.user.is_authenticated
           and request.user.is_active
           and request.user.has_perm(
               "wagtailadmin.access_admin"
           )
       ):
           request.support_context = {
               "External system context": {
                   "Record ID": event.external_id,
                   "Record name": event.name,
                   "Record type": "Training event",
               },
           }

       return render(
           request,
           "events/event_detail.html",
           {"event": event},
       )

The context provider can then retrieve the diagnostic
information from the request:

.. code-block:: python

   def get_support_context(request, page=None):
       return getattr(request, "support_context", {})

This approach avoids unnecessary database queries or
external API requests when generating diagnostic
information.

The example assumes that the event detail template renders
the Wagtail userbar and that the view implements any
additional access controls required by the application.

The ``support_context`` request attribute is an application
convention used in this example. It is not a required
attribute provided by the package.

Combining context sources
-------------------------

A single context provider can combine information from
multiple sources.

For example:

.. code-block:: python

   def get_support_context(request, page=None):
       context = {}

       if page is not None:
           context["Wagtail context"] = {
               "Page ID": page.pk,
               "Page title": page.title,
           }

       context.update(
           getattr(request, "support_context", {})
       )

       return context

This allows the same context provider to support both
Wagtail-managed pages and application-specific Django
views.

Individual applications can attach their own diagnostic
information to the request without requiring changes to
the context provider or support package.

Including external record URLs
------------------------------

When appropriate, a context provider can include a direct
link to an external application record.

For example:

.. code-block:: python

   {
       "External system context": {
           "Record ID": "EVENT-123",
           "Record name": "Example training event",
           "Record URL": (
               "https://records.example.com/events/EVENT-123/"
           ),
       },
   }

This can help authorized support personnel locate the
associated record without manually searching for it.

The consuming application is responsible for constructing
and validating external record URLs.

Including a URL in a support request does not grant
the recipient permission to access the associated record.

Do not include URLs containing authentication credentials,
access tokens, or other sensitive query parameters.

Diagnostic information in Jira
------------------------------

Diagnostic sections are appended to the submitted
request description.

For example:

.. code-block:: text

   The registration link is not working for this event.

   Application context
   Application: Example Website
   Environment: Production
   Submitted at: 2026-12-02 11:30:45 UTC
   Source URL: https://example.com/events/123/

   External system context
   Record ID: EVENT-123
   Record name: Example training event
   Record type: Training event
   Record URL: https://records.example.com/events/EVENT-123/

This information becomes part of the Jira support request
and is available to users who have permission to view
the request.

Context lifecycle
-----------------

Diagnostic information is collected when the contextual
userbar action is generated.

The information represents a snapshot of the originating
request rather than a live connection to the associated
application record.

The submission timestamp is generated separately when the
application prepares the Jira request, rather than when
the diagnostic information is initially collected or the
support form is opened.

The package uses a signed context token to preserve this
information as the user navigates between the support
landing page and request form.

Context tokens are:

* Associated with the authenticated user.
* Protected against unauthorized modification.
* Subject to a configurable expiration period.
* Independent of other contextual support requests.

The default context token lifetime is one hour.

If the token expires or becomes invalid, the original
diagnostic information is no longer available for
submission.

Users can return to the originating page and reopen
the support interface to collect fresh context.

Error handling
--------------

Context providers should be designed as optional
diagnostic enhancements.

If a configured provider cannot be imported or raises
an exception, the package logs the failure and continues
without the additional diagnostic information.

A provider failure should not prevent an otherwise valid
support request from being submitted.

Provider implementations should nevertheless handle
expected application-specific errors gracefully.

Performance considerations
--------------------------

Context providers are invoked when generating contextual
support actions, not only when a user submits a support
request.

Avoid expensive operations such as:

* External API requests.
* Unnecessary database queries.
* Large record serialization operations.
* Complex diagnostic calculations.

Prefer information already available in the current
request or associated Wagtail page.

The context provider should return quickly and should
not noticeably affect normal website performance.

Security and privacy
--------------------

Context providers must return only information appropriate
for inclusion in a Jira support request.

Do not include:

* Passwords or API credentials.
* Authentication or session tokens.
* Sensitive personal information.
* Complete database records.
* Confidential application data.
* Unfiltered request headers.
* Unfiltered request bodies.
* URLs containing sensitive parameters.

.. warning::

   Context tokens are signed, not encrypted.

   Diagnostic information contained in a context token
   may be visible to someone who obtains the token.

   Signed tokens may also appear in browser history,
   application logs, or monitoring systems.

The package sanitizes the originating page URL by removing
query strings and fragments.

This sanitization does not automatically apply to arbitrary
URLs or diagnostic values returned by context providers.

The consuming application is responsible for ensuring
that all supplied diagnostic information is appropriate
for the intended Jira audience.

See :doc:`security` for additional information.

Testing context providers
-------------------------

Context providers can be tested independently of the
support package.

For example:

.. code-block:: python

   from django.test import RequestFactory, SimpleTestCase

   from example.support import get_support_context


   class SupportContextTests(SimpleTestCase):
       def test_external_record_context(self):
           request = RequestFactory().get("/events/123/")

           request.support_context = {
               "External system context": {
                   "Record ID": "EVENT-123",
               },
           }

           context = get_support_context(request)

           self.assertEqual(
               context["External system context"]["Record ID"],
               "EVENT-123",
           )

Tests should verify that the provider:

* Returns the expected diagnostic information.
* Handles missing application context.
* Handles requests without an associated Wagtail page.
* Does not expose sensitive information.
* Avoids unnecessary external dependencies.

The complete integration should also be tested by opening
the support interface through the Wagtail userbar and
verifying the resulting diagnostic information.

Related documentation
---------------------

* :doc:`configuration`
* :doc:`usage`
* :doc:`security`
* :doc:`troubleshooting`
