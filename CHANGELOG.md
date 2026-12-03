# Changelog

All notable changes to this project will be documented in this file.

The project follows [Semantic Versioning](https://semver.org/).

## [0.1.2] - 2026-12-03

### Added

- Add the `USERBAR_LABEL` setting to customize the contextual
  support action independently of the Wagtail Help menu label.

### Changed

- Change the default Wagtail userbar action label from
  "Report a problem" to "Request support" to better reflect
  the range of supported request types.

## [0.1.1] - 2026-12-02

### Added

- Automatically include a server-generated UTC submission timestamp
  in the Jira request's application context, with second-level
  precision to assist with troubleshooting and log correlation.

## [0.1.0] - 2026-12-01

Initial release of wagtail-jira-support.

### Added

#### Wagtail integration

- Native Wagtail administration support interface.
- Configurable support link in the Wagtail Help menu.
- Contextual "Report a problem" action in the Wagtail userbar.
- Support for multiple Jira Service Management service desks.
- Configurable request type allowlists, display ordering, and icons.
- Configurable application name, environment, support organization,
  menu label, and introductory text.
- Native Wagtail support request forms and confirmation pages.

#### Jira integration

- Jira Cloud REST API client with API token authentication.
- Service desk, request type, and field metadata discovery.
- Automatic pagination of Jira metadata collections.
- Configurable metadata caching using Django's default cache.
- Configurable HTTP request timeouts.
- Automatic default field mapping.
- Optional source URL and billing code field mappings.
- Required field validation using Jira request type metadata.
- Requester identification using the authenticated user's email address.
- Support request creation on behalf of the authenticated user.
- Validation-only mode for configuration and integration testing.
- Jira issue key and customer portal links on confirmation pages.

#### Diagnostic context

- Automatic originating page URL capture through the Wagtail userbar.
- Source URL sanitization.
- Signed, user-specific contextual support tokens.
- Configurable application-specific context providers.
- Support for Wagtail page and external application record information.
- Diagnostic information normalization and size limits.
- Automatic inclusion of application context in Jira request descriptions.

#### Security and submission protection

- Access restricted to authenticated, active users with Wagtail
  administration permission.
- HTTPS Jira connection requirements.
- Server-side requester identification and field mapping.
- Signed, expiring submission tokens.
- Persistent database-backed submission claims.
- Atomic duplicate submission protection across application processes.
- Explicit pending, completed, and uncertain submission states.
- Conservative handling of ambiguous Jira request creation failures.
- Reuse of existing confirmation pages for repeated completed submissions.
- Customer portal URL validation.
- Configurable submission token lifetime and record retention.
- Management command for expired submission record cleanup.
- Dry-run support for submission record cleanup.

#### Development and documentation

- Automated unit and integration tests.
- SQLite and PostgreSQL test configurations.
- PostgreSQL concurrency and transaction tests.
- Statement and branch coverage reporting.
- Ruff linting and formatting configuration.
- Standard Python source distribution and wheel packaging.
- Sphinx installation, configuration, usage, security,
  maintenance, troubleshooting, and development documentation.

### Requirements

- Python 3.12 or later.
- Django 5.2 or later.
- Wagtail 7.4 or later.
- Jira Cloud with Jira Service Management.
- A Jira integration account with the required API permissions.

PostgreSQL is recommended for production deployments.

The package does not require a dedicated background worker,
message queue, or external cache service.
