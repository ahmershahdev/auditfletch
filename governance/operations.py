from datetime import timedelta

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .forms import current_policy
from .inspection import intact
from .models import Decision, EvidenceFile, Membership, Organization, Record, Reminder
from .workflows import DECISIONS, team_event


def decision_error(record, target, actor, policy, note):
    today = timezone.localdate()
    if target in DECISIONS and policy.independent_review and actor.pk in {record.created_by_id, record.owner_id}:
        return "A different reviewer must make this decision."
    if target == "accepted" and record.kind == "risks" and not note:
        return "Document the reason for accepting this risk."
    if target == "approved" and record.kind == "exceptions" and (not record.due_date or record.due_date <= today):
        return "Set a future expiry date before approval."
    if record.kind == "actions" and target == "closed":
        if not record.closure_proof_id and policy.require_proof:
            return "Attach accepted closure evidence before closing this action."
        if record.closure_proof_id and not Record.objects.filter(
            Q(period_start__isnull=True) | Q(period_start__lte=today),
            Q(period_end__isnull=True) | Q(period_end__gte=today),
            pk=record.closure_proof_id, organization=record.organization, status="accepted", kind="evidence",
        ).exists():
            return "Choose accepted evidence in this workspace."
        if record.closure_proof_id and (not hasattr(record.closure_proof, "artifact")
                                        or not intact(record.closure_proof.artifact)):
            return "Closure evidence requires a successful integrity check."
    if record.kind == "audits" and target == "closed" and (record.checklist or record.sample):
        checks = [line.strip() for line in record.checklist.splitlines() if line.strip()]
        if not checks or not record.sample.strip() or any(not line.lower().startswith("[x] ") for line in checks):
            return "Complete the audit checklist and record sample observations before closure."
    if record.kind == "evidence" and target == "accepted" and record.artifact.confidence is not None:
        if record.artifact.confidence < 85 and not note:
            return "Confirm the low-confidence extraction against the original and add a review note."
    return ""


def save_decision(record, actor, target, note):
    expires = None
    if target == "approved" and record.review_days:
        expires = timezone.localdate() + timedelta(days=record.review_days)
    if target == "approved" and record.kind == "exceptions":
        expires = record.due_date
    if target in DECISIONS:
        Decision.objects.create(record=record, version=record.version, actor=actor, action=target, note=note, expires=expires)
    return expires


def maintain(organization_id):
    today = timezone.localdate()
    with transaction.atomic():
        org = Organization.objects.select_for_update().get(pk=organization_id)
        policy = current_policy(org)
        records = Record.objects.filter(organization=org)
        overdue = records.exclude(Record.finished_filter()).filter(due_date__lt=today)
        recurring = records.filter(status="approved", review_days__isnull=False, due_date__lte=today)
        expired = records.filter(kind="exceptions", status="approved", due_date__lte=today)
        reminders = []
        for item in (overdue | recurring | expired).select_related("owner").iterator(chunk_size=100):
            category = "Overdue"
            if item.status == "approved":
                category = "Exception expired" if item.kind == "exceptions" else "Review due"
            reminders.append(Reminder(record=item, recipient=item.owner, due=item.due_date, category=category))
            if len(reminders) == 100:
                Reminder.objects.bulk_create(reminders, ignore_conflicts=True)
                reminders.clear()
        Reminder.objects.bulk_create(reminders, ignore_conflicts=True)
        if policy.retention_days:
            expired_files = expired_artifacts(org, policy.retention_days)
            for item in expired_files.select_related("record").defer("content", "extracted_text")[:100]:
                team_event(org, item.record.created_by, "Retention elapsed", {
                    "record": str(item.record_id), "sha256": item.sha256, "revision": policy.revision,
                })
                EvidenceFile.objects.filter(pk=item.pk).update(
                    scan_state="purged", content=b"", fields={}, extracted_text="", confidence=None, retry_at=None,
                )


def expired_artifacts(org, days):
    cutoff = timezone.now() - timedelta(days=days)
    return EvidenceFile.objects.filter(
        record__organization=org, record__related__status="closed",
        record__related__updated_at__lt=cutoff, record__closures__isnull=True,
    ).exclude(scan_state="purged")


def alerts(member):
    notices = Reminder.objects.filter(
        record__organization=member.organization, record__owner_id=F("recipient_id"),
        record__due_date=F("due"), due__lte=timezone.localdate(),
    )
    if member.role != Membership.Role.ADMIN:
        notices = notices.filter(recipient=member.user)
    return notices.filter(
        Q(record__status="approved", category__in=["Review due", "Exception expired"])
        | (Q(category="Overdue") & ~Record.finished_filter("record__"))
    ).select_related("record", "recipient").order_by("due", "pk")
