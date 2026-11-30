wagtail-jira-support
====================

**wagtail-jira-support** is a reusable Django application that
integrates Jira Service Management with the Wagtail administration
interface.

It allows authorized Wagtail users to submit support requests
directly from their website without navigating to a separate
support portal. Requests are created in Jira on behalf of the
authenticated user and can include application-specific diagnostic
information.

Features
--------

* Native Wagtail administration interface.
* Support for multiple Jira service desks and request types.
* Configurable request type availability, ordering, and icons.
* Support requests submitted on behalf of authenticated users.
* Automatic population of configured Jira custom fields.
* Contextual support requests from the Wagtail userbar.
* Extensible application-specific diagnostic context.
* Configurable support organization identification.
* Cached Jira service desk and request type metadata.
* Database-backed duplicate submission protection.
* Explicit handling of uncertain submission outcomes.
* Validation-only mode for configuration and testing.

Design objectives
-----------------

The package is designed to provide a lightweight integration
between Wagtail and Jira Service Management rather than replace
Jira's existing support portal or ticket management functionality.

Jira remains the system of record for support requests,
communications, assignments, and resolution.

The package is application-independent and can be configured
for different websites, organizations, and support workflows
without modifying its source code.

No dedicated background workers, message queues, or external
cache services are required.

Documentation
-------------

.. toctree::
   :maxdepth: 2
   :caption: Getting started:

   installation
   quickstart
   jira_setup

.. toctree::
   :maxdepth: 2
   :caption: User and configuration guides:

   usage
   configuration
   context_providers

.. toctree::
   :maxdepth: 2
   :caption: Administration:

   security
   maintenance
   troubleshooting

.. toctree::
   :maxdepth: 2
   :caption: Development:

   development
   changelog

Project information
-------------------

* `Source code <https://github.com/donaldushman/wagtail-jira-support>`_
* `Issue tracker <https://github.com/donaldushman/wagtail-jira-support/issues>`_
* License: MIT
