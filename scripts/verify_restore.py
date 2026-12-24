"""Verify a development restore with the same signing key as the synthetic source."""
import hashlib
import json
from collections import defaultdict

from django.conf import settings
from governance.forms import current_policy
from governance.models import Event, EvidenceFile, Organization, Record
from governance.operations import expired_artifacts
from governance.workflows import verify_event

if not settings.DEBUG:
    raise RuntimeError("Use a disposable local workspace.")

previous = defaultdict(str)
events = 0
for item in Event.objects.order_by("pk").iterator():
    if not verify_event(item) or (item.signature_version == 2 and item.previous_signature != previous[item.organization_id]):
        raise ValueError("History verification failed")
    previous[item.organization_id] = item.signature
    events += 1
for org in Organization.objects.iterator():
    days = current_policy(org).retention_days
    if days and expired_artifacts(org, days).exists():
        raise ValueError("Restore quarantined: maintenance must finish before reopening.")
files = 0
purged = 0
for item in EvidenceFile.objects.iterator(chunk_size=10):
    if item.scan_state == "purged":
        if item.content or item.extracted_text or item.fields or item.confidence is not None:
            raise ValueError("Restore quarantined: a purged artifact still contains data.")
        purged += 1
        continue
    if hashlib.sha256(bytes(item.content)).hexdigest() != item.sha256:
        raise ValueError("Evidence digest mismatch")
    files += 1
print(json.dumps({"records": Record.objects.count(), "events": events, "artifacts": files, "purged": purged}))
