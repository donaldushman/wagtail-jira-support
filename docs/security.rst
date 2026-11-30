Security
========

The package is designed to provide a controlled integration
between authenticated Wagtail users and Jira Service
Management.

This document describes the security mechanisms implemented
by the package and the responsibilities of the consuming
application.

Access control
--------------

The support interface is restricted to users who:

* Are authenticated.
* Have an active Django user account.
* Have the ``wagtailadmin.access_admin`` permission.

These requirements apply to the support landing page,
request forms, confirmation pages, and contextual
userbar action.

The integration is disabled by default.

Enabling the integration does not grant Wagtail
administration permissions to existing users.

All authorized Wagtail users can access the configured
service desks and request types. The package does not
currently implement additional per-user or per-group
access restrictions.

Jira credentials
-----------------

Jira API requests are authenticated using the configured
integration account.

Credentials remain on the server and are not included
in rendered support forms or client-side JavaScript.

The package requires an HTTPS Jira base URL and does
not follow HTTP redirects when communicating with Jira.

For production deployments:

* Use a dedicated integration account where possible.
* Grant only the permissions required by the integration.
* Store credentials in environment variables or a secret
  management system.
* Rotate API tokens according to organizational policy.
* Revoke credentials that are no longer required.

See :doc:`jira_setup` for additional information.

Requester identity
-------------------

Support requests are submitted on behalf of the
authenticated Django user.

The package uses the email address associated with that
user to locate a corresponding active Jira account.

The requester identity is not accepted as an editable
form field.

The package requires a unique, exact email address match,
ignoring case, before submitting a request.

If the requester cannot be identified reliably, the
submission is rejected.

.. important::

   The consuming application must ensure that authenticated
   users cannot impersonate other users by assigning an
   unverified email address to their own Django account.

   The package relies on the identity established by the
   consuming application's authentication system.

The package does not independently verify ownership of
the authenticated user's email address.

Request type restrictions
--------------------------

Only explicitly configured service desks and request
types are available through the support interface.

Submitted service desk and request type identifiers are
validated against the configured allowlist.

Users cannot select arbitrary Jira projects or request
types by modifying support form URLs.

Configured default fields are managed by the server
rather than accepted as arbitrary user input.

Form protection
----------------

Support request forms use Django's standard form
validation and cross-site request forgery protection.

The consuming application must retain the appropriate
Django CSRF middleware and security configuration.

The package also applies input length limits and validates
required Jira fields before submitting requests.

Jira remains responsible for final request validation.

Context protection
-------------------

Contextual support requests may include the originating
website URL and application-specific diagnostic information.

This information is preserved using Django's cryptographic
signing mechanisms.

Context tokens are associated with the authenticated user
and have a configurable expiration period.

A context token created for one user cannot be used by
another user to submit its associated diagnostic information.

The default context token lifetime is one hour.

Signing and confidentiality
~~~~~~~~~~~~~~~~~~~~~~~~~~~~

.. warning::

   Signed context tokens are not encrypted.

Cryptographic signing protects the integrity of the
information but does not make its contents confidential.

Context tokens may appear in:

* Browser history.
* Application and reverse proxy logs.
* Monitoring systems.
* Analytics systems.
* Copied support interface URLs.

The consuming application must ensure that diagnostic
information is appropriate for these environments.

Source URL sanitization
~~~~~~~~~~~~~~~~~~~~~~~~

The package removes query strings and fragments from
originating page URLs.

URLs containing embedded authentication credentials
are rejected.

This reduces the risk of unintentionally including
sensitive URL parameters in support requests.

However, sensitive information may also be present
in URL paths.

The consuming application remains responsible for
determining whether its page URLs are appropriate
for inclusion in support requests.

Diagnostic information
~~~~~~~~~~~~~~~~~~~~~~

Context providers must not include credentials,
authentication tokens, confidential records, or
unnecessary personal information.

Diagnostic information becomes part of the Jira request
description and is subject to Jira's access controls,
retention policies, and notification configuration.

This information may be accessible to internal support
staff, external consultants, and other authorized
Jira users.

See :doc:`context_providers` for additional guidance.

Duplicate submission protection
--------------------------------

Creating a Jira support request is an external operation
that cannot be included in a local database transaction.

A communication failure does not necessarily indicate
that Jira failed to create the request.

Automatically retrying an unsuccessful HTTP request
could therefore create duplicate support tickets.

The package uses signed submission tokens and persistent
database records to reduce this risk.

Submission tokens
~~~~~~~~~~~~~~~~~

Each live support request form receives a signed
submission token.

The token identifies:

* A unique submission identifier.
* The authenticated user.
* The selected service desk.
* The selected request type.
* The submission expiration time.

The default submission token lifetime is 24 hours.

Tokens cannot be transferred between users or used
for a different service desk or request type.

Database-backed submission records
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Before attempting to create a Jira request, the package
atomically claims the submission identifier in the
application database.

The claim is committed before communication with Jira
begins.

This prevents multiple application processes from
simultaneously processing the same submission token.

The package does not hold an open database transaction
while waiting for Jira to respond.

Submission states
~~~~~~~~~~~~~~~~~

Submission records use three states.

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - State
     - Description
   * - Pending
     - The submission has been claimed, but its final
       outcome has not been recorded.
   * - Completed
     - Jira successfully created the request and its
       confirmation information has been recorded.
   * - Uncertain
     - The package could not reliably determine the
       outcome of the submission.

Repeated submissions using a completed token are
redirected to the existing confirmation page.

Pending and uncertain submissions are not automatically
submitted again.

Definite submission failures
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When the package determines that a request was rejected
or that creation was not attempted, the submission claim
can be released.

This allows the user to correct the problem and retry
using the existing submission token.

Uncertain submission outcomes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

When Jira may have created a request but the package
cannot confirm the result, the submission record is
retained.

Examples include:

* Communication failures during request creation.
* Unexpected responses from Jira.
* Failure to record a successful Jira response in the
  local database.
* Application process termination during submission.

An interrupted application process may leave a submission
in the pending state.

Pending records are deliberately not treated as safe
to retry simply because they are old.

Users should verify whether the request exists in Jira
before creating another request.

Protection limitations
~~~~~~~~~~~~~~~~~~~~~~

Duplicate submission protection applies to repeated use
of the same submission token.

It does not prevent users from intentionally or
accidentally creating equivalent requests using
different forms or submission tokens.

The package does not provide a distributed transaction
between Django and Jira and cannot guarantee exactly-once
delivery under every possible failure condition.

Database requirements
----------------------

The package uses the consuming application's database
for persistent submission records.

The submission protection mechanism expects:

* Django's default database connection.
* Database autocommit to be enabled.
* Support for database transactions and uniqueness
  constraints.
* ``USE_TZ = True``.

The support submission view is excluded from automatic
request-level transactions so that submission claims
can be committed before communicating with Jira.

PostgreSQL is recommended for production deployments.

Custom database routing and multi-database arrangements
are not currently supported configurations for the
submission protection mechanism.

Local data storage
-------------------

The package stores limited submission metadata in the
application database.

Stored information includes:

* Submission identifier.
* Django user identifier.
* Jira service desk and request type identifiers.
* Submission state.
* Creation, update, and expiration timestamps.
* Jira issue key and customer portal URL, when available.
* Application, service desk, and request type names.

The submission model does not store:

* Request summaries or descriptions.
* Billing codes.
* Requester email addresses.
* Application-specific diagnostic information.
* Jira authentication credentials.

Jira remains the system of record for submitted support
requests.

Expired submission records can be removed using the
provided cleanup management command.

See :doc:`maintenance` for retention and cleanup details.

Logging
--------

The package logs relevant integration failures to assist
with troubleshooting.

Unexpected exception handling is designed to avoid
unnecessarily logging sensitive request content.

The consuming application remains responsible for
configuring log collection, access controls, and
retention policies.

Avoid enabling unrestricted HTTP request and response
logging in production.

Deployment responsibilities
----------------------------

The consuming application is responsible for:

* Secure authentication and verified user identities.
* HTTPS configuration.
* Django security settings and middleware.
* Credential storage and rotation.
* Appropriate Jira permissions and access controls.
* Diagnostic information privacy.
* Request rate limiting, where appropriate.
* Database maintenance and backups.
* Dependency and security updates.

The package does not replace the consuming application's
existing security controls.

Related documentation
----------------------

* :doc:`configuration`
* :doc:`jira_setup`
* :doc:`context_providers`
* :doc:`maintenance`
* :doc:`troubleshooting`
