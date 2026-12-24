from django.core.management.base import BaseCommand

from governance.models import Organization
from governance.operations import maintain


class Command(BaseCommand):
    help = "Refresh overdue reminders and apply configured retention periods."

    def handle(self, **options):
        for pk in Organization.objects.values_list("pk", flat=True).iterator():
            maintain(pk)
