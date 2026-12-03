Configuration
=============

All package configuration is provided through the
``WAGTAIL_JIRA_SUPPORT`` setting in your Django settings file.

The package is disabled by default. Optional settings use
their documented default values when omitted.

Configuration example
---------------------

The following example demonstrates a configuration containing
multiple service desks, custom field mappings, interface
customization, and application-specific diagnostic context.

.. code-block:: python

   import os

   WAGTAIL_JIRA_SUPPORT = {
       "ENABLED": True,
       "SUBMISSION_ENABLED": True,

       # Jira connection
       "BASE_URL": os.environ["JIRA_BASE_URL"],
       "EMAIL": os.environ["JIRA_EMAIL"],
       "API_TOKEN": os.environ["JIRA_API_TOKEN"],
       "TIMEOUT": 10,
       "CACHE_TIMEOUT": 3600,

       # Application identification
       "APPLICATION_NAME": "Example Website",
       "ENVIRONMENT": "production",

       # Interface customization
       "SUPPORT_ORGANIZATION": "Example Organization",
       "MENU_LABEL": "Request support",
       "MENU_ORDER": 10000,
       "INTRO_TEXT": (
           "Submit a support request through our "
           "Jira Service Desk."
       ),

       # Contextual support
       "USERBAR_ENABLED": True,
       "USERBAR_LABEL": "Request support",
       "CONTEXT_MAX_AGE": 3600,
       "CONTEXT_PROVIDER": (
           "example.support.get_support_context"
       ),

       # Submission protection
       "SUBMISSION_TOKEN_MAX_AGE": 86400,
       "SUBMISSION_RETENTION_DAYS": 7,

       # Service desks
       "SERVICE_DESKS": [
           {
               "id": "12",
               "request_types": ["100", "101"],
               "request_type_icons": {
                   "100": "warning",
                   "101": "edit",
               },
               "default_fields": {
                   "customfield_10000": {
                       "id": "20000",
                   },
               },
               "url_field": "customfield_10001",
               "billing_code_field": "customfield_10002",
           },
           {
               "id": "52",
               "request_types": ["200", "201"],
               "request_type_icons": {
                   "200": "warning",
                   "201": "user",
               },
               "default_fields": {
                   "customfield_10003": {
                       "id": "20001",
                   },
               },
           },
       ],
   }

The service desk, request type, custom field, and option
IDs in this example are illustrative.

Replace them with values appropriate for your Jira site.

See :doc:`jira_setup` for instructions on discovering
these identifiers.

Settings reference
------------------

Activation
~~~~~~~~~~

.. confval:: ENABLED

   :Type: Boolean
   :Default: ``False``

   Enables the support integration.

   When disabled, the support menu item and userbar action
   are not available, and the support views cannot be accessed.

   Jira credentials are not required while the integration
   is disabled.

.. confval:: SUBMISSION_ENABLED

   :Type: Boolean
   :Default: ``False``

   Enables live support request submission to Jira.

   When disabled, authorized users can access the support
   interface and prepare requests for validation without
   creating Jira tickets.

   This setting has no effect when the integration itself
   is disabled.

Jira connection
~~~~~~~~~~~~~~~

.. confval:: BASE_URL

   :Type: String
   :Default: ``""``
   :Required: Yes, when enabled

   The base URL of the Jira Cloud site.

   Example:

   .. code-block:: python

      "BASE_URL": "https://example.atlassian.net",

   The URL must use HTTPS and must not contain credentials,
   query parameters, fragments, or an additional API path.

   A trailing slash is permitted.

.. confval:: EMAIL

   :Type: String
   :Default: ``""``
   :Required: Yes, when enabled

   The email address associated with the Jira integration
   account.

   This is used for API authentication and does not determine
   the reporter of submitted support requests.

.. confval:: API_TOKEN

   :Type: String
   :Default: ``""``
   :Required: Yes, when enabled

   The API token associated with the integration account.

   Store this value outside source control using environment
   variables or a secret management system.

.. confval:: TIMEOUT

   :Type: Positive integer
   :Default: ``10``

   The HTTP request timeout, in seconds, used when
   communicating with Jira.

   This is a per-request timeout rather than a maximum
   duration for the complete support submission workflow.

   The package does not automatically retry support request
   creation.

.. confval:: CACHE_TIMEOUT

   :Type: Positive integer
   :Default: ``3600``

   The lifetime, in seconds, of cached Jira metadata.

   Cached metadata includes service desks, request types,
   and request type field definitions.

   The package uses Django's configured default cache.

   A dedicated external cache service is not required.

   When using Django's local-memory cache, each application
   process maintains its own metadata cache.

Application identification
~~~~~~~~~~~~~~~~~~~~~~~~~~

.. confval:: APPLICATION_NAME

   :Type: String
   :Default: ``""``
   :Required: Yes, when enabled

   The name of the application or website using the
   integration.

   This value is displayed in the support interface and
   included in submitted support request descriptions.

   The maximum length is 255 characters.

.. confval:: ENVIRONMENT

   :Type: String
   :Default: ``""``

   An optional label identifying the application environment.

   Common examples include:

   * Development
   * Testing
   * Staging
   * Production

   This is a descriptive value. It does not change the
   Jira connection or automatically select different
   service desks.

Interface customization
~~~~~~~~~~~~~~~~~~~~~~~

.. confval:: SUPPORT_ORGANIZATION

   :Type: String
   :Default: ``""``

   The organization responsible for providing support.

   When configured, the organization name is included in
   applicable introductory and confirmation text.

   This setting helps distinguish the organization's
   support service from support provided by Wagtail itself.

   It does not affect Jira request routing or assignment.

.. confval:: MENU_LABEL

   :Type: String
   :Default: ``"Request support"``

   The label displayed in the Wagtail Help menu and used
   for support page headings.

   Example:

   .. code-block:: python

      "MENU_LABEL": "Request IT support",

   The value must be a non-empty string.

.. confval:: MENU_ORDER

   :Type: Integer
   :Default: ``10000``

   The ordering of the support menu item relative to other
   items in the Wagtail Help menu.

   Lower values generally place the item earlier in the menu.

.. confval:: INTRO_TEXT

   :Type: String
   :Default: ``""``

   Optional introductory text displayed on the support
   landing page.

   When omitted or empty, the package generates introductory
   text using the configured application and support
   organization names.

   Example:

   .. code-block:: python

      "INTRO_TEXT": (
          "Submit a support request through our Jira "
          "Service Desk. Requests are routed to the "
          "appropriate internal or external support team."
      ),

   The value is rendered as plain text. HTML markup is
   escaped rather than interpreted.

Contextual support
~~~~~~~~~~~~~~~~~~

.. confval:: USERBAR_ENABLED

   :Type: Boolean
   :Default: ``True``

   Enables the contextual support action in the Wagtail userbar.

   The action is available only to authorized Wagtail users
   when the userbar is rendered.

   Disabling this setting does not disable the support
   interface in the Wagtail administration area.

.. confval:: USERBAR_LABEL

   :Type: String
   :Default: ``"Request support"``

   The label displayed for the contextual support action
   in the Wagtail userbar.

   This setting is independent of ``MENU_LABEL``, which
   controls the Wagtail Help menu label and support page
   headings.

   Example:

   .. code-block:: python

      "USERBAR_LABEL": "Contact technical support",

   The value must be a non-empty string.
   HTML markup is escaped rather than interpreted.

.. confval:: CONTEXT_MAX_AGE

   :Type: Positive integer
   :Default: ``3600``

   The maximum age, in seconds, of a signed contextual
   support token.

   Context tokens associate the originating page and
   optional diagnostic information with the authenticated
   user.

   Expired context tokens cannot be used to submit their
   original diagnostic information.

.. confval:: CONTEXT_PROVIDER

   :Type: String or None
   :Default: ``None``

   The dotted Python import path of an optional callable
   that provides application-specific diagnostic information.

   Example:

   .. code-block:: python

      "CONTEXT_PROVIDER": (
          "example.support.get_support_context"
      ),

   The callable receives the current request and, when
   available, the associated Wagtail page.

   The package does not require a context provider.

   See :doc:`context_providers` for implementation examples
   and supported return values.

Submission protection
~~~~~~~~~~~~~~~~~~~~~

.. confval:: SUBMISSION_TOKEN_MAX_AGE

   :Type: Positive integer
   :Default: ``86400``

   The maximum lifetime, in seconds, of a support submission
   token.

   The default is 24 hours.

   Submission tokens are associated with the authenticated
   user and selected service desk and request type.

   Repeated submission of the same token is protected by
   a database-backed submission record.

   This setting also limits how long the token can be used
   to access its associated confirmation page.

.. confval:: SUBMISSION_RETENTION_DAYS

   :Type: Positive integer
   :Default: ``7``

   The retention period, in days, used by the submission
   cleanup management command.

   The retention period expressed in seconds must exceed
   ``SUBMISSION_TOKEN_MAX_AGE``.

   Submission records are eligible for cleanup only when
   both their expiration timestamp and last update
   timestamp are older than the retention cutoff.

   Records are not automatically deleted when their tokens
   expire.

   See :doc:`maintenance` for cleanup instructions.

Service desks
-------------

.. confval:: SERVICE_DESKS

   :Type: List of dictionaries
   :Default: ``[]``
   :Required: Yes, when enabled

   Defines the Jira service desks and request types available
   through the support interface.

   At least one service desk must be configured when the
   integration is enabled.

   The order of the list determines the display order of
   the service desks.

Each service desk configuration supports the following
settings.

id
~~

The Jira service desk ID.

This setting is required.

The ID must be a positive numeric string without leading
zeros, containing no more than 32 digits.

Each service desk ID must be unique within the configuration.

.. code-block:: python

   {
       "id": "12",
       "request_types": ["100"],
   }

request_types
~~~~~~~~~~~~~

A required, non-empty list of Jira request type IDs.

Request type IDs follow the same numeric string requirements
as service desk IDs.

Each request type ID must be unique within its service desk.

Only explicitly configured request types are exposed through
the support interface.

The order of the list determines the display order.

.. code-block:: python

   "request_types": [
       "100",
       "102",
       "101",
   ],

The request type names and descriptions are retrieved
directly from Jira.

request_type_icons
~~~~~~~~~~~~~~~~~~

An optional dictionary mapping request type IDs to Wagtail
icon names.

Default: ``{}``

.. code-block:: python

   "request_type_icons": {
       "100": "warning",
       "101": "edit",
       "102": "user",
   },

Icons can be configured for some or all request types.

Request types without an icon mapping are displayed without
an icon.

Each mapped request type ID must appear in the service
desk's ``request_types`` list.

Icon names must be non-empty strings without leading or
trailing whitespace.

The package does not verify that an icon exists in the
Wagtail icon registry. The consuming application is
responsible for selecting valid registered icons.

Custom icons registered by the consuming application can
also be used.

default_fields
~~~~~~~~~~~~~~

An optional dictionary of Jira field IDs and values that
are automatically included in support requests.

Default: ``{}``

This is useful for identifying the application, program,
department, or other information that would otherwise
need to be selected manually.

For example, a Jira single-select custom field can be
populated using an option ID:

.. code-block:: python

   "default_fields": {
       "customfield_10000": {
           "id": "20000",
       },
   },

A text field can be populated using a string:

.. code-block:: python

   "default_fields": {
       "customfield_10004": "Example department",
   },

Multiple default fields can be configured:

.. code-block:: python

   "default_fields": {
       "customfield_10000": {
           "id": "20000",
       },
       "customfield_10004": "Example department",
   },

The required value structure depends on the Jira field type.

Default fields are applied when the corresponding field
is available for the selected request type.

The following fields are reserved and cannot be configured
as default fields:

* ``summary``
* ``description``
* ``raiseOnBehalfOf``

These values are managed by the package.

Default fields must not conflict with configured URL or
billing code field mappings.

url_field
~~~~~~~~~

An optional Jira field ID used to store the originating
website URL.

Default: ``None``

.. code-block:: python

   "url_field": "customfield_10001",

The field is populated when a valid source URL is available
and the field is supported by the selected request type.

Query strings and fragments are removed from the source URL.

The source URL is also included in the application context
section of the request description when available.

Configuring a dedicated URL field is therefore optional.

billing_code_field
~~~~~~~~~~~~~~~~~~

An optional Jira field ID used to store a user-provided
billing code.

Default: ``None``

.. code-block:: python

   "billing_code_field": "customfield_10002",

When configured and available for the selected request
type, the support request form displays an optional
billing code field.

The maximum input length is 255 characters.

The billing code is included in the Jira request when
provided.

The URL and billing code field mappings must refer to
different fields.

Neither mapping may use a reserved field name or a field
already configured in ``default_fields``.

Multiple service desks
----------------------

Different service desks can have independent request
types, icons, and custom field mappings.

For example:

.. code-block:: python

   "SERVICE_DESKS": [
       {
           "id": "12",
           "request_types": ["100", "101"],
           "default_fields": {
               "customfield_10000": {
                   "id": "20000",
               },
           },
       },
       {
           "id": "52",
           "request_types": ["200", "201"],
           "default_fields": {
               "customfield_10003": {
                   "id": "20001",
               },
           },
       },
   ],

All configured service desks use the same Jira connection
credentials.

Connecting to multiple independent Jira sites within
a single package configuration is not currently supported.

All authorized Wagtail users can access the configured
service desks and request types.

Per-user or per-group service desk configuration is not
currently supported.

Request descriptions
--------------------

The package automatically supplements the user's request
description with available application context.

For example:

.. code-block:: text

   The event registration link is not working.

   Application context
   Application: Example Website
   Environment: Production
   Source URL: https://example.com/events/example-event/

   External system context
   Record ID: EVENT-123
   Record name: Example training event

The application name is always included.

The environment, source URL, and additional diagnostic
information are included when available.

See :doc:`context_providers` for information about supplying
additional diagnostic sections.

Form constraints
----------------

The standard support request form applies the following
input constraints:

.. list-table::
   :header-rows: 1
   :widths: 35 30 35

   * - Field
     - Required
     - Maximum length
   * - Summary
     - Yes
     - 255 characters
   * - Description
     - Yes
     - 20,000 characters
   * - Billing code
     - No
     - 255 characters

The description limit applies to the user's input before
application context is appended.

Jira may impose additional field-specific constraints.

The package validates required request fields against
available Jira request type metadata, but Jira remains
responsible for final request validation.

Configuration validation
------------------------

The package validates configuration when initializing
its Jira support service.

Validation includes:

* Required connection and application settings.
* Boolean, string, and integer setting types.
* HTTPS Jira base URLs.
* Service desk and request type identifier formats.
* Duplicate service desk and request type IDs.
* Request type icon mappings.
* Custom field mapping conflicts.
* Context provider import path format.
* Submission token lifetime and retention settings.

Invalid configuration prevents normal support request
processing.

Configuration validation does not guarantee that the
configured Jira credentials, permissions, field IDs,
or option values are valid on the remote Jira site.

Use validation-only mode to verify the configuration
before enabling live submissions.

See :doc:`troubleshooting` for assistance diagnosing
configuration and connection problems.
