import json

from django.utils.crypto import salted_hmac, constant_time_compare

from .models import Membership, Record

SECTIONS = {
    "exceptions": ("Exceptions", "Request a temporary waiver and document compensating measures.", "Exception", ["draft", "review", "approved", "rejected", "closed"], {"owner", "risk"}),
    "controls": ("Controls", "Define requirements and track their implementation.", "Control", ["draft", "active", "review", "approved"], {"owner"}),
    "policies": ("Policies", "Keep policy ownership, versions and approvals in one place.", "Policy", ["draft", "review", "approved", "archived"], {"policy"}),
    "risks": ("Risk register", "Evaluate exposure and document mitigation decisions.", "Risk", ["open", "assessed", "mitigating", "mitigated", "accepted"], {"risk"}),
    "requests": ("Evidence requests", "Request supporting material and assign collection deadlines.", "Evidence request", ["open", "submitted", "accepted", "closed"], {"owner", "auditor"}),
    "evidence": ("Evidence", "Collect verifiable artifacts and track reviewer decisions.", "Evidence", ["submitted", "review", "accepted", "rejected"], {"contributor", "owner"}),
    "audits": ("Audits", "Plan scope, document fieldwork and review conclusions.", "Audit", ["planned", "in_progress", "review", "closed"], {"auditor"}),
    "findings": ("Findings", "Record observations, severity and review outcomes.", "Finding", ["open", "review", "approved", "closed"], {"auditor"}),
    "actions": ("Remediation", "Assign corrective work and verify closure.", "Remediation", ["open", "in_progress", "review", "closed"], {"owner", "risk"}),
}
PARENTS = {
    "exceptions": ("controls", "risks", "findings"),
    "controls": (),
    "policies": ("controls",),
    "risks": ("controls",),
    "requests": ("controls",),
    "evidence": ("requests",),
    "audits": (),
    "findings": ("audits",),
    "actions": ("findings", "risks"),
}
REQUIRED_PARENT = {"exceptions", "requests", "evidence", "findings", "actions"}
TRANSITIONS = {
    "exceptions": {"draft": ["review"], "review": ["approved", "rejected"], "approved": ["closed"]},
    "controls": {"draft": ["active"], "active": ["review"], "review": ["active", "approved"], "approved": ["review"]},
    "policies": {"draft": ["review"], "review": ["draft", "approved"], "approved": ["review", "archived"]},
    "risks": {"open": ["assessed"], "assessed": ["mitigating", "accepted"], "mitigating": ["mitigated", "assessed"], "mitigated": ["assessed"], "accepted": ["assessed"]},
    "requests": {"open": ["submitted"], "submitted": ["open", "accepted"], "accepted": ["closed"]},
    "evidence": {"submitted": ["review"], "review": ["accepted", "rejected"], "rejected": ["review"]},
    "audits": {"planned": ["in_progress"], "in_progress": ["review"], "review": ["in_progress", "closed"]},
    "findings": {"open": ["review"], "review": ["open", "approved"], "approved": ["closed"]},
    "actions": {"open": ["in_progress"], "in_progress": ["review"], "review": ["in_progress", "closed"]},
}
DECISIONS = {"approved", "accepted", "rejected", "closed", "archived", "mitigated"}
REVIEW_STATES = {"review", "assessed", "mitigating", "submitted", "accepted", "approved", "mitigated", "rejected"}


def can_create(member, kind):
    return member.role == Membership.Role.ADMIN or member.role in SECTIONS[kind][4]


def can_edit(member, record):
    if record.status in DECISIONS:
        return False
    return member.role == Membership.Role.ADMIN or (
        can_create(member, record.kind) and member.user_id in {record.owner_id, record.created_by_id}
    )


def available_transitions(member, record):
    transitions = TRANSITIONS[record.kind].get(record.status, [])
    if member.role == Membership.Role.ADMIN:
        return transitions
    if member.role == Membership.Role.REVIEWER and record.status in REVIEW_STATES and member.user_id != record.created_by_id:
        return transitions
    if (record.kind == "policies" and record.status == "approved"
            and member.role == Membership.Role.POLICY and member.user_id == record.owner_id):
        return ["review"]
    if can_edit(member, record):
        return [status for status in transitions if status not in DECISIONS]
    return []


def snapshot(record):
    return {
        "kind": record.kind, "title": record.title, "description": record.description,
        "reference": record.reference, "framework": record.framework,
        "department": record.department, "status": record.status, "severity": record.severity,
        "likelihood": record.likelihood, "impact": record.impact,
        "period_start": str(record.period_start or ""), "period_end": str(record.period_end or ""),
        "review_days": record.review_days, "closure_proof": str(record.closure_proof_id or ""),
        "checklist": record.checklist, "sample": record.sample,
        "owner": record.owner_id, "related": str(record.related_id or ""),
        "due_date": str(record.due_date or ""), "version": record.version,
    }


def record_event(record, actor, action):
    from .models import Event
    data = snapshot(record)
    if record.kind == Record.Kind.EVIDENCE and hasattr(record, "artifact"):
        data["sha256"] = record.artifact.sha256
    event = Event(organization=record.organization, record=record, actor=actor, action=action, snapshot=data)
    sign_event(event)


def team_event(organization, actor, action, data):
    from .models import Event
    event = Event(organization=organization, actor=actor, action=action, snapshot=data)
    sign_event(event)


def sign_event(event):
    from .models import Event
    previous = Event.objects.filter(organization_id=event.organization_id).order_by("-id").values_list("signature", flat=True).first()
    event.previous_signature = previous or ""
    event.signature = event_signature(event)
    event.save()


def event_signature(event):
    data = {
        "organization": event.organization_id, "record": str(event.record_id),
        "actor": event.actor_id, "action": event.action, "snapshot": event.snapshot,
    }
    if event.signature_version == 2:
        data.update(timestamp=event.timestamp.isoformat(), previous_signature=event.previous_signature)
    payload = json.dumps(data, sort_keys=True, separators=(",", ":"))
    return salted_hmac(f"auditfletch.event.v{event.signature_version}", payload, algorithm="sha256").hexdigest()


def verify_event(event):
    return constant_time_compare(event.signature, event_signature(event))
