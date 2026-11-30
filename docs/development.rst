Development
===========

This guide describes the development environment,
package architecture, testing procedures, and release
preparation for ``wagtail-jira-support``.

The package is developed as a reusable Django application
with native Wagtail administration integration.

Development objectives
-----------------------

The primary development objectives are:

* Maintain a small, focused package.
* Use native Django and Wagtail functionality where possible.
* Avoid unnecessary third-party dependencies.
* Keep application-specific logic outside the package.
* Provide predictable and secure Jira request submission.
* Maintain comprehensive automated test coverage.
* Avoid introducing additional infrastructure requirements.

Source code
-----------

The source code is available on GitHub:

https://github.com/donaldushman/wagtail-jira-support

The package is distributed under the MIT license.

Development environment
------------------------

Clone the repository:

.. code-block:: bash

   git clone https://github.com/donaldushman/wagtail-jira-support.git
   cd wagtail-jira-support

Create a Python virtual environment:

.. code-block:: bash

   python -m venv venv
   source venv/bin/activate

Upgrade pip and install the package in editable mode
with its development dependencies:

.. code-block:: bash

   python -m pip install --upgrade pip
   python -m pip install -e ".[dev,docs,postgres]"

The optional dependency groups provide tools for:

* Automated testing and coverage reporting.
* Code linting and formatting.
* Package building and validation.
* Sphinx documentation.
* PostgreSQL testing.

The package requires Python 3.12 or later.

Project structure
------------------

The project uses a standard Python source layout.

.. code-block:: text

   wagtail-jira-support/
   ├── docs/
   ├── src/
   │   └── wagtail_jira_support/
   │       ├── management/
   │       ├── migrations/
   │       ├── templates/
   │       ├── apps.py
   │       ├── client.py
   │       ├── conf.py
   │       ├── context.py
   │       ├── exceptions.py
   │       ├── forms.py
   │       ├── models.py
   │       ├── providers.py
   │       ├── services.py
   │       ├── submissions.py
   │       ├── urls.py
   │       ├── userbar.py
   │       ├── views.py
   │       └── wagtail_hooks.py
   ├── tests/
   ├── CHANGELOG.md
   ├── LICENSE
   ├── README.md
   └── pyproject.toml

The package implementation is located in
``src/wagtail_jira_support/``.

Automated tests are maintained separately in ``tests/``.

Package architecture
---------------------

The package separates HTTP communication, business logic,
configuration, diagnostic context, submission state, and
user interface functionality.

Configuration
~~~~~~~~~~~~~

``conf.py``

Provides default settings, configuration loading, and
configuration validation.

Configuration is supplied through the consuming
application's ``WAGTAIL_JIRA_SUPPORT`` setting.

Jira API client
~~~~~~~~~~~~~~~

``client.py``

Provides low-level communication with the Jira Cloud
Platform and Jira Service Management REST APIs.

Responsibilities include:

* HTTP authentication.
* Request timeouts.
* API response handling.
* Pagination.
* Connection and HTTP error classification.
* Support request creation.

The client does not depend on Wagtail forms or templates.

Automatic retries are deliberately avoided for support
request creation.

Service layer
~~~~~~~~~~~~~

``services.py``

Coordinates Jira operations and implements the package's
support request business logic.

Responsibilities include:

* Service desk and request type discovery.
* Configuration allowlist enforcement.
* Metadata caching.
* Required field validation.
* Default field mapping.
* Requester identification.
* Support request preparation and submission.
* Jira response validation.

The service layer separates Jira-specific operations
from the user interface.

Diagnostic context
~~~~~~~~~~~~~~~~~~

``context.py`` and ``providers.py``

Manage contextual support information.

Responsibilities include:

* Originating URL sanitization.
* Signed context token creation and validation.
* Context provider loading and execution.
* Diagnostic information normalization.
* Diagnostic information size limits.
* Request description construction.
* Customer portal URL validation.

Application-specific diagnostic logic belongs in the
consuming application rather than the package.

Submission protection
~~~~~~~~~~~~~~~~~~~~~

``submissions.py`` and ``models.py``

Implement persistent submission state and duplicate
submission protection.

Responsibilities include:

* Signed submission token creation and validation.
* Atomic submission claims.
* Submission identity validation.
* Submission state transitions.
* Confirmation metadata storage.
* Protection against repeated processing of a token.

The database claim must be committed before Jira
request creation is attempted.

Changes to this functionality should preserve the
transaction and failure-handling guarantees described
in :doc:`security`.

User interface
~~~~~~~~~~~~~~

``views.py``, ``forms.py``, ``urls.py``, and ``templates/``

Provide the support landing page, request forms,
submission handling, and confirmation pages.

The interface uses native Wagtail administration
templates and styling where possible.

Wagtail integration
~~~~~~~~~~~~~~~~~~~

``wagtail_hooks.py`` and ``userbar.py``

Register the administration URLs, Help menu item,
and contextual Wagtail userbar action.

Access checks are enforced independently by the
support views.

Exception handling
~~~~~~~~~~~~~~~~~~

``exceptions.py``

Defines package-specific exceptions for configuration,
authentication, permissions, connectivity, validation,
requester identification, and submission state errors.

The exception hierarchy allows the service and view
layers to distinguish recoverable failures from
uncertain submission outcomes.

Maintenance commands
~~~~~~~~~~~~~~~~~~~~

``management/commands/``

Contains Django management commands used for package
maintenance.

The submission cleanup command removes expired local
submission records without communicating with Jira.

Request processing
-------------------

A typical live support request follows this sequence:

#. An authorized user opens the support interface.
#. The package retrieves or loads cached Jira metadata.
#. The user selects a configured request type.
#. The package displays the support request form and
   creates a signed submission token.
#. The user completes and submits the form.
#. The package validates the form and submission token.
#. The package atomically claims the submission identifier.
#. The service layer prepares the Jira request.
#. The authenticated user is resolved to a Jira account.
#. The Jira request is submitted on behalf of that user.
#. The submission outcome is recorded locally.
#. The user is redirected to the confirmation page.

If the same completed submission token is submitted
again, the package redirects to its existing confirmation
rather than creating another Jira request.

Validation-only requests do not create submission
claims or Jira tickets.

See :doc:`security` for additional information about
submission failure handling.

Testing
-------

The package uses Django's built-in testing framework.

The automated test suite does not require live Jira
credentials or access to a Jira instance.

Jira API interactions are mocked during automated tests.

SQLite tests
~~~~~~~~~~~~

The default test configuration uses an in-memory SQLite
database.

Run the test suite from the repository root:

.. code-block:: bash

   python -m django test --settings=tests.settings

This is the recommended test configuration for routine
development.

The default test suite covers configuration, API client
behavior, service logic, forms, views, context providers,
Wagtail integration, submission state, and maintenance
commands.

Tests requiring PostgreSQL are skipped when running
against SQLite.

Running individual tests
~~~~~~~~~~~~~~~~~~~~~~~~

Individual test modules can be executed using Django's
standard test labels.

For example:

.. code-block:: bash

   python -m django test tests.test_conf \
       --settings=tests.settings

To run submission protection tests:

.. code-block:: bash

   python -m django test tests.test_submissions \
       --settings=tests.settings

PostgreSQL tests
~~~~~~~~~~~~~~~~

PostgreSQL is used to verify database concurrency and
transaction behavior that cannot be adequately exercised
using an in-memory SQLite database.

Install the optional PostgreSQL dependencies if they
are not already installed:

.. code-block:: bash

   python -m pip install -e ".[postgres]"

Create a dedicated PostgreSQL database and test account.

The account must have permission to create and remove
the temporary Django test database.

For example, from a PostgreSQL administration session:

.. code-block:: sql

   CREATE ROLE jira_support_test
       WITH LOGIN CREATEDB;

   CREATE DATABASE wagtail_jira_support
       OWNER jira_support_test;

Set a password for the account using an appropriate
PostgreSQL administration mechanism.

When using psql, the password can be assigned with:

.. code-block:: text

   \password jira_support_test

Configure the test database connection:

.. code-block:: bash

   export POSTGRES_DB="wagtail_jira_support"
   export POSTGRES_USER="jira_support_test"
   export POSTGRES_HOST="127.0.0.1"
   export POSTGRES_PORT="5432"

   read -rsp "PostgreSQL password: " POSTGRES_PASSWORD
   export POSTGRES_PASSWORD
   echo

Adjust the connection settings for your local
PostgreSQL installation.

Run the PostgreSQL test suite:

.. code-block:: bash

   python -m django test --settings=tests.settings_postgres

The PostgreSQL configuration also enables
``ATOMIC_REQUESTS`` to verify that the support submission
view operates correctly when automatic request-level
transactions are enabled.

Concurrency testing
~~~~~~~~~~~~~~~~~~~

PostgreSQL-specific tests verify important submission
protection behavior, including:

* Simultaneous claims of the same submission token.
* Visibility of committed claims across database connections.
* Prevention of repeated uncertain submissions.
* Submission behavior with automatic request transactions.
* Confirmation handling following successful submission.

These tests use independent database connections to
exercise actual transaction and concurrency behavior.

Mocked unit tests alone are not sufficient to verify
these guarantees.

Run the PostgreSQL test suite when modifying submission
claims, transaction handling, database models, or
submission state transitions.

Test coverage
-------------

The project uses coverage.py with branch coverage enabled.

Run the default test suite with coverage:

.. code-block:: bash

   coverage erase
   coverage run -m django test --settings=tests.settings
   coverage report -m

Generate an HTML coverage report:

.. code-block:: bash

   coverage html

The report is available at:

.. code-block:: text

   htmlcov/index.html

To generate a coverage report using PostgreSQL:

.. code-block:: bash

   coverage erase
   coverage run -m django test \
       --settings=tests.settings_postgres
   coverage report -m

The project aims to maintain complete statement and
branch coverage of the package implementation.

Coverage is not a substitute for meaningful tests.
Tests should verify expected behavior, error handling,
and security boundaries rather than simply execute
individual lines of code.

Code quality
------------

The project uses Ruff for linting and formatting.

Run linting checks:

.. code-block:: bash

   ruff check .

Check code formatting:

.. code-block:: bash

   ruff format --check .

Apply automatic linting fixes:

.. code-block:: bash

   ruff check . --fix

Apply code formatting:

.. code-block:: bash

   ruff format .

Ruff configuration is maintained in ``pyproject.toml``.

Database migrations
--------------------

Changes to persistent package models must include
appropriate Django database migrations.

Generate migrations using the package test configuration:

.. code-block:: bash

   python -m django makemigrations wagtail_jira_support \
       --settings=tests.settings

Check for uncommitted model changes:

.. code-block:: bash

   python -m django makemigrations --check --dry-run \
       --settings=tests.settings

Review generated migrations before committing them.

Migration changes should be tested using both SQLite
and PostgreSQL.

Testing in a consuming application
-----------------------------------

The package can be installed in editable mode within
another Django and Wagtail project.

From the consuming application's virtual environment:

.. code-block:: bash

   python -m pip install -e /path/to/wagtail-jira-support

Add the package to ``INSTALLED_APPS`` and configure it
as described in :doc:`installation` and :doc:`quickstart`.

Editable installation allows changes to the package
source code to be tested without rebuilding and
reinstalling a distribution for every change.

Restart the consuming application when necessary.

Live integration testing
~~~~~~~~~~~~~~~~~~~~~~~~~

Automated tests should be supplemented by representative
live Jira integration testing before a release.

Verify:

* Support menu and userbar integration.
* Service desk and request type ordering.
* Custom field mappings.
* Requester identification.
* Raise-on-behalf-of behavior.
* Diagnostic information.
* Successful request creation.
* Confirmation and customer portal links.
* Repeated submission protection.
* Jira notifications and automation.

Use a suitable non-production application environment
and designated Jira test request types where possible.

Live integration testing creates actual Jira requests
when submissions are enabled.

Documentation
-------------

The project documentation is maintained using Sphinx
and reStructuredText.

Documentation dependencies are available through the
``docs`` optional dependency group:

.. code-block:: bash

   python -m pip install -e ".[docs]"

Build the documentation:

.. code-block:: bash

   sphinx-build -b html -W docs docs/_build/html

The ``-W`` option treats documentation warnings as
build failures.

To serve the generated documentation locally:

.. code-block:: bash

   python -m http.server 8001 \
       --bind 127.0.0.1 \
       --directory docs/_build/html

Open the documentation in a browser:

http://localhost:8001/

Rebuild the documentation after modifying source files.

Generated documentation files should not be committed
to the source repository.

Building distributions
-----------------------

The package uses setuptools and standard Python
packaging tools.

Package metadata, dependencies, and build configuration
are maintained in ``pyproject.toml``.

Build the source distribution and wheel:

.. code-block:: bash

   python -m build

Generated distributions are placed in:

.. code-block:: text

   dist/

Validate the distribution metadata:

.. code-block:: bash

   python -m twine check dist/*

Remove obsolete distribution files before building a
release to avoid accidentally publishing older artifacts.

Distribution testing
~~~~~~~~~~~~~~~~~~~~

Before publishing a release, verify that the generated
wheel can be installed in a clean virtual environment.

Confirm that the distribution includes:

* Package Python modules.
* Database migrations.
* Management commands.
* Wagtail templates.
* Required package metadata.
* License information.

A successful editable installation does not guarantee
that every required file is included in the built
distribution.

Versioning
----------

The package follows semantic versioning conventions.

Version information is maintained in ``pyproject.toml``.

The documentation obtains its release version from
the installed package metadata.

The changelog records user-facing changes, important
fixes, compatibility changes, and migration requirements.

Release preparation
--------------------

Before preparing a release:

* Run the complete SQLite test suite.
* Run the complete PostgreSQL test suite.
* Review statement and branch coverage.
* Run Ruff linting and formatting checks.
* Verify database migrations.
* Build documentation without warnings.
* Review the README and changelog.
* Verify package compatibility requirements.
* Perform representative live integration testing.
* Build and validate distribution artifacts.
* Verify installation from the generated wheel.

Publishing and release tagging should occur only after
the release artifacts have been validated.

Contributing
------------

Contributions should preserve the package's focused
scope and reusable architecture.

Application-specific functionality should generally
be implemented in the consuming application using
configuration or context providers.

Changes should include appropriate automated tests
and documentation updates.

Security-sensitive changes, particularly those involving
requester identity, context tokens, Jira credentials,
or submission protection, require careful review.

Report bugs and proposed enhancements through the
GitHub issue tracker:

https://github.com/donaldushman/wagtail-jira-support/issues

Related documentation
----------------------

* :doc:`installation`
* :doc:`configuration`
* :doc:`context_providers`
* :doc:`security`
* :doc:`maintenance`
* :doc:`changelog`
