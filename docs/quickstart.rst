Quick start
===========

This guide demonstrates how to configure
``wagtail-jira-support`` for a single Jira service desk
and submit a support request from the Wagtail administration
interface.

For a complete list of available settings, see
:doc:`configuration`.

Prerequisites
-------------

Before starting, ensure that:

* The package is installed and its migrations have been applied.
* You have access to a Jira Cloud Service Management site.
* You have a Jira account and API token with appropriate
  permissions.
* You know the ID of the service desk you want to use.
* You know the IDs of the request types you want to expose.

See :doc:`jira_setup` for assistance obtaining this information.

Configure credentials
---------------------

Jira credentials should be stored outside of your project's
source code.

For example, configure the following environment variables:

.. code-block:: bash

   export JIRA_BASE_URL="https://example.atlassian.net"
   export JIRA_EMAIL="integration@example.com"

Enter the API token without displaying it in the terminal:

.. code-block:: bash

   read -rsp "Jira API token: " JIRA_API_TOKEN
   export JIRA_API_TOKEN

Use your deployment platform's environment variable or
secret management functionality in production.

.. warning::

   Never commit Jira API tokens to source control.

Minimal configuration
---------------------

Add the following configuration to your Django settings file:

.. code-block:: python

   import os

   WAGTAIL_JIRA_SUPPORT = {
       "ENABLED": True,
       "BASE_URL": os.environ["JIRA_BASE_URL"],
       "EMAIL": os.environ["JIRA_EMAIL"],
       "API_TOKEN": os.environ["JIRA_API_TOKEN"],
       "APPLICATION_NAME": "Example Website",
       "ENVIRONMENT": "development",
       "SUBMISSION_ENABLED": False,
       "SERVICE_DESKS": [
           {
               "id": "12",
               "request_types": ["100", "101"],
           },
       ],
   }

Replace the example service desk and request type IDs with
the corresponding IDs from your Jira site.

Service desk and request type IDs must be provided as
numeric strings.

The order of the configured service desks and request types
determines their display order in the support interface.

Only explicitly configured request types are exposed to
Wagtail users.

Validation-only mode
--------------------

The example configuration intentionally sets
``SUBMISSION_ENABLED`` to ``False``.

This allows you to verify the integration and request
configuration without creating actual Jira tickets.

Start your Django development server:

.. code-block:: bash

   python manage.py runserver

Log into the Wagtail administration interface using an
authorized user account.

Open the Help menu and select **Request support**.

The support page should display the configured service desk
and its available request types.

Select a request type and complete the support request form.

In validation-only mode, the package prepares and validates
the request against the configured Jira request type without
submitting it to Jira.

.. note::

   Validation-only mode does not verify every requirement
   for live submission. In particular, successful requester
   identification and permission to submit on behalf of
   another user must be verified separately.

Enable live submissions
-----------------------

Once the initial configuration has been verified, enable
live submissions:

.. code-block:: python

   WAGTAIL_JIRA_SUPPORT = {
       # Existing configuration
       "SUBMISSION_ENABLED": True,
   }

Restart the application if necessary.

Submit a test support request from the Wagtail administration
interface.

The package identifies the authenticated user using their
email address and attempts to locate a matching active Jira
account.

The integration account authenticates the API request, but
the support request is created on behalf of the authenticated
Wagtail user.

A successful submission displays a confirmation page
containing the Jira issue key and, when available, a link
to the request in the Jira customer portal.

Verify the request in Jira
--------------------------

Open the resulting support request in Jira Service Management
and verify that:

* The request appears in the correct service desk.
* The correct request type was selected.
* The summary and description match the submitted values.
* The reporter is the authenticated Wagtail user.
* The application name and environment appear in the
  request description.

If your Jira request type requires additional fields, you
may need to configure default field values before a request
can be submitted successfully.

See :doc:`configuration` for examples of custom field mappings.

Contextual support requests
---------------------------

The package also integrates with the Wagtail userbar.

When the userbar is rendered on a website page for an
authorized Wagtail user, a **Report a problem** action
is available.

Selecting this action opens the support interface with
context identifying the page from which the request
originated.

The source URL is sanitized to remove query strings and
fragments before being included in the support request.

Applications can provide additional diagnostic information
through a configurable context provider.

See :doc:`context_providers` for more information.

Customize the support interface
-------------------------------

The support interface can be customized to identify the
organization responsible for handling support requests.

For example:

.. code-block:: python

   WAGTAIL_JIRA_SUPPORT = {
       # Existing configuration
       "SUPPORT_ORGANIZATION": "Example Organization",
       "MENU_LABEL": "Request Example Organization support",
       "INTRO_TEXT": (
           "Submit a support request for Example Website "
           "through our Jira Service Desk."
       ),
   }

Request type icons can also be configured independently
for each service desk:

.. code-block:: python

   "SERVICE_DESKS": [
       {
           "id": "12",
           "request_types": ["100", "101"],
           "request_type_icons": {
               "100": "warning",
               "101": "edit",
           },
       },
   ],

These settings are optional. The package provides a
generic support interface when they are omitted.

Before deploying to production
------------------------------

Before enabling live submissions in production:

* Use a dedicated integration account where possible.
* Verify that the integration account has appropriate
  Jira permissions.
* Confirm that authenticated user email addresses are
  trustworthy.
* Review the diagnostic information included in requests.
* Test submissions using more than one Wagtail user account.
* Verify Jira notifications and request routing.
* Schedule periodic cleanup of expired submission records.

See :doc:`security` and :doc:`maintenance` for additional
production deployment considerations.

Next steps
----------

* :doc:`jira_setup` -- Configure Jira accounts and permissions.
* :doc:`configuration` -- Explore all available settings.
* :doc:`usage` -- Learn how users interact with the integration.
* :doc:`context_providers` -- Include application-specific
  diagnostic information.
