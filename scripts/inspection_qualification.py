"""Run inside the isolated worker with the processor and scanner online."""
import hashlib
import json
import os
import time
import tracemalloc
from pathlib import Path

from django.conf import settings

from auditfletch.jobs import dispatch
from governance.models import EvidenceFile, Membership, Organization, Record
from django.db import transaction
from django.db.models import Count
from governance.workflows import record_event


def extended_samples():
    for text in ("Quarterly review", "Quarterly review\r\nInternal", "Caf\u00e9 access",
                 "\ufeffRetention confirmation", "Approval: 0012", "Multiple lines\nReview pending"):
        yield "review.txt", text.encode(), text.lstrip("\ufeff")
    for text in ("Account,Review\na,ok", 'Team,Scope\r\n"A,B",Q2',
                 'Key,Review\nx,"Row 1\nRow 2"', "Key,Review\nA,ok\nB,ok"):
        yield "review.csv", text.encode(), text.split(",")[0]
    for key in ("sample", "owner", "threshold", "approved", "reviewed", "reference"):
        yield "review.json", json.dumps({key: "QA-" + key}).encode(), key
    for extension in ("png", "jpg"):
        image = Path(f"/app/runtime/verification.{extension}").read_bytes()
        yield f"review.{extension}", image, "REVIEW"


if not settings.DEBUG or settings.EVIDENCE_MODE != "isolated":
    raise RuntimeError("Use a disposable Docker development project.")
member = Membership.objects.get(user__username="qa-browser@auditfletch.example")
org = member.organization
actor = member.user
request = Record.objects.create(organization=org, kind="requests", status="open", owner=actor, created_by=actor,
                                title="Synthetic extraction batch")
def log_upload(item, action):
    with transaction.atomic():
        Organization.objects.select_for_update().get(pk=org.pk)
        record_event(item, actor, action)


log_upload(request, "Created batch request")
batch = int(os.environ.get("SAMPLE_COUNT", "50"))
if not 4 <= batch <= 2000:
    raise RuntimeError("Use 4 to 2000 synthetic records.")
extras = list(extended_samples()) if os.getenv("EXTENDED_CORPUS") == "1" else []
if batch < 4 + len(extras):
    raise RuntimeError("Use at least 22 records for the extended corpus.")
files = []
sample = Path("/app/runtime/verification.png").read_bytes()
start = time.monotonic()
tracemalloc.start()
for i in range(batch):
    record = Record.objects.create(organization=org, kind="evidence", title=f"Synthetic receipt {i}",
        related=request, status="submitted", created_by=actor, owner=actor)
    name, data = "observation.txt", f"Observation: {i}".encode()
    if i == 0:
        name, data = "verification.png", sample
    if i == 1:
        name, data = "input.json", b"synthetic malformed document"
    if i == 2:
        name, data = "input.csv", b"Reference,Check\nA,Done"
    if i == 3:
        name, data = "input.json", b'{"sample":"yes"}'
    if 4 <= i < 4 + len(extras):
        name, data, _ = extras[i - 4]
    artifact = EvidenceFile.objects.create(record=record, filename=name, content=data, sha256=hashlib.sha256(data).hexdigest(),
        size=len(data), scan_state="queued", extracted_text="")
    log_upload(record, "Uploaded synthetic file")
    files.append(artifact.pk)

collection = EvidenceFile.objects.filter(pk__in=files)
dispatch.delay()
deadline = start + max(150, batch)
while collection.filter(scan_state__in=["queued", "retry", "scanning"]).exists():
    if time.monotonic() >= deadline:
        counts = list(collection.values("scan_state").annotate(total=Count("pk")))
        raise TimeoutError(f"Inspection deadline elapsed for {batch} files: {counts}")
    time.sleep(2)
duration = time.monotonic() - start
print("Documents", batch)
print("Elapsed", round(duration, 2), "seconds. Items/s", round(len(files)/duration, 3),
      "Producer peak", tracemalloc.get_traced_memory()[1])
print("States", {state: collection.filter(scan_state=state).count() for state in
                 ("clean", "invalid", "retry", "scanning", "queued", "blocked", "failed")})
ocr = collection.get(pk=files[0])
print("OCR confidence", ocr.confidence, "match", "REVIEW" in ocr.extracted_text.upper())
assert collection.get(pk=files[1]).scan_state == "invalid"
assert collection.get(pk=files[2]).fields["Rows"] == 1
assert collection.get(pk=files[3]).fields["sample"] == "yes"
assert "REVIEW" in ocr.extracted_text.upper()
assert collection.filter(scan_state="clean").count() == len(files) - 1
for key, (filename, _, expected) in zip(files[4:4 + len(extras)], extras, strict=True):
    item = collection.get(pk=key)
    assert expected.upper() in item.extracted_text.upper(), filename
    assert item.sha256 == hashlib.sha256(bytes(item.content)).hexdigest(), filename
if extras:
    print("Additional text and digest checks passed", len(extras))
