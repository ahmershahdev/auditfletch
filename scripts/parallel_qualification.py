"""Run with Django shell in the synthetic Compose qualification project only."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import perf_counter
from uuid import uuid4

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connections
from django.test import Client
from django.urls import reverse

from governance.models import Membership, Record
from governance.workflows import verify_event

if not settings.DEBUG or settings.DATABASES["default"]["HOST"] != "db":
    raise RuntimeError("Use the disposable development Compose stack.")
members = Membership.objects.filter(organization__name="Synthetic performance lab").select_related("user")
participants = [members.filter(role=role).first() for role in ("admin", "owner", "contributor", "auditor", "reviewer")]
if not all(participants):
    raise RuntimeError("Run the synthetic users fixture first.")

def qualify(people):
    organization = people[0].organization
    clients = []
    for person in people:
        client = Client(HTTP_HOST="127.0.0.1:8000")
        client.force_login(person.user)
        clients.append(client)
    barrier = Barrier(len(clients))
    prefix = str(uuid4())[:10]

    def scenario(index):
        close_old_connections()
        member, client = people[index], clients[index]
        try:
            barrier.wait(timeout=30)
            overview = client.get(reverse("dashboard"))
            assert overview.status_code == 200, ("dashboard", overview.status_code)
            if member.role in {"reviewer", "observer"}:
                assert client.get(reverse("record_new", args=["controls"])).status_code == 403
                assert client.get(reverse("audit_export")).status_code == 200
                return member.role
            kind = {
                "admin": "policies", "owner": "controls", "auditor": "audits",
                "contributor": "evidence", "policy": "policies", "risk": "risks",
            }[member.role]
            title = f"{prefix} {index} {kind}"
            data = {"title":title, "description":"Synthetic assessment", "owner":member.user_id}
            if kind == "risks":
                data.update(likelihood=2, impact=3, severity="medium")
            if kind == "evidence":
                data.update(related=request.pk, upload=SimpleUploadedFile("source.txt", title.encode()))
            response = client.post(reverse("record_new", args=[kind]), data)
            assert response.status_code == 302, (kind, response.status_code)
            item = Record.objects.get(title=title, organization=organization)
            assert client.get(reverse("record_detail",args=[item.pk])).status_code == 200
            if kind != "evidence":
                response = client.post(reverse("transition",args=[item.pk]), {
                    "version": item.version,
                    "status": {"controls": "active", "audits": "in_progress", "policies": "review", "risks": "assessed"}[kind],
                })
                assert response.status_code == 302, (kind, response.status_code)
            assert item.event_set.count() == (1 if kind == "evidence" else 2)
            assert all(verify_event(item) for item in item.event_set.all())
            assert client.get(reverse("api_record",args=[item.pk])).status_code == 200
            return member.role
        finally:
            connections.close_all()

    control = Record.objects.filter(organization=organization, kind="controls").first()
    request = Record.objects.create(organization=organization, owner=people[1].user, created_by=people[1].user,
        kind="requests", title=f"Request {prefix}", status="open", related=control)
    started = perf_counter()
    with ThreadPoolExecutor(max_workers=len(clients)) as executor:
        completed = list(executor.map(scenario, range(len(clients))))
    print("Clients", len(completed), "roles", len(set(completed)), "seconds", round(perf_counter()-started,2))


qualify(participants)
covered = {member.role for member in participants}
remaining = [role for role in Membership.Role.values if role not in covered]
extra = [members.filter(role=role).first() for role in remaining]
extra.extend(members.filter(role=m.role).exclude(pk=m.pk).first() for m in participants[:2])
if not all(extra) or len({m.pk for m in participants + extra}) != 10:
    raise RuntimeError("Expected ten distinct synthetic participants covering all roles.")
qualify(participants + extra)
