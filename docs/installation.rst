Installation
============

Requirements
------------

``wagtail-jira-support`` requires:

* Python 3.12 or later.
* Django 5.2 or later.
* Wagtail 7.4 or later.
* A Jira Cloud site with Jira Service Management.
* A Jira account with the permissions necessary to create
  support requests on behalf of other users.

The package uses the existing Django database and cache
configuration. No additional infrastructure or external
cache service is required.

Tested compatibility
---------------------

The package is automatically tested using GitHub Actions
across the following framework combinations.

.. list-table::
   :header-rows: 1
   :widths: 30 35 35

   * - Python
     - Django
     - Wagtail
   * - 3.12
     - 5.2
     - 7.4
   * - 3.12
     - 6.0
     - 7.4
   * - 3.12
     - 6.0
     - 8.0
   * - 3.13
     - 5.2
     - 7.4
   * - 3.13
     - 6.0
     - 8.1
   * - 3.13
     - 6.1
     - 8.1
   * - 3.14
     - 5.2
     - 7.4
   * - 3.14
     - 6.0
     - 8.0
   * - 3.14
     - 6.1
     - 8.1

Compatibility tests use SQLite and the latest available
patch releases within each specified framework version.

Additional PostgreSQL 18 tests verify concurrency,
transaction handling, and duplicate submission protection
using Python 3.12, Django 6.0, and Wagtail 8.0.

Other compatible framework combinations may work but
are not explicitly covered by the automated test matrix.


Installing the package
----------------------

Install the package using pip:

.. code-block:: bash

   pip install wagtail-jira-support

To install the latest development version directly from GitHub:

.. code-block:: bash

   pip install git+https://github.com/donaldushman/wagtail-jira-support.git

Django configuration
--------------------

Add ``wagtail_jira_support`` to your project's
``INSTALLED_APPS`` setting:

.. code-block:: python

   INSTALLED_APPS = [
       # Existing applications
       "wagtail_jira_support",
   ]

The package registers its administration URLs and menu items
through Wagtail hooks. No additional URL configuration is
required.

Database migrations
-------------------

Apply the package's database migrations:

.. code-block:: bash

   python manage.py migrate

The package maintains a small database table to track support
submission state and prevent duplicate submissions.

Support request descriptions, billing codes, requester email
addresses, and diagnostic context are not stored in this table.

Jira remains the system of record for submitted support requests.

Database considerations
~~~~~~~~~~~~~~~~~~~~~~~

The package supports SQLite for local development and testing.
PostgreSQL is recommended for production deployments.

Database autocommit must be enabled when processing support
submissions. The submission view explicitly opts out of
Django's ``ATOMIC_REQUESTS`` behavior to ensure that submission
claims are committed before communicating with Jira.

The package expects to use the default Django database and
requires ``USE_TZ = True``.

Initial configuration
---------------------

The package is disabled by default. Installing the application
and applying its migrations will not automatically expose the
support interface to users.

Configuration is provided through the
``WAGTAIL_JIRA_SUPPORT`` setting in your Django settings file.

See :doc:`quickstart` for a minimal working configuration.

See :doc:`jira_setup` for information about Jira credentials,
permissions, service desk IDs, and request type IDs.

Verifying the installation
--------------------------

Run Django's system checks:

.. code-block:: bash

   python manage.py check

Verify that the package's migrations have been applied:

.. code-block:: bash

   python manage.py showmigrations wagtail_jira_support

After enabling and configuring the package, authorized Wagtail
users will see a support link in the Wagtail Help menu.

Upgrading
---------

To upgrade an existing installation:

.. code-block:: bash

   pip install --upgrade wagtail-jira-support
   python manage.py migrate

Review the :doc:`changelog` before upgrading to a new release.

Uninstalling
------------

To temporarily disable the integration without removing its
configuration or database records, set ``ENABLED`` to
``False``:

.. code-block:: python

   WAGTAIL_JIRA_SUPPORT = {
       # Existing configuration
       "ENABLED": False,
   }

To permanently remove the package, first consider whether
existing submission records need to be retained.

If the records are no longer required, reverse the package's
migrations before removing it from ``INSTALLED_APPS``:

.. code-block:: bash

   python manage.py migrate wagtail_jira_support zero

.. warning::

   Reversing the package's migrations permanently removes
   local submission records. Existing support requests in
   Jira are not affected.

Remove ``wagtail_jira_support`` from ``INSTALLED_APPS``,
remove the ``WAGTAIL_JIRA_SUPPORT`` setting, and uninstall
the package:

.. code-block:: bash

   pip uninstall wagtail-jira-support
