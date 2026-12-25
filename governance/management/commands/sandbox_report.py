"""Locally deliver and replay one versioned report for a disposable sandbox."""

import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.core import signing
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from governance.forms import current_policy
from governance.models import Event, Organization, Record
from governance.rules import checks_v1, checks_v2, facts, inputs
from governance.workflows import verify_event


SALT = "workspace.report.sandbox.v1"


def history_anchor(org, stop=None):
    events = Event.objects.filter(organization=org).order_by("pk")
    if stop is not None:
        events = events.filter(pk__lte=stop)
    head = {"id": 0, "signature": ""}
    for event in events.iterator():
        if not verify_event(event) or (event.signature_version == 2 and event.previous_signature != head["signature"]):
            raise CommandError("History verification failed.")
        head = {"id": event.pk, "signature": event.signature}
    return head


def summarize(report):
    # Reproduce receipts captured before exceptions were excluded on rejection.
    check = checks_v1 if report["schema"] == 1 else checks_v2
    totals = Counter()
    for group in report["groups"]:
        for title, matched in check(group["input"], report["date"], report["threshold"]).items():
            totals[title] += group["count"] * matched
    return dict(totals)


def capture(org):
    policy = current_policy(org)
    today = timezone.localdate()
    records = Record.objects.filter(organization=org).order_by("pk")
    grouped = Counter(
        json.dumps(facts(record), sort_keys=True) for record in inputs(records, today)
    )
    report = {
        "schema": 2, "organization": org.pk, "date": today.isoformat(),
        "revision": policy.revision, "threshold": policy.risk_threshold,
        "history": history_anchor(org),
        "groups": [{"input": json.loads(key), "count": grouped[key]} for key in sorted(grouped)],
    }
    report["results"] = summarize(report)
    return report


def receive(org, filename):
    try:
        envelope = json.loads(filename.read_bytes())
        report = signing.loads(envelope["receipt"], salt=SALT)
    except (signing.BadSignature, KeyError, TypeError, ValueError) as exc:
        raise CommandError("Unreadable or unauthenticated report.") from exc
    if report["schema"] not in (1, 2) or report["organization"] != org.pk:
        raise CommandError("Wrong workspace or unsupported report format.")
    anchor = report["history"]
    if history_anchor(org, anchor["id"]) != anchor:
        raise CommandError("The journal is missing part of the saved history.")
    if summarize(report) != report["results"] or envelope["results"] != report["results"]:
        raise CommandError("The delivered totals do not match the recorded rules.")
    return report


class Command(BaseCommand):
    help = "Deliver a local report to a project-owned sandbox or verify an existing delivery."

    def add_arguments(self, parser):
        parser.add_argument("organization", type=int)
        parser.add_argument("file", type=Path)
        parser.add_argument("--verify", action="store_true")

    def handle(self, organization, file, verify, **options):
        try:
            with transaction.atomic():
                org = Organization.objects.select_for_update().get(pk=organization)
                if verify:
                    report = receive(org, file)
                else:
                    report = capture(org)
                    envelope = {"results": report["results"], "receipt": signing.dumps(report, salt=SALT)}
                    # Publish only a complete receipt. A retry cannot overwrite an earlier checkpoint.
                    with NamedTemporaryFile(dir=file.parent, delete=False) as pending:
                        pending.write(json.dumps(envelope, sort_keys=True).encode())
                    try:
                        os.link(pending.name, file)
                    finally:
                        Path(pending.name).unlink()
                    receive(org, file)
            self.stdout.write(json.dumps({
                "revision": report["revision"], "results": report["results"],
                "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
            }, sort_keys=True))
        except (OSError, Organization.DoesNotExist) as exc:
            raise CommandError("Check the workspace ID and use a private folder with a unique output filename.") from exc
