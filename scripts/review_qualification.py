"""Compare workspace views for all synthetic roles inside the disposable Compose project."""
import csv
from datetime import timedelta
from io import StringIO
from uuid import uuid4

from django.conf import settings
from django.db import transaction
from django.test import Client
from django.test.utils import setup_test_environment
from django.urls import reverse
from django.utils import timezone

from governance.models import Decision, Membership, Record, WorkspacePolicy
from governance.workflows import SECTIONS

if not settings.DEBUG or settings.DATABASES["default"]["HOST"] != "db":
    raise RuntimeError("Run only in the disposable development Compose project.")

members = Membership.objects.filter(organization__name="Synthetic performance lab").select_related("user")
people = {role: members.filter(role=role).first() for role in Membership.Role.values}
if not all(people.values()):
    raise RuntimeError("Run qualification_users.py first.")
setup_test_environment()


def client_for(role):
    client = Client(HTTP_HOST="127.0.0.1:8000")
    client.force_login(people[role].user)
    return client


def verify_registers():
    for role, member in people.items():
        client = client_for(role)
        records = Record.objects.filter(organization=member.organization)
        for kind, section in SECTIONS.items():
            response = client.get(reverse("record_list", args=[kind]))
            assert response.status_code == 200, (role, kind)
            allowed = role == "admin" or role in section[4]
            assert response.context["can_create"] == allowed, (role, kind)
            form = client.get(reverse("record_new", args=[kind]))
            assert form.status_code == (200 if allowed else 403), (role, kind, form.status_code)

        for template in ("register", "coverage", "remediation"):
            expected = records
            if template == "coverage":
                expected = expected.filter(kind="controls")
            if template == "remediation":
                expected = expected.filter(kind__in=["findings", "actions"]).exclude(status="closed")
            if role not in {"admin", "reviewer", "auditor", "observer"}:
                expected = expected.filter(owner=member.user)
            result = client.get(reverse("export"), {"template": template})
            rows = list(csv.reader(StringIO(result.content.decode("utf-8-sig"))))[1:]
            assert sorted(row[2] for row in rows) == sorted(expected.values_list("title", flat=True)), (role, template)
        assert client.get(reverse("api_records")).json()["total"] == records.count()


def verify_policy():
    author = client_for("policy")
    reviewer = client_for("reviewer")
    org = people["policy"].organization
    WorkspacePolicy.objects.create(organization=org, revision=1, independent_review=True)
    title = f"Quarterly evidence policy {uuid4()}"
    created = author.post(reverse("record_new", args=["policies"]), {
        "title": title, "review_days": 30, "owner": people["policy"].user_id,
    })
    assert created.status_code == 302
    item = Record.objects.get(organization=org, title=title)
    change = reverse("transition", args=[item.pk])
    for cycle in (1, 2):
        assert author.post(change, {"status": "review", "version": item.version}).status_code == 302
        item.refresh_from_db()
        approval = {"status": "approved", "version": item.version}
        assert author.post(change, approval).status_code == 403
        assert reviewer.post(change, approval).status_code == 302
        item.refresh_from_db()
        assert item.due_date == timezone.localdate() + timedelta(days=30)
        for _ in range(2):
            assert author.post(reverse("attest", args=[item.pk]), {"version": item.version}).status_code == 302
        assert Decision.objects.filter(record=item, action="attested").count() == cycle
    assert list(Decision.objects.filter(record=item, action="approved").order_by("version").values_list(
        "version", flat=True)) == [3, 5]


with transaction.atomic():
    verify_registers()
    print("Register checks", len(people) * len(SECTIONS), "CSV comparisons", 3 * len(people), flush=True)
    verify_policy()
    print("Two independent synthetic approvals and two distinct attestations passed", flush=True)
    transaction.set_rollback(True)
