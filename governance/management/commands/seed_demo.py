import hashlib
import os
import secrets
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from governance.models import EvidenceFile, Membership, Organization, Record
from governance.workflows import record_event


class Command(BaseCommand):
    help = "Create a local synthetic workspace for exploring Auditfletch."

    def add_arguments(self, parser):
        parser.add_argument("--email", default="demo@auditfletch.example")

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo data is available only in local development.")
        User = get_user_model()
        email = options["email"].strip().lower()
        if User.objects.filter(username=email).exists():
            self.stdout.write("This demo account already exists.")
            return
        password = os.getenv("AUDITFLETCH_DEMO_PASSWORD") or secrets.token_urlsafe(24)
        today = timezone.localdate()
        with transaction.atomic():
            organization = Organization.objects.create(name="Northstar Advisory · Demo")
            user = User.objects.create_user(username=email, email=email, password=password)
            Membership.objects.create(user=user, organization=organization, role=Membership.Role.ADMIN)

            def add(kind, title, status, reference="", related=None, offset=None, **extra):
                record = Record.objects.create(
                    organization=organization, kind=kind, title=title, status=status,
                    reference=reference, related=related, owner=user, created_by=user,
                    due_date=today + timedelta(days=offset) if offset is not None else None,
                    **extra,
                )
                return record

            access = add("controls", "Quarterly access governance", "approved", "AC-01",
                         framework="ISO 27001", department="Information Security",
                         description="Review account permissions quarterly and retain evidence of review.")
            add("controls", "Business continuity testing", "review", "BC-04", offset=8,
                framework="ISO 27001", department="Operations")
            add("controls", "Vendor onboarding review", "active", "VR-02", offset=14,
                framework="Internal", department="Procurement")
            add("controls", "Incident management process", "approved", "IR-03", framework="Internal")
            add("policies", "Information security policy", "approved", "POL-01", related=access)
            add("policies", "Data retention policy", "review", "POL-02", offset=5)
            risk = add("risks", "Excessive privileged access", "mitigating", "R-08", related=access,
                       likelihood=4, impact=5, severity="high", offset=-2)
            add("risks", "Third-party dependency exposure", "assessed", "R-12", severity="medium",
                likelihood=3, impact=4, offset=10)
            request = add("requests", "December access review evidence", "submitted", "ER-21",
                          related=access, offset=4)
            evidence = add("evidence", "Access review log · December", "review", "EV-31", related=request)
            content = b"account,reviewed,access\nsynthetic-admin,true,restricted\nsynthetic-reader,true,read-only\n"
            EvidenceFile.objects.create(record=evidence, scan_state="local" if settings.EVIDENCE_MODE == "local" else "queued", filename="synthetic-access-review.csv",
                                        content=content, sha256=hashlib.sha256(content).hexdigest(),
                                        size=len(content), extracted_text=content.decode())
            audit = add("audits", "Internal governance review", "in_progress", "AUD-02", offset=12,
                        framework="ISO 27001", department="Governance")
            finding = add("findings", "Access review documentation gap", "review", "F-11",
                          related=audit, severity="medium", offset=6)
            add("actions", "Document approval and owner assignment", "in_progress", "RA-07",
                related=finding, severity="medium", offset=-4)
            add("actions", "Review privileged identities", "open", "RA-10", related=risk,
                severity="high", offset=9)
            for record in Record.objects.filter(organization=organization):
                record_event(record, user, "Created synthetic demo record")
        output_path = Path(settings.BASE_DIR) / "runtime" / "demo-account.txt"
        output_path.write_text(f"Email: {email}\nPassword: {password}\n", encoding="utf-8")
        try:
            output_path.chmod(0o600)
        except OSError:
            pass
        self.stdout.write(self.style.SUCCESS(f"Demo workspace created. Local credentials: {output_path}"))
