Maintenance
===========

The package is designed to operate within the consuming
application's existing infrastructure.

It does not require a dedicated server, background
worker, message queue, or external cache service.

Routine maintenance primarily consists of managing
submission records, Jira credentials, and configuration
changes.

Submission record cleanup
--------------------------

The package maintains local submission records to
protect against duplicate request creation.

These records are retained after their associated
submission tokens expire.

The following management command removes records that
are eligible for cleanup:

.. code-block:: bash

   python manage.py cleanup_jira_submissions

The command operates only on local submission records.

It does not communicate with Jira or delete Jira
support requests.

Previewing cleanup
~~~~~~~~~~~~~~~~~~

To determine how many records are eligible for deletion
without modifying the database:

.. code-block:: bash

   python manage.py cleanup_jira_submissions --dry-run

This is useful when verifying retention settings or
introducing the cleanup command into an existing
maintenance schedule.

Retention policy
~~~~~~~~~~~~~~~~~

Two configuration settings determine the lifetime
and retention of submission records:

``SUBMISSION_TOKEN_MAX_AGE``
    The maximum submission token lifetime in seconds.
    The default is 86,400 seconds, or 24 hours.

``SUBMISSION_RETENTION_DAYS``
    The submission record retention period in days.
    The default is seven days.

A submission record is eligible for cleanup only when
both its expiration timestamp and its last update
timestamp are older than the retention cutoff.

With the default configuration, a newly created
submission record will generally become eligible
for cleanup after approximately eight days.

The retention period expressed in seconds must exceed
the maximum submission token lifetime.

All submission states are subject to the same cleanup
criteria.

Removing an expired pending or uncertain submission
record does not cause the associated request to be
submitted again.

Scheduling cleanup
~~~~~~~~~~~~~~~~~~~

Running the cleanup command once per day is sufficient
for most installations.

Use the consuming application's existing scheduled
maintenance mechanism.

For example, a cron-based installation could use:

.. code-block:: text

   15 3 * * * /path/to/venv/bin/python /path/to/manage.py cleanup_jira_submissions

Adjust the executable paths, working directory,
environment variables, and schedule as appropriate
for your deployment.

Other suitable scheduling mechanisms include managed
platform schedulers and existing Django maintenance
jobs.

The package does not automatically schedule the
cleanup command.

The command can also be run when the support integration
is disabled.

Database backups
-----------------

Submission records are stored in the consuming
application's database.

They should be included in the application's existing
database backup processes.

A separate backup process is not required.

Restoring an older database backup may remove submission
records created after the backup was taken.

This can affect duplicate submission protection for
previously issued tokens that remain valid.

Consider this limitation when restoring a production
database following an incident.

Jira remains the system of record for support requests.

Metadata caching
-----------------

The package caches Jira service desk, request type,
and field metadata using Django's default cache.

The default cache lifetime is one hour.

This reduces the number of API requests required
when users access the support interface.

The package does not cache submitted support request
content.

Jira configuration changes
~~~~~~~~~~~~~~~~~~~~~~~~~~

Changes made directly in Jira may not appear immediately
in the Wagtail support interface.

Examples include:

* Renamed service desks.
* Updated request type descriptions.
* Modified required fields.
* Added or removed custom fields.
* Changed raise-on-behalf-of permissions.

Cached metadata is refreshed after its configured
expiration period.

For development and troubleshooting, a shorter cache
lifetime may be useful:

.. code-block:: python

   "CACHE_TIMEOUT": 60,

Avoid unnecessarily short cache lifetimes in production.

Cache clearing
~~~~~~~~~~~~~~~

The package does not require routine manual cache clearing.

If immediate metadata refresh is necessary, use an
appropriate cache invalidation mechanism for your
deployment.

Restarting application processes clears their local-memory
caches but does not necessarily clear a shared cache.

.. caution::

   Clearing Django's entire default cache may affect
   unrelated application functionality.

   Do not clear a shared production cache without
   understanding the consequences.

Credential rotation
--------------------

Jira credentials can be rotated without changing the
package's database schema.

Update the configured credentials, restart or redeploy
the application as necessary, and verify the integration.

See :doc:`jira_setup` for the recommended rotation process.

Changing service desk configuration
-----------------------------------

Service desk and request type mappings can be updated
through Django settings.

After making changes:

#. Restart or redeploy the application as necessary.
#. Verify the support landing page.
#. Verify the affected request forms.
#. Confirm required field mappings.
#. Test a representative live submission.
#. Verify Jira routing and notifications.

Previously created Jira support requests are not modified
when the package configuration changes.

Monitoring
-----------

The package does not provide a separate monitoring
dashboard.

Use the consuming application's existing logging and
monitoring infrastructure to identify:

* Jira authentication failures.
* Jira permission failures.
* Connection and timeout errors.
* Unexpected submission failures.
* Uncertain submission outcomes.
* Context provider failures.
* Database errors.

An increase in pending or uncertain submission records
may warrant investigation.

Inspecting submission records
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Administrators with appropriate application access can
inspect submission records through the Django shell.

.. code-block:: bash

   python manage.py shell

For example, to summarize records by submission state:

.. code-block:: python

   from django.db.models import Count

   from wagtail_jira_support.models import SupportSubmission

   SupportSubmission.objects.values("status").annotate(
       total=Count("pk")
   ).order_by("status")

To inspect recent uncertain submissions:

.. code-block:: python

   SupportSubmission.objects.filter(
       status="uncertain"
   ).order_by("-updated_at")[:20]

These operations do not communicate with Jira.

The package does not register a dedicated Wagtail or
Django administration interface for submission records.

.. warning::

   Do not manually delete active submission records or
   reset pending or uncertain records to permit retries.

   Doing so may bypass duplicate submission protection.

Package upgrades
-----------------

Before upgrading:

* Review the package changelog.
* Review any configuration changes.
* Ensure that a current database backup is available.
* Test the upgrade in a non-production environment.

Upgrade the package using your application's normal
dependency management process.

Apply any required database migrations:

.. code-block:: bash

   python manage.py migrate

Run Django's system checks:

.. code-block:: bash

   python manage.py check

Verify the support interface and representative
submission workflows after upgrading.

Temporarily disabling submissions
---------------------------------

Live submissions can be disabled without removing
the support interface:

.. code-block:: python

   "SUBMISSION_ENABLED": False,

This enables validation-only mode.

To disable the integration entirely:

.. code-block:: python

   "ENABLED": False,

Disabling the integration does not delete local
submission records or existing Jira requests.

An external request already in progress may still
complete.

Routine maintenance checklist
------------------------------

For most installations, routine maintenance consists of:

* Running submission record cleanup daily.
* Monitoring integration errors.
* Maintaining Jira credentials and permissions.
* Reviewing field mappings after Jira configuration changes.
* Applying package and dependency updates.
* Periodically verifying the complete submission workflow.

No additional infrastructure maintenance is required
beyond the consuming application's existing services.

Related documentation
----------------------

* :doc:`installation`
* :doc:`configuration`
* :doc:`security`
* :doc:`troubleshooting`
* :doc:`changelog`
