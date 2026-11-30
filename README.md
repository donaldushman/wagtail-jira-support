# wagtail-jira-support

[![PyPI](https://img.shields.io/pypi/v/wagtail-jira-support)](https://pypi.org/project/wagtail-jira-support/)
[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Django](https://img.shields.io/badge/Django-5.2%2B-092E20?logo=django&logoColor=white)](https://www.djangoproject.com/)
[![Wagtail](https://img.shields.io/badge/Wagtail-7.4%2B-43B1B0?logo=wagtail&logoColor=white)](https://wagtail.org/)
[![CI](https://github.com/donaldushman/wagtail-jira-support/actions/workflows/ci.yml/badge.svg)](https://github.com/donaldushman/wagtail-jira-support/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/badge/coverage-100%25-brightgreen)](https://github.com/donaldushman/wagtail-jira-support/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Documentation](https://img.shields.io/badge/documentation-latest-blue)](https://donaldushman.github.io/wagtail-jira-support/)


A reusable Django application that integrates Jira Service Management
with the Wagtail administration interface.

The package allows authorized Wagtail users to submit support requests
directly from their website, with automatic application context and
requester identification.

## Overview

wagtail-jira-support provides a lightweight alternative to directing
website administrators and content editors to a separate support portal.

Support requests are created directly in Jira Service Management on
behalf of the authenticated website user. Jira remains responsible
for request management, assignment, notifications, and communication
with requesters.

The package is designed for organizations that maintain multiple
websites, applications, or external system integrations and want
a consistent support experience.

## Features

- Native Wagtail administration interface.
- Configurable support link in the Wagtail Help menu.
- Contextual "Report a problem" action in the Wagtail userbar.
- Support for multiple Jira Service Management service desks.
- Configurable request types, display ordering, and icons.
- Automatic Jira custom field mapping.
- Optional billing code and source URL fields.
- Automatic requester identification by email address.
- Extensible application-specific diagnostic context.
- Database-backed duplicate submission protection.
- Jira request confirmation and customer portal links.
- Validation-only mode for configuration and testing.
- Configurable Jira metadata caching.

## Design principles

- Use native Django and Wagtail functionality where possible.
- Keep application-specific logic outside the package.
- Minimize runtime dependencies and infrastructure requirements.
- Avoid duplicating functionality already provided by Jira.
- Handle request submission failures conservatively.

No dedicated background worker, message queue, or external cache
service is required.

## Requirements

- Python 3.12+
- Django 5.2+
- Wagtail 7.4+
- Jira Cloud with Jira Service Management
- A Jira integration account with appropriate API permissions

PostgreSQL is recommended for production deployments.

## Installation

Install the package:

```bash
pip install wagtail-jira-support
```

Add the application to your Django settings:

```python
INSTALLED_APPS = [
    # Existing applications
    "wagtail_jira_support",
]
```

Apply database migrations:

```bash
python manage.py migrate
```

## Configuration

Add the following configuration to your Django settings:

```python
import os

WAGTAIL_JIRA_SUPPORT = {
    "ENABLED": True,
    "SUBMISSION_ENABLED": False,
    "BASE_URL": os.environ["JIRA_BASE_URL"],
    "EMAIL": os.environ["JIRA_EMAIL"],
    "API_TOKEN": os.environ["JIRA_API_TOKEN"],
    "APPLICATION_NAME": "Example Website",
    "ENVIRONMENT": "development",
    "SERVICE_DESKS": [
        {
            "id": "12",
            "request_types": ["100", "101"],
        },
    ],
}
```

Replace the service desk and request type IDs with the appropriate
values from your Jira instance.

The integration is disabled by default. Live submissions are also
disabled by default, allowing the configuration to be tested without
creating Jira tickets.

After verifying the configuration and Jira permissions, enable live
submissions:

```python
"SUBMISSION_ENABLED": True,
```

## Usage

Authorized Wagtail users can access the support interface through:

- **Help > Request support** in the Wagtail administration interface.
- **Report a problem** in the Wagtail userbar.

Users select a service desk and request type, complete the support
request form, and receive a Jira issue key and customer portal link
when available.

When accessed through the Wagtail userbar, the package automatically
captures the originating page URL.

## Application-specific context

Applications can provide additional diagnostic information through
an optional context provider.

For example, create `example/support.py`:

```python
def get_support_context(request, page=None):
    context = {}

    if page is not None:
        context["Wagtail context"] = {
            "Page ID": page.pk,
            "Page title": page.title,
        }

    context.update(getattr(request, "support_context", {}))

    return context
```

Add the provider to the existing package configuration:

```python
"CONTEXT_PROVIDER": "example.support.get_support_context",
```

This allows applications to include relevant information such as
Wagtail page identifiers, external record identifiers, application
versions, and integration details without modifying the package.

Diagnostic information should not contain credentials, authentication
tokens, or confidential application data.

## Security

The support interface is restricted to authenticated, active users
with Wagtail administration permission.

The package includes:

- Explicit service desk and request type allowlists.
- Server-side Jira authentication and requester identification.
- Signed, user-specific context and submission tokens.
- Persistent, atomic submission claims.
- Protection against repeated processing of the same submission token.
- Conservative handling of uncertain Jira submission outcomes.

The consuming application remains responsible for trustworthy user
identities, credential management, diagnostic information privacy,
and appropriate Jira permissions.

Duplicate submission protection applies to individual submission
tokens and does not guarantee exactly-once delivery across
independent systems.

## Maintenance

The package provides a management command for removing expired
local submission records:

```bash
python manage.py cleanup_jira_submissions
```

Preview eligible records without deleting them:

```bash
python manage.py cleanup_jira_submissions --dry-run
```

Running the cleanup command daily is recommended.

The command does not delete Jira support requests.

## Documentation

Detailed documentation is available in the `docs/` directory, including:

- Installation and quickstart
- Jira setup
- Configuration reference
- Usage guide
- Context providers
- Security
- Maintenance
- Troubleshooting
- Development

To build the documentation locally:

```bash
pip install -e ".[docs]"
sphinx-build -b html -W docs docs/_build/html
```

## Development

Clone the repository and install the development dependencies:

```bash
git clone https://github.com/donaldushman/wagtail-jira-support.git
cd wagtail-jira-support

python -m venv venv
source venv/bin/activate

pip install -e ".[dev,docs,postgres]"
```

Run the automated tests:

```bash
python -m django test --settings=tests.settings
```

Run linting and formatting checks:

```bash
ruff check .
ruff format --check .
```

See the development documentation for PostgreSQL concurrency tests,
coverage reporting, and release preparation.

## Project links

- [Source code](https://github.com/donaldushman/wagtail-jira-support)
- [Issue tracker](https://github.com/donaldushman/wagtail-jira-support/issues)
- [Changelog](CHANGELOG.md)
- [Documentation](https://donaldushman.github.io/wagtail-jira-support/)

## License

MIT License.

This is an independent open-source project and is not affiliated
with or endorsed by Atlassian or the Wagtail project.
