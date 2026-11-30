from datetime import timedelta

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from wagtail_jira_support.conf import get_settings
from wagtail_jira_support.models import SupportSubmission


class Command(BaseCommand):
    help = "Remove expired Jira support submissions beyond the retention period."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        retention_days = get_settings()["SUBMISSION_RETENTION_DAYS"]

        if type(retention_days) is not int or retention_days <= 0:
            raise CommandError("SUBMISSION_RETENTION_DAYS must be a positive integer.")

        cutoff = timezone.now() - timedelta(days=retention_days)

        submissions = SupportSubmission.objects.filter(
            updated_at__lt=cutoff,
            expires_at__lt=cutoff,
        )

        if options["dry_run"]:
            self.stdout.write(
                f"Dry run: {submissions.count()} support submission "
                "record(s) eligible for deletion."
            )
            return

        _, counts = submissions.delete()
        count = counts.get(SupportSubmission._meta.label, 0)

        self.stdout.write(
            self.style.SUCCESS(f"Deleted {count} support submission record(s).")
        )
