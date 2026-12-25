"""Versioned report decisions. Replay receives the same facts as the live report."""

from django.db.models import Exists, OuterRef, Q
from django.utils import timezone

from .inspection import readable_states
from .models import Record


def inputs(records, today):
    accepted = records.filter(
        Q(period_end__isnull=True) | Q(period_end__gte=today),
        Q(period_start__isnull=True) | Q(period_start__lte=today),
        artifact__scan_state__in=readable_states(),
        kind=Record.Kind.EVIDENCE, status="accepted",
        related__kind=Record.Kind.REQUEST, related__related_id=OuterRef("pk"),
    )
    return records.annotate(covered=Exists(accepted)).only(
        "id", "title", "kind", "status", "due_date", "review_days", "period_end", "likelihood", "impact",
    ).iterator(chunk_size=500)


def facts(record):
    return {
        "kind": record.kind, "status": record.status, "recurring": record.review_days is not None,
        "due": str(record.due_date or ""), "ends": str(record.period_end or ""),
        "score": record.likelihood * record.impact, "covered": record.covered,
    }


def checks_v1(fact, date, threshold):
    # Dates in the archive are ISO local dates. Missing dates never count as expired.
    kind, status = fact["kind"], fact["status"]
    due, ends = fact["due"], fact["ends"]
    return {
        "Scheduled reviews": status == "approved" and fact["recurring"] and "" < due <= date,
        "Expired exceptions": kind == "exceptions" and status == "approved" and "" < due <= date,
        "Expired evidence": kind == "evidence" and status == "accepted" and "" < ends < date,
        "Controls without accepted evidence": (
            kind == "controls" and status in ("active", "approved") and not fact["covered"]
        ),
        "Overdue work": (
            status not in ("approved", "accepted", "closed", "mitigated", "archived") and "" < due < date
        ),
        "High exposure": kind == "risks" and status not in ("mitigated", "accepted") and fact["score"] >= threshold,
    }


def checks_v2(fact, date, threshold):
    checks = checks_v1(fact, date, threshold)
    checks["Overdue work"] = not Record.is_finished(fact["kind"], fact["status"]) and "" < fact["due"] < date
    return checks


def describe(threshold):
    return {
        "Scheduled reviews": "Approved records due for another review.",
        "Expired exceptions": "Approved waivers past their expiry date.",
        "Expired evidence": "Accepted artifacts past the end of their coverage period.",
        "Controls without accepted evidence": "Active or approved controls without accepted evidence through a linked request.",
        "Overdue work": "Unresolved records past their assigned due date.",
        "High exposure": f"Open risks with likelihood × impact of {threshold} or higher.",
    }


def evaluate(records, threshold=15):
    today = timezone.localdate()
    checks = {
        key: {"title": key, "description": description, "count": 0, "records": []}
        for key, description in describe(threshold).items()
    }
    day = today.isoformat()
    for record in inputs(records, today):
        for key, matched in checks_v2(facts(record), day, threshold).items():
            if matched:
                checks[key]["count"] += 1
                if len(checks[key]["records"]) < 10:
                    checks[key]["records"].append(record)
    return list(checks.values())
