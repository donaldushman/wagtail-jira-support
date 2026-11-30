Troubleshooting
===============

This guide describes common configuration, connectivity,
and submission problems.

When investigating a problem, review the consuming
application's logs and verify the relevant Jira
configuration.

Support menu item is missing
-----------------------------

Possible causes:

* The integration is disabled.
* The package is not included in ``INSTALLED_APPS``.
* The user is not authenticated.
* The user account is inactive.
* The user lacks Wagtail administration access.

Verify that the integration is enabled:

.. code-block:: python

   "ENABLED": True,

Verify that the authenticated user has the
``wagtailadmin.access_admin`` permission.

The support menu item is located in the Wagtail Help
menu rather than the main application navigation.

Its label may differ depending on the configured
``MENU_LABEL`` value.

Userbar action is missing
--------------------------

Verify that both the integration and userbar action
are enabled:

.. code-block:: python

   "ENABLED": True,
   "USERBAR_ENABLED": True,

The website must render the Wagtail userbar on the
originating page.

For example, a Django template may include:

.. code-block:: django

   {% load wagtailuserbar %}

   {% wagtailuserbar %}

The authenticated user must also satisfy the package's
access requirements.

The package does not independently insert the Wagtail
userbar into website templates.

Configuration errors
---------------------

Verify the required settings:

* ``BASE_URL``
* ``EMAIL``
* ``API_TOKEN``
* ``APPLICATION_NAME``
* ``SERVICE_DESKS``

Check that:

* The Jira base URL uses HTTPS.
* Service desk and request type IDs are strings.
* Service desk IDs are unique.
* Request type IDs are unique within each service desk.
* Required settings have non-empty values.
* Integer settings use valid integer values.
* Custom field mappings do not conflict.
* Submission retention exceeds the token lifetime.

See :doc:`configuration` for the complete settings
reference.

Authentication failures
-----------------------

An HTTP 401 response from Jira generally indicates an
authentication problem.

Possible causes include:

* Incorrect integration account email address.
* Incorrect API token.
* Expired or revoked API token.
* Incorrect Jira site URL.
* An incompatible API authentication method.

Verify the credentials using the Jira ``myself`` API
endpoint described in :doc:`jira_setup`.

If credentials are supplied through environment variables,
verify that they are available to the running application
process.

Do not print API tokens when inspecting configuration
or reporting errors.

Permission failures
--------------------

An HTTP 403 response generally indicates that the
integration account lacks permission to perform the
requested operation.

Verify that the integration account can:

* Access the configured service desks.
* Retrieve request type metadata.
* Search for Jira users.
* Create requests on behalf of other users.

Successful authentication does not guarantee that the
account has all required permissions.

Consult your Jira administrator if permissions need
to be adjusted.

Service desk is missing
------------------------

Verify that the service desk ID is included in
``SERVICE_DESKS``.

The package uses the Jira Service Management service
desk ID, not the Jira project key or project ID.

Verify that the integration account can retrieve
the service desk through the Jira REST API.

See :doc:`jira_setup` for service desk discovery
instructions.

Request type is missing
------------------------

Verify that the request type ID is explicitly included
in the appropriate service desk configuration.

The package does not automatically expose every
request type available in Jira.

Also verify that:

* The request type belongs to the configured service desk.
* The integration account can access the request type.
* The request type has not been removed from Jira.
* Cached metadata is not out of date.

Request type icon is missing
-----------------------------

Verify that the request type has an entry in the
``request_type_icons`` mapping.

For example:

.. code-block:: python

   "request_type_icons": {
       "100": "warning",
   },

The request type ID must appear in the configured
request type list.

The icon name must identify an icon registered with
Wagtail.

The package does not independently validate the
existence of registered icons.

Required field errors
----------------------

Some Jira request types require additional fields
beyond the summary and description.

Retrieve the request type field definitions using
the Jira REST API.

Configure appropriate default values for required
fields that are not supplied by the support form.

For example:

.. code-block:: python

   "default_fields": {
       "customfield_10000": {
           "id": "20000",
       },
   },

Verify that the configured field and option IDs
are correct.

The required value structure depends on the Jira
field type.

The package does not dynamically generate input
controls for arbitrary Jira custom fields.

Billing code field is missing
------------------------------

The billing code field is displayed only when:

* A ``billing_code_field`` mapping is configured.
* The mapped field is available for the selected
  request type.

Verify the configured field ID against the request
type field definitions returned by Jira.

A billing code field may be available for some request
types but not others within the same service desk.

Requester cannot be identified
-------------------------------

The package identifies the Jira requester using the
email address associated with the authenticated
Django user.

Verify that:

* The Django user has an email address.
* A corresponding Jira account exists.
* The Jira account is active.
* The email addresses match.
* The integration account can retrieve the Jira user's
  email address and account ID.

Email address matching is case-insensitive.

Jira privacy settings may prevent email addresses
from appearing in user search responses.

The package does not automatically create Jira
accounts or fall back to the integration account
when a requester cannot be identified.

See :doc:`jira_setup` for user search examples.

Cannot raise requests on behalf of users
----------------------------------------

The package requires the integration account to have
raise-on-behalf-of permissions for live submissions.

Retrieve the request type field metadata and inspect
the ``canRaiseOnBehalfOf`` property.

The expected value is ``true``.

If the property is false or unavailable, verify
the integration account's Jira permissions.

Validation-only mode does not verify the complete
raise-on-behalf-of submission workflow.

Request is prepared but not submitted
--------------------------------------

Verify that live submissions are enabled:

.. code-block:: python

   "SUBMISSION_ENABLED": True,

When this setting is false, the package operates
in validation-only mode.

Requests are prepared without creating Jira tickets.

No local submission claim is created for a
validation-only request.

Originating URL is missing
---------------------------

The originating URL is collected when the support
interface is opened through the Wagtail userbar.

Opening the support interface directly from the
Wagtail Help menu does not automatically associate
it with a website page.

Other possible causes include:

* An expired context token.
* An invalid or modified context token.
* A context token associated with a different user.
* A source URL that fails validation.
* A context token that exceeds its permitted length.

Return to the originating website page and reopen
the support interface through the userbar.

Additional diagnostic information is missing
--------------------------------------------

Verify that ``CONTEXT_PROVIDER`` is configured with
the correct dotted Python import path.

Verify that the callable:

* Can be imported successfully.
* Accepts the ``request`` and ``page`` keyword arguments.
* Returns a dictionary of named diagnostic sections.
* Returns supported diagnostic field values.
* Handles a missing Wagtail page.
* Does not raise an exception.

Check the application logs for context provider failures.

The package may omit invalid or excessive diagnostic
information.

See :doc:`context_providers` for supported values,
limits, and implementation examples.

Context has expired
--------------------

Context tokens expire after the configured
``CONTEXT_MAX_AGE`` period.

The default lifetime is one hour.

If the original diagnostic information is required,
return to the originating page and reopen the
support interface.

The package does not submit expired diagnostic
information.

Submission token is invalid or expired
---------------------------------------

Submission tokens have a configurable lifetime.

The default lifetime is 24 hours.

Tokens may also become invalid when:

* The authenticated user changes.
* The selected service desk or request type changes.
* The token is modified.
* The application's signing configuration changes.

Open a fresh support request form if the previous
token has expired or is no longer valid.

If the previous request may already have been
submitted, verify its status in Jira before creating
another request.

Submission is already being processed
--------------------------------------

The package prevents simultaneous processing of
the same submission token.

A pending submission may indicate that:

* Another request is currently processing the token.
* An application process was interrupted.
* Jira may have created the request, but the result
  was not recorded locally.

Wait for any active submission to complete.

If the message persists, check Jira to determine
whether the support request was created.

Do not assume that an older pending submission
is safe to retry.

Submission outcome is uncertain
--------------------------------

An uncertain submission outcome indicates that the
package cannot reliably determine whether Jira
created the request.

This may occur following:

* A timeout during request creation.
* A network interruption.
* An unexpected Jira response.
* A failure to save the Jira confirmation locally.

The package deliberately avoids automatically
retrying these requests.

Recommended actions:

#. Check the Jira customer portal or service desk.
#. Search for the request using its summary, requester,
   and approximate submission time.
#. Contact the support team if the outcome cannot
   be determined.
#. Create a new request only after establishing that
   the original request was not created.

Do not manually remove the local submission record
to bypass duplicate submission protection.

See :doc:`security` for additional information.

Database submission errors
---------------------------

Verify that all package migrations have been applied:

.. code-block:: bash

   python manage.py showmigrations wagtail_jira_support

Apply missing migrations:

.. code-block:: bash

   python manage.py migrate

Verify that the application's database is available
and that database autocommit is enabled.

The package must be able to commit its submission
claim before communicating with Jira.

Custom transaction wrappers or unsupported database
routing arrangements may interfere with this mechanism.

Review the application logs for database errors.

Confirmation page is unavailable
---------------------------------

Confirmation pages are associated with signed
submission tokens and completed local submission records.

A confirmation page may become unavailable when:

* Its submission token expires.
* The token is invalid or belongs to another user.
* The associated local record no longer exists.
* The database is temporarily unavailable.

An unavailable confirmation page does not indicate
that the corresponding Jira request was deleted.

Use the Jira customer portal to locate the request.

Customer portal link is missing
--------------------------------

The package displays a customer portal link when
Jira provides a URL that passes validation.

The URL must use HTTPS, belong to the configured
Jira site, and identify a Jira customer portal path.

A request may be successfully created even when
a usable customer portal URL is unavailable.

Use the displayed Jira issue key to locate the
request directly in Jira.

Jira notifications are not received
-----------------------------------

The package does not independently send email
notifications.

Verify the Jira configuration for:

* Customer notifications.
* Agent notifications.
* Request-created events.
* Automation rules.
* Requester notification preferences.
* Request routing and assignment.

Test with a requester account other than the
integration account.

Jira may handle notifications differently depending
on the requester, API actor, and notification settings.

A successfully created Jira request does not guarantee
that a notification email has been sent.

Jira configuration changes are not visible
------------------------------------------

The package caches Jira metadata.

The default cache lifetime is one hour.

Allow the cache to expire or use an appropriate
cache invalidation mechanism for your deployment.

For development purposes, a shorter cache lifetime
can be configured:

.. code-block:: python

   "CACHE_TIMEOUT": 60,

See :doc:`maintenance` for additional caching guidance.

Connection failures and timeouts
---------------------------------

Verify:

* The configured Jira base URL.
* DNS resolution.
* Outbound HTTPS connectivity.
* Firewall and proxy configuration.
* Jira service availability.

Atlassian service status is available at:

https://status.atlassian.com/

The default HTTP request timeout is ten seconds.

It can be adjusted when necessary:

.. code-block:: python

   "TIMEOUT": 20,

Increasing the timeout may help with slow responses
but will not resolve authentication or configuration
problems.

The timeout applies to individual HTTP requests,
not the entire submission workflow.

Do not automatically retry request creation when
the previous submission outcome is uncertain.

Reporting a package issue
--------------------------

If a problem appears to originate from the package,
report it through the GitHub issue tracker:

https://github.com/donaldushman/wagtail-jira-support/issues

When reporting an issue, include relevant information
such as:

* Package version.
* Python version.
* Django version.
* Wagtail version.
* Database backend.
* A description of the problem.
* Steps to reproduce the problem.
* Relevant sanitized error messages.
* Relevant sanitized configuration.

Do not include API tokens, authentication credentials,
personal information, signed context tokens, or
confidential Jira request content.

Related documentation
----------------------

* :doc:`installation`
* :doc:`quickstart`
* :doc:`jira_setup`
* :doc:`configuration`
* :doc:`security`
* :doc:`maintenance`
