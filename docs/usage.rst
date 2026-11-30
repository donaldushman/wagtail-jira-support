Usage
=====

This guide describes how to submit support requests using
the Wagtail support interface.

The integration allows authorized Wagtail users to submit
requests directly to their organization's Jira Service
Management service desks without leaving their website.

Accessing the support interface
-------------------------------

There are two ways to access the support interface.

Wagtail administration
~~~~~~~~~~~~~~~~~~~~~~

From the Wagtail administration interface:

#. Open the Help menu.
#. Select **Request support**.
#. Select the appropriate service desk and request type.

The support menu label may differ depending on how your
organization has configured the integration.

This method is useful for general support requests,
administrative problems, and functionality enhancements
that are not associated with a specific website page.

Wagtail userbar
~~~~~~~~~~~~~~~

When viewing a website page while logged into Wagtail,
the Wagtail userbar may include a **Report a problem**
action.

Selecting this action opens the support interface and
automatically captures the originating page URL.

Depending on the website's configuration, additional
diagnostic information may also be collected.

This method is particularly useful when reporting problems
with a specific page, application feature, or integration.

The userbar action is available only when enabled by the
website administrator and when the website renders the
Wagtail userbar.

Selecting a request type
------------------------

The support landing page displays the available service
desks and their associated request types.

Each request type may include:

* A descriptive title.
* A description of its intended purpose.
* An icon identifying the type of request.

The available service desks and request types are determined
by the website's configuration.

Select the request type that most closely describes the
assistance you need.

Completing a support request
----------------------------

The support request form provides a consistent interface
for submitting requests.

Summary
~~~~~~~

Provide a short, descriptive title for your request.

For example:

* Event registration link is not working.
* Unable to access the reporting dashboard.
* Add a filter to the contractor search.

The summary is required and may contain up to 255 characters.

Description
~~~~~~~~~~~

Provide sufficient information for the support team to
understand and investigate your request.

When reporting a problem, consider including:

* What you were attempting to accomplish.
* What you expected to happen.
* What actually happened.
* Steps to reproduce the problem.
* Relevant error messages.

When requesting an enhancement, describe the desired
functionality and why it would be useful.

The description is required.

Billing code
~~~~~~~~~~~~

Depending on the selected request type and website
configuration, an optional billing code field may be
available.

Enter a billing code when applicable to your request.

Requester information
---------------------

The support form displays the name and email address
associated with your authenticated website account.

This information is used to identify your corresponding
Jira account.

You do not need to enter your Jira credentials or
authenticate separately with Jira when submitting a
support request through Wagtail.

Requests are submitted on your behalf rather than under
the identity of the integration account.

Diagnostic information
----------------------

The integration automatically includes available
application context with your support request.

This may include:

* Application or website name.
* Application environment.
* Originating page URL.
* Wagtail page information.
* External application record identifiers.
* Other application-specific diagnostic information.

The available information depends on the website's
configuration and the location from which the support
interface was opened.

Expand the diagnostic information section of the form
to review the information that will accompany your request.

Providing this information automatically helps the support
team investigate problems without requiring you to locate
technical identifiers or reproduce application details.

.. note::

   Diagnostic information is supplemental to your request
   description. You should still explain the problem or
   assistance you need.

Submitting a request
--------------------

After completing the form, select the submission button.

If the request is successfully created in Jira, a
confirmation page displays information about the submitted
request, including:

* Jira issue key.
* Service desk.
* Request type.
* Application name.
* A link to the Jira customer portal, when available.

Keep the issue key for future reference.

Viewing and updating requests
-----------------------------

Use the customer portal link on the confirmation page
to view your request in Jira.

Depending on your organization's Jira configuration,
you may be able to:

* Review the current request status.
* Provide additional information.
* Respond to questions from the support team.
* Upload attachments.
* Review previous communications.

You may need to authenticate with Jira to access the
customer portal.

The Wagtail integration does not provide its own request
history, commenting, or attachment management interface.

Jira remains responsible for managing submitted requests.

Submission errors
-----------------

If a request cannot be submitted, the support interface
displays an appropriate error message.

Where possible, the information entered into the form
is preserved so that you can correct the problem.

Common causes include:

* Missing required information.
* An unavailable Jira account.
* Insufficient Jira permissions.
* Temporary communication problems with Jira.
* Incorrect integration configuration.

If the problem persists, contact your website administrator
or support team using an alternative support channel.

Uncertain submission outcomes
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

In some circumstances, the integration may be unable to
determine whether Jira successfully created a request.

For example, communication with Jira may be interrupted
after the request has been transmitted.

If the interface indicates that a request may have been
created but its outcome could not be confirmed, check the
Jira customer portal before submitting another request.

.. warning::

   Do not immediately create another support request when
   the outcome of a previous submission is uncertain.
   Doing so may result in duplicate requests.

Validation-only mode
--------------------

Website administrators may configure the integration to
operate in validation-only mode.

In this mode, support requests are prepared and validated
without creating actual Jira tickets.

This mode is intended for configuration and testing rather
than normal production use.

Frequently asked questions
--------------------------

Do I need a separate Jira login to submit a request?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

No. The integration uses your authenticated website
identity to identify your Jira account.

However, an appropriate Jira account must already exist,
and you may need to log into Jira to view or update the
submitted request.

Can I submit a request for a different user?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

No. Requests are submitted on behalf of the authenticated
website user.

Can I attach files to a request?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The Wagtail support form does not currently support file
attachments.

After submitting a request, you may be able to add
attachments through the Jira customer portal.

Who receives my request?
~~~~~~~~~~~~~~~~~~~~~~~~

Requests are routed according to your organization's
Jira Service Management configuration.

Depending on the selected service desk and request type,
requests may be handled by internal staff, external
consultants, or other designated support teams.

Will I receive an email confirmation?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Email notifications are managed by Jira and depend on
your organization's notification configuration.

The Wagtail integration does not send independent
confirmation emails.

Can I view all my previous requests in Wagtail?
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

No. Use the Jira customer portal to review your existing
support requests.

Related documentation
---------------------

* :doc:`configuration`
* :doc:`context_providers`
* :doc:`troubleshooting`
