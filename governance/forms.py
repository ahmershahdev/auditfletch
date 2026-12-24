import csv
import hashlib
import io
import json
from pathlib import PurePath

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm

from .models import Membership, Record, WorkspacePolicy
from .workflows import PARENTS, REQUIRED_PARENT

User = get_user_model()


def business_address(email):
    domain = email.lower().rsplit("@", 1)[-1].rstrip(".")
    if any(domain == blocked or domain.endswith("." + blocked) for blocked in settings.DISPOSABLE_DOMAINS):
        raise forms.ValidationError("Use a permanent email address. Contact your administrator for a domain review.")
    return email.lower()


class SignupForm(UserCreationForm):
    email = forms.EmailField(max_length=150, widget=forms.EmailInput(attrs={"placeholder": "you@company.com", "autocomplete": "email"}))
    organization = forms.CharField(max_length=120, widget=forms.TextInput(attrs={"placeholder": "Your organization"}))
    accept_terms = forms.BooleanField(label="I agree to the terms and acknowledge the privacy policy.")

    class Meta:
        model = User
        fields = ("email", "organization", "password1", "password2", "accept_terms")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].widget.attrs["placeholder"] = "At least 12 characters"
        self.fields["password2"].widget.attrs["placeholder"] = "Repeat your password"
        self.fields["password1"].help_text = "Use at least 12 characters and avoid common passwords or personal information."
        self.fields["password2"].help_text = ""

    def clean_email(self):
        email = business_address(self.cleaned_data["email"].strip())
        if User.objects.filter(username=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["email"]
        user.email = user.username
        if commit:
            user.save()
        return user


class RecordForm(forms.ModelForm):
    version = forms.IntegerField(min_value=1, widget=forms.HiddenInput(), required=False)
    upload = forms.FileField(required=False, help_text="UTF-8 .txt, .csv or .json, up to 1 MB.")

    class Meta:
        model = Record
        fields = ("title", "reference", "description", "framework", "department", "owner", "due_date", "severity", "likelihood", "impact", "related", "period_start", "period_end", "review_days", "checklist", "sample", "closure_proof", "version")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Give this record a clear name"}),
            "reference": forms.TextInput(attrs={"placeholder": "e.g. AC-01"}),
            "description": forms.Textarea(attrs={"rows": 6, "placeholder": "Describe scope, requirements or relevant context…"}),
            "framework": forms.TextInput(attrs={"placeholder": "e.g. ISO 27001"}),
            "department": forms.TextInput(attrs={"placeholder": "e.g. Information Security"}),
            "period_start": forms.DateInput(attrs={"type": "date"}),
            "period_end": forms.DateInput(attrs={"type": "date"}),
            "checklist": forms.Textarea(attrs={"rows": 4}),
            "sample": forms.Textarea(attrs={"rows": 3}),
            "due_date": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, member, kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.kind = kind
        if settings.EVIDENCE_MODE == "isolated":
            self.fields["upload"].help_text = "TXT, CSV, JSON, JPG or PNG up to 1 MB. Files are quarantined until inspected."
        self.policy = current_policy(member.organization)
        for key, entries in (("department", self.policy.departments), ("framework", self.policy.frameworks)):
            if entries:
                configured = entries.splitlines()
                previous = getattr(self.instance, key)
                choices = [(value, value) for value in configured]
                if previous and previous not in configured:
                    choices.insert(0, (previous, f"{previous} (previous assignment)"))
                self.fields[key] = forms.ChoiceField(choices=choices)
        if kind != "evidence":
            self.fields.pop("period_start")
            self.fields.pop("period_end")
        if kind not in {"controls", "policies"}:
            self.fields.pop("review_days")
        else:
            self.fields["review_days"] = forms.IntegerField(required=False, min_value=1, max_value=3650,
                help_text="Days between reviews after approval. Leave blank for one-time approval.")
        if kind != "audits":
            self.fields.pop("checklist")
            self.fields.pop("sample")
        else:
            self.fields["checklist"].help_text = "Enter one check per line. Mark each completed item with [x]."
            self.fields["sample"].help_text = "Record one sample reference and observation per line."
        if kind != "actions":
            self.fields.pop("closure_proof")
        else:
            self.fields["closure_proof"].queryset = Record.objects.filter(
                organization=member.organization, kind="evidence", status="accepted",
                artifact__scan_state__in=["clean", "local"] if settings.EVIDENCE_MODE == "local" else ["clean"],
            )
            self.fields["closure_proof"].label = "Accepted closure evidence"
        if kind == "exceptions":
            self.fields["description"].required = True
            self.fields["description"].label = "Justification and compensating measures"
            self.fields["due_date"].required = True
            self.fields["due_date"].label = "Exception expiry"
        self.fields["owner"].queryset = User.objects.filter(membership__organization=member.organization, is_active=True).order_by("username")
        self.fields["owner"].initial = member.user_id
        self.fields["related"].queryset = Record.objects.filter(organization=member.organization, kind__in=PARENTS[kind])
        self.fields["related"].label = "Linked record"
        self.fields["related"].required = kind in REQUIRED_PARENT
        if not PARENTS[kind]:
            self.fields.pop("related")
        elif not self.instance._state.adding:
            self.fields["related"].disabled = True
            self.fields["related"].help_text = "Linked records retain their original provenance."
        elif kind in {"evidence", "findings", "actions"}:
            self.fields["related"].queryset = self.fields["related"].queryset.exclude(status__in=["closed", "accepted", "mitigated", "archived"])
        if kind != "risks":
            self.fields.pop("likelihood")
            self.fields.pop("impact")
        else:
            for name in ("likelihood", "impact"):
                self.fields[name] = forms.TypedChoiceField(choices=[(n, n) for n in range(1, 6)], coerce=int)
        if kind not in {"risks", "findings", "actions"}:
            self.fields.pop("severity")
        if kind not in {"controls", "policies", "audits"}:
            self.fields.pop("framework")
        if kind != "evidence" or self.instance.pk and not self.instance._state.adding:
            self.fields.pop("upload")
        else:
            self.fields["upload"].required = True
        if self.instance._state.adding:
            self.fields.pop("version")
        else:
            self.fields["version"].required = True

    def clean(self):
        data = super().clean()
        start, end = data.get("period_start"), data.get("period_end")
        if bool(start) != bool(end) or (start and start > end):
            self.add_error("period_end", "Enter both dates in chronological order.")
        if self.kind == "audits" and data.get("sample") and not data.get("checklist"):
            self.add_error("checklist", "Describe the checks that this sample supports.")
        if self.kind == "exceptions" and data.get("due_date"):
            from django.utils import timezone
            if data["due_date"] <= timezone.localdate():
                self.add_error("due_date", "Choose a future expiry date.")
        return data

    def clean_upload(self):
        upload = self.cleaned_data["upload"]
        name = PurePath(upload.name).name
        extension = PurePath(name).suffix.lower()
        if settings.EVIDENCE_MODE == "isolated":
            if (extension not in {".txt", ".csv", ".json", ".jpg", ".png"} or upload.size > 1048576
                    or len(name) > 180 or any(ord(char) < 32 for char in name)):
                raise forms.ValidationError("Choose a TXT, CSV, JSON, JPG or PNG up to 1 MB.")
            content = upload.read()
            return {"filename": name, "content": content, "size": len(content), "scan_state": "queued",
                    "sha256": hashlib.sha256(content).hexdigest(), "extracted_text": ""}
        if extension not in {".txt", ".csv", ".json"} or upload.size > 1024 * 1024:
            raise forms.ValidationError("Choose a text, CSV or JSON file up to 1 MB.")
        content = upload.read()
        try:
            extracted = content.decode("utf-8-sig")
            if not extracted.strip() or any(ord(char) < 32 and char not in "\r\n\t" for char in extracted):
                raise ValueError
            if name.lower().endswith(".json"):
                json.loads(extracted)
            if name.lower().endswith(".csv"):
                for row in csv.reader(io.StringIO(extracted), strict=True):
                    if len(row) > 1000:
                        raise ValueError
        except (UnicodeDecodeError, ValueError, RecursionError, csv.Error):
            raise forms.ValidationError("The file must contain valid, non-empty UTF-8 text.")
        return {"filename": name[:180], "content": content, "size": len(content),
                "sha256": hashlib.sha256(content).hexdigest(), "extracted_text": extracted, "scan_state": "local", "confidence": 100}


def current_policy(organization):
    return WorkspacePolicy.objects.filter(organization=organization).first() or WorkspacePolicy(
        organization=organization, revision=0,
    )


class PolicyForm(forms.ModelForm):
    revision = forms.IntegerField(min_value=0, widget=forms.HiddenInput())
    risk_threshold = forms.IntegerField(min_value=1, max_value=25, label="High risk score")
    retention_days = forms.IntegerField(required=False, min_value=30, max_value=36500,
        help_text="Days to keep closed, unreferenced files. Leave blank for indefinite retention.")
    departments = forms.CharField(required=False, max_length=4000, widget=forms.Textarea(attrs={"rows": 4}),
        help_text="One path per line. Use / between levels, for example Operations / Finance.")
    frameworks = forms.CharField(required=False, max_length=4000, widget=forms.Textarea(attrs={"rows": 4}),
        help_text="One framework per line. Empty lists allow free text on records.")

    class Meta:
        model = WorkspacePolicy
        fields = ("revision", "departments", "frameworks", "risk_threshold",
                  "independent_review", "require_proof", "retention_days")
        labels = {"independent_review": "Require an independent reviewer for final decisions",
                  "require_proof": "Require accepted evidence to close remediation"}

    def clean(self):
        data = super().clean()
        for field in ("departments", "frameworks"):
            entries = {}
            for line in data.get(field, "").splitlines():
                parts = [part.strip() for part in line.split("/")] if field == "departments" else [line.strip()]
                if not line.strip():
                    continue
                if not all(parts) or len(line) > 80 or len(parts) > 6:
                    self.add_error(field, "Use up to six nonempty levels and 80 characters per entry.")
                    break
                for depth in range(1, len(parts) + 1):
                    label = " / ".join(parts[:depth])
                    if len(label) > 80:
                        self.add_error(field, "Shorten this path to 80 characters.")
                    entries[label.casefold()] = label
            data[field] = "\n".join(entries.values())
        return data


class InviteForm(forms.Form):
    def clean_email(self):
        return business_address(self.cleaned_data["email"])

    email = forms.EmailField(max_length=150, widget=forms.EmailInput(attrs={"placeholder": "colleague@company.com"}))
    role = forms.ChoiceField(choices=[choice for choice in Membership.Role.choices if choice[0] != Membership.Role.ADMIN])
