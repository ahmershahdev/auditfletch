import hashlib
import json
import os
from datetime import timedelta
from http.client import HTTPConnection, HTTPException
from pathlib import PurePath
from urllib.parse import urlsplit

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import EvidenceFile, Organization
from .workflows import team_event


def readable_states():
    return ["clean", "local"] if settings.EVIDENCE_MODE == "local" else ["clean"]


def intact(artifact):
    return artifact.scan_state in readable_states() and hashlib.sha256(bytes(artifact.content)).hexdigest() == artifact.sha256


def inspect_content(artifact):
    endpoint = urlsplit(os.environ["PROCESSOR_URL"])
    client = HTTPConnection(endpoint.hostname, endpoint.port, timeout=23)
    try:
        client.request("POST", endpoint.path, bytes(artifact.content), headers={
            "X-Inspection-Key": os.environ["INSPECTION_KEY"],
            "X-Extension": PurePath(artifact.filename).suffix.lower(),
        })
        response = client.getresponse()
        if response.status != 200:
            raise OSError
        result = json.loads(response.read(8 * 1024 * 1024))
        if not isinstance(result, dict):
            raise ValueError
        if result["state"] in {"blocked", "invalid"}:
            return {"scan_state": result["state"]}
        if (result["state"] != "clean" or not isinstance(result["text"], str)
                or not 0 < len(result["text"]) <= 1048576 or not isinstance(result["fields"], dict)
                or type(result["confidence"]) is not int or not 0 <= result["confidence"] <= 100
                or len(result["fields"]) > 40
                or any(not key or len(key) > 80 or type(value) not in (int, str) or len(str(value)) > 240
                       for key, value in result["fields"].items())
                or "\\u0000" in json.dumps(result)):
            raise ValueError
        return {"scan_state": "clean", "extracted_text": result["text"],
                "confidence": result["confidence"], "fields": result["fields"]}
    finally:
        client.close()


def process_one(pk):
    now = timezone.now()
    # Lease without holding a database lock during the external inspection.
    lease = now + timedelta(minutes=2)
    if not pending_files().filter(pk=pk).update(scan_state="scanning", retry_at=lease, extracted_text="", fields={}):
        return
    artifact = EvidenceFile.objects.select_related("record").get(pk=pk)
    attempt = min(artifact.attempts + 1, 5)
    try:
        if hashlib.sha256(bytes(artifact.content)).hexdigest() != artifact.sha256:
            result = {"scan_state": "invalid"}
        else:
            result = inspect_content(artifact)
    except (HTTPException, OSError, ValueError, KeyError, TypeError, RecursionError):
        result = {"scan_state": "failed" if attempt >= 5 else "retry"}
    retry = now + timedelta(minutes=2 ** attempt) if result["scan_state"] == "retry" else None
    record = artifact.record
    with transaction.atomic():
        org = Organization.objects.select_for_update().get(pk=record.organization_id)
        saved = EvidenceFile.objects.filter(pk=pk, scan_state="scanning", retry_at=lease, sha256=artifact.sha256).update(
            attempts=attempt, retry_at=retry, **result,
        )
        if saved:
            team_event(org, record.created_by, "Evidence scan", {
                "record": str(record.pk), "state": result["scan_state"], "sha256": artifact.sha256,
                "attempt": attempt, "confidence": result.get("confidence"),
            })


def pending_files():
    return EvidenceFile.objects.filter(scan_state__in=["queued", "retry", "scanning", "legacy", "local"] if settings.EVIDENCE_MODE == "isolated" else ["queued", "retry", "scanning", "legacy"]).filter(
        Q(retry_at__isnull=True) | Q(retry_at__lte=timezone.now()),
    ).order_by("pk")
