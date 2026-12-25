import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Organization(models.Model):
    name = models.CharField(max_length=120)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Membership(models.Model):
    class Role(models.TextChoices):
        ADMIN = "admin", "Administrator"
        OWNER = "owner", "Control owner"
        POLICY = "policy", "Policy manager"
        CONTRIBUTOR = "contributor", "Evidence contributor"
        AUDITOR = "auditor", "Auditor"
        OBSERVER = "observer", "Read-only auditor"
        REVIEWER = "reviewer", "Reviewer"
        RISK = "risk", "Risk manager"

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=Role)
    access_revision = models.PositiveIntegerField(default=1)


class Record(models.Model):
    class Kind(models.TextChoices):
        CONTROL = "controls", "Control"
        POLICY = "policies", "Policy"
        RISK = "risks", "Risk"
        REQUEST = "requests", "Evidence request"
        EVIDENCE = "evidence", "Evidence"
        AUDIT = "audits", "Audit"
        FINDING = "findings", "Finding"
        ACTION = "actions", "Remediation"
        EXCEPTION = "exceptions", "Exception"

    class Severity(models.TextChoices):
        LOW = "low", "Low"
        MEDIUM = "medium", "Medium"
        HIGH = "high", "High"
        CRITICAL = "critical", "Critical"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    kind = models.CharField(max_length=20, choices=Kind)
    title = models.CharField(max_length=180)
    description = models.TextField(blank=True, max_length=12000)
    reference = models.CharField(max_length=60, blank=True)
    framework = models.CharField(max_length=80, blank=True)
    department = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=24, default="open")
    severity = models.CharField(max_length=12, choices=Severity, default=Severity.MEDIUM)
    likelihood = models.PositiveSmallIntegerField(default=3)
    impact = models.PositiveSmallIntegerField(default=3)
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="assigned_records")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_records")
    related = models.ForeignKey("self", on_delete=models.PROTECT, null=True, blank=True, related_name="children")
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    review_days = models.PositiveSmallIntegerField(null=True, blank=True)
    checklist = models.TextField(max_length=2000, blank=True)
    sample = models.TextField(max_length=2000, blank=True)
    closure_proof = models.ForeignKey("self", on_delete=models.PROTECT, related_name="closures", null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "-pk"]
        indexes = [
            models.Index(fields=["organization", "kind", "status"]),
            models.Index(fields=["organization", "due_date"]),
        ]
        constraints = [
            models.CheckConstraint(condition=models.Q(likelihood__gte=1, likelihood__lte=5), name="valid_likelihood"),
            models.CheckConstraint(condition=models.Q(impact__gte=1, impact__lte=5), name="valid_impact"),
        ]

    @property
    def risk_score(self):
        return self.likelihood * self.impact

    # Rejected evidence can return to review. A rejected exception ends its workflow.
    FINISHED_STATUSES = ("approved", "accepted", "closed", "mitigated", "archived", "complete")

    @classmethod
    def finished_filter(cls, prefix=""):
        return models.Q(**{f"{prefix}status__in": cls.FINISHED_STATUSES}) | models.Q(
            **{f"{prefix}kind": "exceptions", f"{prefix}status": "rejected"}
        )

    @classmethod
    def is_finished(cls, kind, status):
        return status in cls.FINISHED_STATUSES or (kind == "exceptions" and status == "rejected")

    @property
    def overdue(self):
        return bool(self.due_date and self.due_date < timezone.localdate() and not self.is_finished(self.kind, self.status))

    @property
    def status_label(self):
        return self.status.replace("_", " ").capitalize()

    def __str__(self):
        return self.title


class EvidenceFile(models.Model):
    record = models.OneToOneField(Record, on_delete=models.PROTECT, related_name="artifact")
    filename = models.CharField(max_length=180)
    content = models.BinaryField()
    sha256 = models.CharField(max_length=64)
    size = models.PositiveIntegerField()
    scan_state = models.CharField(max_length=16, default="legacy", db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    retry_at = models.DateTimeField(null=True, blank=True)
    confidence = models.PositiveSmallIntegerField(null=True)
    fields = models.JSONField(default=dict)
    extracted_text = models.TextField(max_length=1024 * 1024)
    created_at = models.DateTimeField(auto_now_add=True)


class Event(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    record = models.ForeignKey(Record, on_delete=models.PROTECT, null=True, blank=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    action = models.CharField(max_length=80)
    snapshot = models.JSONField(default=dict)
    signature = models.CharField(max_length=64, default="", editable=False)
    signature_version = models.PositiveSmallIntegerField(default=2, editable=False)
    previous_signature = models.CharField(max_length=64, default="", blank=True, editable=False)
    timestamp = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        ordering = ["-id"]
        indexes = [models.Index(fields=["organization", "-id"])]


class Invitation(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    email = models.EmailField()
    role = models.CharField(max_length=20, choices=Membership.Role)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)


class EmailActivation(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    issued_at = models.DateTimeField(default=timezone.now)
    delivery_pending_until = models.DateTimeField(null=True)


class PasswordRecovery(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    issued_at = models.DateTimeField(default=timezone.now)
    delivery_pending_until = models.DateTimeField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)


class AccountSecurity(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    encrypted_secret = models.CharField(max_length=250)
    last_counter = models.BigIntegerField(default=-1)
    recovery_hashes = models.JSONField(default=list)


class WorkspacePolicy(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    revision = models.PositiveIntegerField()
    departments = models.TextField(blank=True)
    frameworks = models.TextField(blank=True)
    risk_threshold = models.PositiveSmallIntegerField(default=15)
    independent_review = models.BooleanField(default=False)
    require_proof = models.BooleanField(default=False)
    retention_days = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-revision"]
        constraints = [
            models.UniqueConstraint(fields=["organization", "revision"], name="unique_workspace_policy"),
        ]


class Decision(models.Model):
    record = models.ForeignKey(Record, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    action = models.CharField(max_length=24)
    note = models.CharField(max_length=500, blank=True)
    expires = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["record", "version", "actor", "action"], name="unique_decision"),
        ]


class Reminder(models.Model):
    record = models.ForeignKey(Record, on_delete=models.CASCADE)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    due = models.DateField()
    category = models.CharField(max_length=30)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["record", "recipient", "due", "category"], name="unique_reminder"),
        ]


class Suspension(models.Model):
    member = models.OneToOneField(Membership, on_delete=models.CASCADE)
    reason = models.CharField(max_length=300)
    appeal = models.CharField(max_length=500, blank=True)
    until = models.DateField(null=True, blank=True)
    imposed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
