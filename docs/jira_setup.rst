Jira setup
==========

This guide describes how to configure Jira Cloud Service
Management for use with ``wagtail-jira-support``.

The package communicates with Jira using the Jira Cloud
Platform and Jira Service Management REST APIs.

Jira Data Center and self-hosted Jira installations are
not currently supported.

Integration account
-------------------

The package uses a Jira integration account to authenticate
API requests.

This account is separate from the authenticated Wagtail user
on whose behalf a support request is submitted.

For development and initial testing, an existing Jira account
with appropriate permissions may be sufficient.

For production deployments, a dedicated integration account
is recommended.

The integration account must be able to:

* Access the configured Jira service desks.
* Retrieve service desk and request type metadata.
* Retrieve request type field definitions.
* Search for Jira users by email address.
* Create support requests on behalf of other users.

The account does not inherently require Jira administrator
or Atlassian organization administrator permissions.

The exact permissions and licensing requirements depend on
your organization's Jira configuration.

Consult your Atlassian administrator when establishing a
dedicated integration account.

API authentication
------------------

The package currently uses HTTP Basic authentication with
an Atlassian account email address and API token.

API tokens can be managed through your Atlassian account:

https://id.atlassian.com/manage-profile/security/api-tokens

Create an API token compatible with authentication against
your Jira site's REST API endpoints.

The package expects the Jira site URL as its base URL.
Authentication methods requiring a different API gateway
or OAuth 2.0 are not currently supported.

Store the credentials in environment variables or an
appropriate secret management system.

.. warning::

   Never store API tokens in source control, documentation,
   screenshots, or publicly accessible configuration files.

   API tokens should be treated as passwords.

Preparing your environment
--------------------------

The following examples use Bash, curl, and jq.

Configure the Jira site URL and integration account email:

.. code-block:: bash

   export JIRA_BASE_URL="https://example.atlassian.net"
   export JIRA_EMAIL="integration@example.com"

Enter the API token:

.. code-block:: bash

   read -rsp "Jira API token: " JIRA_API_TOKEN
   export JIRA_API_TOKEN
   echo

The base URL should contain only the HTTPS scheme and
Jira site hostname, without an API endpoint or additional
path.

Verify authentication
---------------------

Use the Jira Platform API to verify the credentials:

.. code-block:: bash

   curl --silent --show-error --fail-with-body \
       --user "$JIRA_EMAIL:$JIRA_API_TOKEN" \
       --header "Accept: application/json" \
       "$JIRA_BASE_URL/rest/api/3/myself" | jq

A successful response contains information about the
authenticated Jira account.

An HTTP 401 response generally indicates an authentication
problem.

An HTTP 403 response generally indicates that the account
does not have the necessary permissions.

Discover service desk IDs
-------------------------

Retrieve the service desks accessible to the integration
account:

.. code-block:: bash

   curl --silent --show-error --fail-with-body \
       --user "$JIRA_EMAIL:$JIRA_API_TOKEN" \
       --header "Accept: application/json" \
       "$JIRA_BASE_URL/rest/servicedeskapi/servicedesk" \
       | jq '.values[] | {
           id,
           projectName,
           projectKey
       }'

Example output:

.. code-block:: json

   {
     "id": "12",
     "projectName": "Website Development",
     "projectKey": "WEB"
   }
   {
     "id": "52",
     "projectName": "Application Support",
     "projectKey": "APP"
   }

The service desk ID is used in the package configuration.

It is not the same as the Jira project ID or project key.

Discover request type IDs
-------------------------

Retrieve the available request types for a service desk:

.. code-block:: bash

   export SERVICE_DESK_ID="12"

   curl --silent --show-error --fail-with-body \
       --user "$JIRA_EMAIL:$JIRA_API_TOKEN" \
       --header "Accept: application/json" \
       "$JIRA_BASE_URL/rest/servicedeskapi/servicedesk/$SERVICE_DESK_ID/requesttype" \
       | jq '.values[] | {
           id,
           name,
           description
       }'

Example output:

.. code-block:: json

   {
     "id": "100",
     "name": "Report a website problem",
     "description": "Report an issue with a website."
   }
   {
     "id": "101",
     "name": "Request an enhancement",
     "description": "Request a new feature or improvement."
   }

Only request types explicitly listed in the package
configuration are exposed to Wagtail users.

The order of the configured request type IDs determines
their display order.

.. note::

   Jira collection endpoints may return paginated results.
   Inspect the pagination information in the full response
   if the desired service desk or request type is missing.

   The package handles pagination automatically. These
   command-line examples retrieve a single response page.

Discover request type fields
----------------------------

Retrieve the field definitions for a specific request type:

.. code-block:: bash

   export REQUEST_TYPE_ID="100"

   curl --silent --show-error --fail-with-body \
       --user "$JIRA_EMAIL:$JIRA_API_TOKEN" \
       --header "Accept: application/json" \
       "$JIRA_BASE_URL/rest/servicedeskapi/servicedesk/$SERVICE_DESK_ID/requesttype/$REQUEST_TYPE_ID/field" \
       | jq

The response includes:

* Fields available for the request type.
* Field identifiers and display names.
* Required field indicators.
* Valid values for applicable fields.
* Whether the integration account can raise requests on
  behalf of other users.

To display a simplified list of fields:

.. code-block:: bash

   curl --silent --show-error --fail-with-body \
       --user "$JIRA_EMAIL:$JIRA_API_TOKEN" \
       --header "Accept: application/json" \
       "$JIRA_BASE_URL/rest/servicedeskapi/servicedesk/$SERVICE_DESK_ID/requesttype/$REQUEST_TYPE_ID/field" \
       | jq '.requestTypeFields[] | {
           fieldId,
           name,
           required,
           validValues
       }'

Example field definition:

.. code-block:: json

   {
     "fieldId": "customfield_10000",
     "name": "Website / Application",
     "required": true,
     "validValues": [
       {
         "value": "20000",
         "label": "Example Website"
       }
     ]
   }

The field ID and option ID can be used to configure a
default field value:

.. code-block:: python

   "default_fields": {
       "customfield_10000": {
           "id": "20000",
       },
   },

The required value structure depends on the Jira field type.

See :doc:`configuration` for additional field mapping examples.

Required fields
---------------

The package provides a standard support request form rather
than dynamically reproducing every field in a Jira portal form.

The form provides:

* Summary.
* Description.
* An optional billing code, when configured and available.

Additional Jira fields can be populated automatically using
configured default values.

A request type that requires additional fields must have
those requirements satisfied by the package configuration.

Request types requiring interactive field selection,
attachments, or other unsupported input may not be suitable
for use with the package.

Verify raise-on-behalf-of permissions
-------------------------------------

The request type field response includes a
``canRaiseOnBehalfOf`` property.

Verify this permission for each configured request type:

.. code-block:: bash

   curl --silent --show-error --fail-with-body \
       --user "$JIRA_EMAIL:$JIRA_API_TOKEN" \
       --header "Accept: application/json" \
       "$JIRA_BASE_URL/rest/servicedeskapi/servicedesk/$SERVICE_DESK_ID/requesttype/$REQUEST_TYPE_ID/field" \
       | jq '.canRaiseOnBehalfOf'

The expected result is:

.. code-block:: json

   true

The package requires this permission when live submissions
are enabled.

It does not silently fall back to creating requests under
the integration account's identity.

Verify requester identification
--------------------------------

The package identifies requesters using the email address
associated with their authenticated Django user account.

To verify that the integration account can locate a user:

.. code-block:: bash

   export REQUESTER_EMAIL="editor@example.com"

   curl --silent --show-error --fail-with-body \
       --user "$JIRA_EMAIL:$JIRA_API_TOKEN" \
       --header "Accept: application/json" \
       --get \
       --data-urlencode "query=$REQUESTER_EMAIL" \
       --data-urlencode "maxResults=50" \
       "$JIRA_BASE_URL/rest/api/3/user/search" \
       | jq '.[] | {
           accountId,
           displayName,
           emailAddress,
           active
       }'

The package requires a unique active account with an email
address that exactly matches the authenticated user's email
address, ignoring case.

Submission is rejected if:

* The authenticated user has no email address.
* No matching active Jira account can be found.
* More than one eligible account matches.
* The matching account does not have a usable account ID.

Jira privacy settings and account permissions may affect
whether email addresses are available in search responses.

The package does not automatically provision Jira users
or customer accounts.

A successful user search does not necessarily guarantee
that the user is eligible to raise requests in every
configured service desk.

Verify the complete submission workflow using representative
user accounts before deploying to production.

Notifications and automation
----------------------------

The package creates support requests through the Jira
Service Management REST API.

Jira remains responsible for:

* Customer notifications.
* Agent notifications.
* Request assignment.
* Automation rules.
* Escalation and routing.
* Subsequent communication with requesters.

The package does not send independent confirmation emails
or implement its own notification system.

Verify that your existing Jira notification and automation
rules behave as expected for API-created requests.

Testing with an account other than the integration account
is recommended.

Credential rotation
-------------------

When rotating an API token:

#. Create a replacement token.
#. Update the application's secret configuration.
#. Restart or redeploy the application as necessary.
#. Verify metadata retrieval and live request submission.
#. Revoke the previous token after confirming the replacement
   works.

Changing credentials does not require a database migration.

The package scopes cached Jira metadata to the configured
connection credentials.

After completing command-line testing, remove credentials
from the current shell environment:

.. code-block:: bash

   unset JIRA_API_TOKEN JIRA_EMAIL JIRA_BASE_URL
   unset SERVICE_DESK_ID REQUEST_TYPE_ID REQUESTER_EMAIL

Additional resources
--------------------

* `Jira Service Management REST API
  <https://developer.atlassian.com/cloud/jira/service-desk/rest/>`_
* `Jira Cloud Platform REST API
  <https://developer.atlassian.com/cloud/jira/platform/rest/v3/>`_
* `Atlassian account API token management
  <https://id.atlassian.com/manage-profile/security/api-tokens>`_

See :doc:`quickstart` to configure the Wagtail integration
after verifying your Jira credentials and permissions.
