import hashlib
import re
import time
from datetime import timedelta
from io import StringIO
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event as ThreadEvent
from urllib.parse import urlsplit
from xml.etree import ElementTree

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import close_old_connections, connections
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import AccountSecurity, EmailActivation, EvidenceFile, Event, Invitation, Membership, Organization, Record
from .workflows import verify_event

User = get_user_model()


def create_member(email, organization, role="admin"):
    user = User.objects.create_user(username=email, email=email, password="Example-Only-Password!83")
    return Membership.objects.create(user=user, organization=organization, role=role)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"], REQUIRE_EMAIL_VERIFICATION=False)
class WorkflowTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org = Organization.objects.create(name="Acme")
        self.admin = create_member("admin@example.test", self.org)
        self.reviewer = create_member("reviewer@example.test", self.org, "reviewer")
        self.contributor = create_member("contributor@example.test", self.org, "contributor")
        self.outsider = create_member("outside@example.test", Organization.objects.create(name="Other"))
        self.client.force_login(self.admin.user)

    def test_dashboard_uses_workspace_totals_and_prioritizes_oldest_deadline(self):
        today = timezone.localdate()
        for kind, status, days, member in [
            ("controls", "approved", -8, self.admin),
            ("controls", "draft", -2, self.admin),
            ("risks", "accepted", -3, self.admin),
            ("risks", "open", 1, self.admin),
            ("evidence", "review", -5, self.admin),
            ("controls", "approved", -4, self.outsider),
            ("risks", "open", -4, self.outsider),
        ]:
            Record.objects.create(
                organization=member.organization, kind=kind, status=status, title=kind,
                owner=member.user, created_by=member.user, due_date=today + timezone.timedelta(days=days),
            )
        dashboard = self.client.get(reverse("dashboard")).context
        self.assertEqual([metric[1] for metric in dashboard["metrics"]], ["50%", 1, 1, 2])
        self.assertEqual([record.kind for record in dashboard["overdue"]], ["evidence", "controls"])
        self.assertEqual(sum(count for _, _, count in dashboard["modules"]), 5)

    def create_record(self, kind, title, **extra):
        response = self.client.post(reverse("record_new", args=[kind]), {
            "title": title, "description": "Test description", "owner": self.admin.user_id,
            "severity": "medium", "likelihood": 3, "impact": 4, **extra,
        })
        self.assertEqual(response.status_code, 302, response.content[:500])
        return Record.objects.get(title=title)

    def move(self, record, status, expected=302):
        record.refresh_from_db()
        response = self.client.post(reverse("transition", args=[record.pk]), {"version": record.version, "status": status})
        self.assertEqual(response.status_code, expected)
        record.refresh_from_db()
        return response

    def test_full_evidence_and_audit_lifecycle(self):
        control = self.create_record("controls", "Access governance", framework="ISO 27001")
        self.move(control, "active")
        self.move(control, "review")
        self.move(control, "approved")
        request = self.create_record("requests", "Quarterly access log", related=control.pk)
        self.move(request, "accepted", 403)
        self.move(request, "submitted", 409)
        self.client.force_login(self.contributor.user)
        evidence = self.create_record("evidence", "Access log", related=request.pk, owner=self.contributor.user_id,
                                      upload=SimpleUploadedFile("access.csv", b"name,access\nSam,read\n"))
        self.move(evidence, "review")
        self.move(evidence, "accepted", 403)
        self.client.force_login(self.reviewer.user)
        self.move(evidence, "accepted")
        self.assertEqual(self.client.get(reverse("api_record", args=[evidence.pk])).json()["artifact"]["sha256"], evidence.artifact.sha256)
        file = self.client.get(reverse("download", args=[evidence.pk]))
        self.assertEqual(hashlib.sha256(file.content).hexdigest(), evidence.artifact.sha256)
        self.assertIn("attachment", file.headers["Content-Disposition"])
        self.client.force_login(self.admin.user)
        self.move(request, "submitted")
        self.move(request, "accepted")
        self.move(request, "closed")
        audit = self.create_record("audits", "Q4 audit")
        self.move(audit, "in_progress")
        finding = self.create_record("findings", "Missing review", related=audit.pk)
        action = self.create_record("actions", "Document review", related=finding.pk)
        self.move(audit, "review")
        self.move(audit, "closed", 409)
        self.move(finding, "review")
        self.move(finding, "approved")
        self.move(finding, "closed", 409)
        self.move(action, "in_progress")
        self.move(action, "review")
        self.move(action, "closed")
        self.move(finding, "closed")
        self.move(audit, "closed")
        self.assertEqual(audit.status, "closed")
        self.assertTrue(all(verify_event(event) for event in Event.objects.all()))
        report = self.client.get(reverse("audit_export")).json()
        self.assertTrue(all(event["verified"] for event in report["events"]))

    def test_scoped_records_and_form_choices(self):
        control = self.create_record("controls", "Private control")
        self.client.force_login(self.outsider.user)
        with override_settings(DEBUG=False):
            missing = self.client.get(reverse("record_detail", args=[control.pk]))
        self.assertContains(missing, f'href="{reverse("dashboard")}"', status_code=404)
        self.assertNotContains(missing, "Private control", status_code=404)
        self.assertNotContains(missing, str(control.pk), status_code=404)
        self.assertEqual(self.client.post(reverse("transition", args=[control.pk]), {"status": "active", "version": 1}).status_code, 404)
        response = self.client.post(reverse("record_new", args=["requests"]), {"title": "Cross tenant", "owner": self.outsider.user_id, "related": control.pk})
        self.assertContains(response, "Select a valid choice")
        response = self.client.post(reverse("record_new", args=["controls"]), {"title": "Cross owner", "owner": self.admin.user_id})
        self.assertContains(response, "Select a valid choice")
        self.assertNotContains(self.client.get(reverse("record_list", args=["controls"])), "Private control")
        self.assertNotIn("Private control", self.client.get(reverse("export")).content.decode())

    def test_optimistic_conflict_and_policy_history(self):
        policy = self.create_record("policies", "Policy v1")
        url = reverse("record_edit", args=[policy.pk])
        data = {"title": "Policy v2", "owner": self.admin.user_id, "version": 1}
        self.assertEqual(self.client.post(url, data).status_code, 302)
        self.assertEqual(self.client.post(url, {**data, "title": "Stale overwrite"}).status_code, 409)
        policy.refresh_from_db()
        self.assertEqual((policy.title, policy.version), ("Policy v2", 2))
        self.assertEqual(policy.event_set.count(), 2)
        self.assertEqual(self.client.post(reverse("transition", args=[policy.pk]), {"status": "review", "version": 1}).status_code, 409)

    def test_invalid_duplicate_and_corrupted_uploads(self):
        control = self.create_record("controls", "Control")
        request = self.create_record("requests", "Request", related=control.pk)
        url = reverse("record_new", args=["evidence"])
        data = {"title": "Artifact", "owner": self.admin.user_id, "related": request.pk}
        for name, content in [("bad.exe", b"binary"), ("bad.txt", b"\x00"), ("bad.json", b"{"), ("bad.csv", b'"unclosed'), ("large.txt", b"A" * 1048577)]:
            response = self.client.post(url, {**data, "upload": SimpleUploadedFile(name, content)})
            self.assertEqual(response.status_code, 200)
            self.assertFalse(Record.objects.filter(kind="evidence").exists())
        artifact = self.create_record("evidence", "Artifact", related=request.pk, upload=SimpleUploadedFile("valid.txt", b"proof"))
        response = self.client.post(url, {**data, "upload": SimpleUploadedFile("same.txt", b"proof")})
        self.assertContains(response, "already attached")
        self.assertEqual(Record.objects.filter(kind="evidence").count(), 1)
        EvidenceFile.objects.filter(record=artifact).update(content=b"tampered")
        self.assertEqual(self.client.get(reverse("download", args=[artifact.pk])).status_code, 409)
        self.move(artifact, "review")
        self.move(artifact, "accepted", 409)

    def test_risk_policy_and_report_search(self):
        risk = self.create_record("risks", "Third party access", likelihood=4, impact=5, severity="high")
        self.assertEqual(risk.risk_score, 20)
        self.move(risk, "assessed")
        self.move(risk, "mitigating")
        self.move(risk, "mitigated")
        self.assertContains(self.client.get(reverse("record_list", args=["risks"]), {"q": "third"}), "Third party access")
        self.assertNotContains(self.client.get(reverse("record_list", args=["risks"]), {"q": "' OR 1=1 --"}), "Third party access")
        self.create_record("controls", "=HYPERLINK(unsafe)")
        self.assertIn("'=HYPERLINK", self.client.get(reverse("export")).content.decode())
        for name in ["dashboard", "reports", "team"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)

    def test_rbac(self):
        control = self.create_record("controls", "Control")
        self.client.force_login(self.reviewer.user)
        self.assertEqual(self.client.get(reverse("record_new", args=["controls"])).status_code, 403)
        self.assertEqual(self.client.get(reverse("record_edit", args=[control.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("team")).status_code, 403)
        self.client.force_login(self.contributor.user)
        self.assertEqual(self.client.get(reverse("audit_export")).status_code, 403)

    def test_signed_event_chain_detects_modified_history(self):
        control = self.create_record("controls", "Chain control")
        self.move(control, "active")
        self.move(control, "review")
        events = list(control.event_set.order_by("id"))
        self.assertEqual(events[1].previous_signature, events[0].signature)
        self.assertEqual(events[2].previous_signature, events[1].signature)
        self.assertTrue(all(verify_event(event) for event in events))
        Event.objects.filter(pk=events[1].pk).update(snapshot={"status": "approved"})
        exported = self.client.get(reverse("audit_export")).json()["events"]
        self.assertFalse(exported[1]["verified"])
        Event.objects.filter(pk=events[1].pk).delete()
        exported = self.client.get(reverse("audit_export")).json()["events"]
        self.assertFalse(exported[1]["verified"])

    def test_invitation_is_single_use_and_scoped(self):
        response = self.client.post(reverse("team"), {"email": "new@example.test", "role": "auditor"})
        token = re.search(r"/account/invite/([\w-]+)/", response.content.decode()).group(1)
        self.client.logout()
        url = reverse("invite", args=[token])
        response = self.client.post(url, {"email": "attacker@example.test", "password1": "Different-Password!83", "password2": "Different-Password!83", "accept_terms": "on"})
        self.assertEqual(response.status_code, 302, response.content[:500])
        member = Membership.objects.get(user__username="new@example.test")
        self.assertEqual((member.organization_id, member.role), (self.org.pk, "auditor"))
        self.assertIsNotNone(Invitation.objects.get().used_at)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 404)

    def test_team_access_revision_and_revoke(self):
        colleague = Client()
        colleague.force_login(self.contributor.user)
        self.assertEqual(colleague.get(reverse("dashboard")).status_code, 200)
        url = reverse("change_member", args=[self.contributor.pk])
        self.assertEqual(self.client.post(url, {"action": "role", "role": "admin"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"action": "role", "role": "owner"}).status_code, 302)
        self.assertEqual(colleague.get(reverse("dashboard")).status_code, 302)
        self.contributor.refresh_from_db()
        self.assertEqual(self.contributor.role, "owner")
        self.assertEqual(self.client.post(url, {"action": "disable", "reason": "Temporary suspension"}).status_code, 302)
        self.contributor.user.refresh_from_db()
        self.assertFalse(self.contributor.user.is_active)
        self.assertEqual(self.client.post(url, {"action": "enable"}).status_code, 302)
        response = self.client.post(reverse("team"), {"email": "revoked@example.test", "role": "auditor"})
        token = re.search(r"/account/invite/([\w-]+)/", response.content.decode()).group(1)
        invitation = Invitation.objects.get(email="revoked@example.test")
        self.assertEqual(self.client.post(reverse("revoke_invite", args=[invitation.pk])).status_code, 302)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("invite", args=[token])).status_code, 404)

    def test_workspace_rules_and_approval_scope(self):
        from .models import WorkspacePolicy
        url = reverse("policy_settings")
        self.assertContains(self.client.get(url), "Publish revision")
        rules = {"revision": 0, "departments": "Operations / Finance", "frameworks": "ACME",
                 "risk_threshold": 12, "independent_review": "on", "require_proof": "on"}
        self.assertEqual(self.client.post(url, rules).status_code, 302)
        self.assertEqual(self.client.post(url, rules).status_code, 409)
        policy = WorkspacePolicy.objects.get(organization=self.org)
        self.assertEqual(policy.departments.splitlines(), ["Operations", "Operations / Finance"])
        self.assertEqual(policy.revision, 1)

        item = self.create_record("controls", "Access", department="Operations", framework="ACME", review_days=30)
        for state in ("active", "review"):
            self.move(item, state)
        self.move(item, "approved", 409)
        self.client.force_login(self.reviewer.user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.move(item, "approved")
        self.assertTrue(item.due_date)
        endpoint = reverse("attest", args=[item.pk])
        self.assertEqual(self.client.post(endpoint, {"version": 0}).status_code, 409)
        for _ in range(2):
            self.assertEqual(self.client.post(endpoint, {"version": item.version}).status_code, 302)
        self.assertEqual(item.decision_set.filter(action="attested").count(), 1)
        self.assertContains(self.client.get(reverse("record_detail", args=[item.pk])), "Attested")
        self.assertEqual(self.client.get(reverse("export"), {"template": "sandbox"}).status_code, 403)
        self.client.force_login(self.admin.user)
        self.assertTrue(self.client.get(reverse("export"), {"template": "sandbox"}).json()["sandbox"])
        self.assertNotIn(b"Access", self.client.get(reverse("export"), {"template": "remediation"}).content)
        self.assertIn(b"Access", self.client.get(reverse("export"), {"template": "coverage"}).content)
        self.assertEqual(self.client.get(reverse("export"), {"template": "other"}).status_code, 400)
        self.assertEqual(self.client.post(url, {**rules, "revision": 1, "departments": "A//B"}).status_code, 200)

    def test_suspension_appeal_and_reinstatement(self):
        from .models import Suspension
        user = self.contributor.user
        user.set_password("Workspace-password-2026")
        user.save()
        url = reverse("change_member", args=[self.contributor.pk])
        self.assertEqual(self.client.post(url, {"action": "disable"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"action": "disable", "reason": "Review access"}).status_code, 302)
        self.client.logout()
        review = reverse("appeal")
        self.assertContains(self.client.get(review), "Request access review")
        data = {"email": user.username, "password": "Workspace-password-2026", "appeal": "Please review."}
        self.assertEqual(self.client.post(review, {**data, "password": "wrong"}).status_code, 302)
        self.assertFalse(Suspension.objects.get().appeal)
        self.assertEqual(self.client.post(review, data).status_code, 302)
        self.assertEqual(Suspension.objects.get().appeal, data["appeal"])
        self.client.force_login(self.admin.user)
        self.assertContains(self.client.get(reverse("team")), data["appeal"])
        self.assertEqual(self.client.post(url, {"action": "enable"}).status_code, 302)
        self.assertFalse(Suspension.objects.exists())

    def test_scheduled_reviews_and_expiry(self):
        from .operations import maintain, alerts
        from .models import Reminder
        today = timezone.localdate()
        control = self.create_record("controls", "Periodic", review_days=7)
        for state in ("active", "review", "approved"):
            self.move(control, state)
        self.assertEqual(control.due_date, today + timedelta(days=7))
        exception = self.create_record("exceptions", "Short waiver", related=control.pk,
                                       due_date=today + timedelta(days=3))
        self.move(exception, "review")
        self.move(exception, "approved")
        self.create_record("audits", "Overdue audit", due_date=today - timedelta(days=1))
        Record.objects.filter(pk__in=[exception.pk, control.pk]).update(due_date=today)
        for _ in range(2):
            maintain(self.org.pk)
        self.assertEqual(Reminder.objects.count(), 3)
        self.assertEqual(alerts(self.admin).count(), 3)
        self.assertFalse(alerts(self.outsider).exists())
        self.assertContains(self.client.get(reverse("dashboard")), "Periodic")
        self.assertContains(self.client.get(reverse("reports")), "Expired exceptions")

    def test_audit_checklist_and_risk_note(self):
        audit = self.create_record("audits", "Audit steps", checklist="[ ] Inspect access")
        self.move(audit, "in_progress")
        self.move(audit, "review")
        self.move(audit, "closed", 409)
        self.move(audit, "in_progress")
        Record.objects.filter(pk=audit.pk).update(checklist="[x] Inspect access", sample="User 2, no exceptions")
        self.move(audit, "review")
        self.move(audit, "closed")
        risk = self.create_record("risks", "Document acceptance")
        self.move(risk, "assessed")
        self.move(risk, "accepted", 409)
        response = self.client.post(reverse("transition", args=[risk.pk]), {
            "status": "accepted", "version": risk.version, "note": "Approved time-limited exposure",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(risk.decision_set.get().note, "Approved time-limited exposure")

    @override_settings(EVIDENCE_MODE="isolated")
    def test_scan_outage_replay_and_acceptance(self):
        from .inspection import process_one, pending_files
        control = self.create_record("controls", "Private")
        parent = self.create_record("requests", "Collect", related=control.pk)
        item = self.create_record("evidence", "Receipt", related=parent.pk, upload=SimpleUploadedFile("access.txt", b"Id: 3"))
        artifact = item.artifact
        self.assertFalse(artifact.extracted_text)
        self.assertEqual(self.client.get(reverse("download", args=[item.pk])).status_code, 409)
        self.move(item, "review")
        self.move(item, "accepted", 409)
        with patch("governance.inspection.inspect_content", side_effect=OSError):
            for attempt in range(5):
                EvidenceFile.objects.update(retry_at=None)
                process_one(artifact.pk)
                artifact.refresh_from_db()
                self.assertEqual(artifact.scan_state, "retry" if attempt < 4 else "failed")
                self.assertFalse(pending_files().exists())
        self.assertEqual(self.client.post(reverse("inspection_retry", args=[item.pk])).status_code, 302)
        with patch("governance.inspection.inspect_content", return_value={
                "scan_state": "clean", "extracted_text": "Id: 3", "fields": {"Id": "3"}, "confidence": 73,
        }) as scanner:
            process_one(artifact.pk)
            process_one(artifact.pk)
            scanner.assert_called_once()
        self.assertEqual(self.client.get(reverse("download", args=[item.pk])).content, b"Id: 3")
        self.move(item, "accepted", 409)
        response = self.client.post(reverse("transition", args=[item.pk]), {
            "status": "accepted", "version": item.version, "note": "Verified against original",
        })
        self.assertEqual(response.status_code, 302)
        self.assertContains(self.client.get(reverse("record_detail", args=[item.pk])), "73%")
        self.assertTrue(all(verify_event(event) for event in Event.objects.all()))

    def test_period_coverage_and_document_search_after_review(self):
        from .rules import inputs

        today = timezone.localdate()
        control = self.create_record("controls", "Quarterly ledger")
        request = self.create_record("requests", "Account sample", related=control.pk)
        self.client.force_login(self.contributor.user)
        item = self.create_record(
            "evidence", "Reviewed population", related=request.pk, owner=self.contributor.user_id,
            period_start=today, period_end=today,
            upload=SimpleUploadedFile("accounts.csv", b"account,status\nFinOps42,approved\n"),
        )
        results = self.client.get(reverse("record_list", args=["evidence"]), {"q": "finops42"})
        self.assertContains(results, item.title)

        def covered(day):
            records = Record.objects.filter(organization=self.org)
            return next(row.covered for row in inputs(records, day) if row.pk == control.pk)

        self.move(item, "review")
        self.assertFalse(covered(today))
        self.client.force_login(self.reviewer.user)
        self.move(item, "accepted")
        self.assertTrue(covered(today))
        self.assertFalse(covered(today - timedelta(days=1)))
        self.assertFalse(covered(today + timedelta(days=1)))
        self.assertEqual(item.artifact.extracted_text, "account,status\nFinOps42,approved\n")

    def test_api_and_completeness_rules(self):
        control = self.create_record("controls", "Missing evidence")
        self.move(control, "active")
        self.assertContains(self.client.get(reverse("reports")), "Controls without accepted evidence")
        self.assertEqual(self.client.get(reverse("api_schema")).json()["openapi"], "3.1.0")
        self.assertEqual(self.client.get(reverse("api_records"), {"kind": "controls"}).json()["total"], 1)
        self.assertEqual(self.client.get(reverse("api_records"), {"kind": "invalid"}).status_code, 400)
        self.assertEqual(self.client.get(reverse("api_record", args=[control.pk])).json()["title"], "Missing evidence")
        self.client.force_login(self.outsider.user)
        with override_settings(DEBUG=True):
            missing_record = self.client.get(reverse("api_record", args=[control.pk]))
        self.assertEqual(missing_record.status_code, 404)
        self.assertEqual(missing_record.json(), {"error": "Record not found."})
        self.assertEqual(self.client.get(reverse("api_records")).json()["total"], 0)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("api_records")).status_code, 401)

    def test_linked_record_creation_and_filters(self):
        control = self.create_record("controls", "Linked control")
        href = reverse("record_new", args=["requests"]) + f"?related={control.pk}"
        self.assertContains(self.client.get(reverse("record_detail", args=[control.pk])), href)
        response = self.client.get(href)
        self.assertEqual(str(response.context["form"].initial["related"]), str(control.pk))
        self.assertEqual(self.client.get(reverse("record_new", args=["requests"]), {"related": "invalid"}).status_code, 200)
        self.assertEqual(self.client.get(reverse("record_list", args=["does-not-exist"])).status_code, 404)
        self.move(control, "active")
        self.assertContains(self.client.get(reverse("record_list", args=["controls"]), {"status": "active"}), "Linked control")
        self.assertNotContains(self.client.get(reverse("record_list", args=["controls"]), {"status": "draft"}), "Linked control")
        self.assertContains(self.client.get(reverse("workspace_search"), {"q": "Linked control"}), "Linked control")
        self.client.force_login(self.outsider.user)
        self.assertNotContains(self.client.get(reverse("workspace_search"), {"q": "Linked control"}), "Linked control</strong>")

    def test_seed_demo(self):
        with TemporaryDirectory() as path:
            (Path(path) / "runtime").mkdir()
            with override_settings(DEBUG=True, BASE_DIR=Path(path)):
                call_command("seed_demo", stdout=StringIO())
                self.assertTrue((Path(path) / "runtime" / "demo-account.txt").exists())
                member = Membership.objects.get(user__username="demo@auditfletch.example")
                self.assertEqual(Record.objects.filter(organization=member.organization).count(), 14)
                call_command("seed_demo", stdout=StringIO())
                self.assertEqual(Record.objects.filter(organization=member.organization).count(), 14)


@override_settings(REQUIRE_EMAIL_VERIFICATION=False)
class PublicTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_existing_sign_in_upgrades_to_argon2id(self):
        from django.contrib.auth.hashers import identify_hasher, make_password

        sample = "Synthetic-Login!34-demo"
        email = "returning@example.test"
        user = User.objects.create(
            email=email, username=email, password=make_password(sample, hasher="pbkdf2_sha256"),
        )
        response = self.client.post(reverse("login"), {"username": email, "password": sample})
        self.assertEqual(response.status_code, 302)
        user.refresh_from_db()
        self.assertEqual(identify_hasher(user.password).algorithm, "argon2")
        self.assertTrue(user.password.startswith("argon2$argon2id$"))
        self.assertTrue(user.check_password(sample))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_public_metadata_and_nonce(self):
        response = self.client.get("/")
        self.assertContains(response, "Governance, Risk &amp; Compliance Software")
        self.assertNotIn("Back to top", response.content.split(b"<footer")[1].split(b"</footer>")[0].decode())
        self.assertContains(response, 'aria-label="Back to top"', count=1)
        self.assertContains(response, "Make every")
        self.assertContains(response, "https://auditfletch.ahmershah.dev/")
        nonce = re.search(r"nonce-([^']+)", response.headers["Content-Security-Policy"]).group(1)
        self.assertContains(response, f'nonce="{nonce}"')
        self.assertNotEqual(response.headers["Content-Security-Policy"], self.client.get("/").headers["Content-Security-Policy"])
        self.assertIn("no-store", response.headers["Cache-Control"])
        guide = self.client.get(reverse("guide"))
        self.assertContains(guide, "BreadcrumbList")
        self.assertContains(guide, "https://auditfletch.ahmershah.dev/guide/")
        from .public import PAGES
        for slug in PAGES:
            page = self.client.get(reverse("public_page", args=[slug]))
            self.assertEqual(page.status_code, 200)
            self.assertContains(page, f"https://auditfletch.ahmershah.dev/{slug}/")
            self.assertContains(page, "BreadcrumbList")
        self.assertContains(self.client.get("/sitemap.xml"), "/privacy/")
        for path in ["/robots.txt", "/sitemap.xml", "/llms.txt", "/llms-full.txt"]:
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn("public", response.headers["Cache-Control"])
            self.assertEqual(self.client.get(path, headers={"If-None-Match": response.headers["ETag"]}).status_code, 304)

    def test_public_indexes_link_only_to_listed_pages_and_discovery_files(self):
        from .public import public_paths

        public = set(public_paths())
        indexes = {"/llms.txt", "/llms-full.txt", "/sitemap.xml"}
        for path in indexes:
            body = self.client.get(path).content.decode()
            if path == "/sitemap.xml":
                urls = ElementTree.fromstring(body).iterfind(".//{*}loc")
                links = {urlsplit(item.text).path for item in urls}
            else:
                links = {urlsplit(link).path for link in re.findall(r"https?://[^\s)]+", body)}
            self.assertIn("/", links)
            self.assertIn("/guide/", links)
            self.assertLessEqual(links, public | indexes)
            if path != "/llms.txt":
                self.assertLessEqual(public, links)
        for path in public:
            self.assertEqual(self.client.get(path).status_code, 200, path)

    def test_public_navigation_markup(self):
        page = self.client.get("/")
        self.assertContains(page, 'id="public-navigation"')
        self.assertContains(page, 'aria-controls="public-navigation"')
        self.assertContains(page, 'class="nav-chevron"', count=2)
        self.assertContains(page, '<summary><span>Product</span>')
        self.assertContains(page, '<summary><span>Resources</span>')
        self.assertContains(page, 'class="mobile-start" href="/account/signup/"')
        for path in ("/platform/", "/controls/", "/risks/", "/evidence/", "/audits/", "/reporting/", "/guide/", "/faq/", "/security/"):
            self.assertContains(page, f'href="{path}"')

    def test_versioned_glacier_favicon(self):
        page = self.client.get("/")
        self.assertContains(page, "glacier-mark")
        self.assertContains(page, "glacier-favicon")
        self.assertContains(page, "glacier-touch-icon")
        response = self.client.get("/favicon.ico")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "image/x-icon")
        self.assertIn("must-revalidate", response.headers["Cache-Control"])
        self.assertEqual(response.content, (settings.BASE_DIR / "static" / "brand" / "glacier-favicon.ico").read_bytes())
        self.assertEqual(self.client.get("/favicon.ico", headers={"If-None-Match": response.headers["ETag"]}).status_code, 304)

    def test_signup_login_logout_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse("signup"), {}).status_code, 403)
        client.get(reverse("signup"))
        csrf = client.cookies["csrftoken"].value
        response = client.post(reverse("signup"), {"csrfmiddlewaretoken": csrf, "email": "NEW@EXAMPLE.TEST", "organization": "New Co", "password1": "Another-Password!83", "password2": "Another-Password!83", "accept_terms": "on"})
        self.assertEqual(response.status_code, 302, response.content[:500])
        self.assertEqual(Membership.objects.get(user__username="new@example.test").organization.name, "New Co")
        self.assertEqual(client.get(reverse("dashboard")).status_code, 200)
        self.assertEqual(client.get(reverse("logout")).status_code, 405)
        self.assertEqual(client.post(reverse("logout"), {"csrfmiddlewaretoken": client.cookies["csrftoken"].value}).status_code, 302)
        self.assertEqual(client.get(reverse("dashboard")).status_code, 302)

    # Keep the eleven requests within a single rate window even under concurrent load.
    @override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
    def test_rate_limits_and_errors(self):
        for _ in range(10):
            self.assertEqual(self.client.post(reverse("login"), {"username": "unknown@example.test", "password": "bad"}).status_code, 200)
        self.assertEqual(self.client.post(reverse("login"), {}).status_code, 429)
        self.assertEqual(self.client.get("/health/").json(), {"status": "ok"})

    def test_retry_response_matches_the_request(self):
        with patch("governance.middleware.rate_count", return_value=301):
            response = self.client.get(reverse("api_records"))
            self.assertEqual(response.status_code, 429)
            self.assertIn("1 minute.", response.json()["error"])
            self.assertEqual(response.headers["Retry-After"], "60")
        with patch("governance.views.rate_count", return_value=31):
            response = self.client.post(reverse("login"), {"username": "review@example.test"})
            self.assertContains(response, "10 minutes.", status_code=429)
            self.assertContains(response, 'href="/account/login/"', status_code=429)
            self.assertEqual(response.headers["Retry-After"], "600")
            self.assertEqual(response.headers["Cache-Control"], "private, no-store")

    def test_missing_page(self):
        for debug in (True, False):
            for url in ("/33/", "/no/such/path/", "/404/"):
                with self.subTest(debug=debug, url=url), override_settings(DEBUG=debug):
                    response = self.client.get(url)
                    self.assertTemplateUsed(response, "404.html")
                    self.assertContains(response, "Page not found", status_code=404)
                    self.assertContains(response, 'name="robots" content="noindex,nofollow"', status_code=404)
                    self.assertNotContains(response, url, status_code=404)
                    for route in ("home", "guide", "login"):
                        self.assertContains(response, f'href="{reverse(route)}"', status_code=404)
                    self.assertEqual(response["Cache-Control"], "private, no-store")

    @override_settings(DEBUG=True)
    def test_missing_page_suggests_only_known_destinations(self):
        typo = self.client.get("/gudie/")
        self.assertContains(typo, 'Did you mean <a href="/guide/">/guide/</a>?', status_code=404)
        self.assertNotContains(self.client.get("/33/"), "Did you mean", status_code=404)
        self.assertRedirects(self.client.get("/guide"), "/guide/", status_code=301)

    def test_security_headers_and_request_bounds(self):
        response = self.client.get("/", secure=True)
        self.assertIn("upgrade-insecure-requests", response.headers["Content-Security-Policy"])
        self.assertNotIn("'unsafe-inline'", response.headers["Content-Security-Policy"])
        self.assertEqual(response.headers["X-Frame-Options"], "DENY")
        self.assertEqual(response.headers["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response.headers["Cross-Origin-Resource-Policy"], "same-origin")
        self.assertEqual(self.client.get(reverse("login")).headers["X-Robots-Tag"], "noindex, nofollow")
        self.assertEqual(self.client.generic("POST", reverse("signup"), CONTENT_LENGTH="3000000").status_code, 413)
        self.assertEqual(self.client.generic("POST", reverse("signup"), CONTENT_LENGTH="invalid").status_code, 400)
        with patch("django.core.cache.cache.get", side_effect=ConnectionError):
            self.assertEqual(self.client.get(reverse("health")).status_code, 503)

    @override_settings(TRUSTED_PROXY_IPS={"127.0.0.1"})
    def test_trusted_proxy_rate_limit(self):
        for _ in range(10):
            self.assertEqual(self.client.post(reverse("signup"), {}, headers={"X-Real-IP": "192.0.2.1"}).status_code, 200)
        self.assertEqual(self.client.post(reverse("signup"), {}, headers={"X-Real-IP": "192.0.2.1"}).status_code, 429)
        self.assertEqual(self.client.post(reverse("signup"), {}, headers={"X-Real-IP": "192.0.2.2"}).status_code, 200)
        self.assertEqual(self.client.post(reverse("signup"), {}, headers={"X-Real-IP": "invalid"}).status_code, 200)

    def test_honeypot_rejects_valid_signup(self):
        result = self.client.post(reverse("signup"), {"email": "robot@example.test", "organization": "Robots", "password1": "Example-Strong-Password!73", "password2": "Example-Strong-Password!73", "accept_terms": "on", "office_website": "spam"})
        self.assertContains(result, "complete the security check")
        self.assertFalse(User.objects.filter(username="robot@example.test").exists())

    @override_settings(RECAPTCHA_MODE="v3", RECAPTCHA_SITE_KEY="test-site-key", RECAPTCHA_SECRET_KEY="test-secret-key", RECAPTCHA_HOSTS={"auditfletch.ahmershah.dev"})
    def test_recaptcha_v3_validates_action_hostname_and_score(self):
        import json
        from io import BytesIO
        from django.test import RequestFactory
        from .antibot import human_check
        request = RequestFactory().post("/account/signup/", {"g-recaptcha-response": "test-token"})
        for host, action, score, expected in [
            ("auditfletch.ahmershah.dev", "signup", 0.8, True),
            ("another.example", "signup", 0.8, False),
            ("auditfletch.ahmershah.dev", "login", 0.8, False),
            ("auditfletch.ahmershah.dev", "signup", 0.2, False),
        ]:
            response = BytesIO(json.dumps({"success": True, "hostname": host, "action": action, "score": score}).encode())
            with patch("governance.antibot.urlopen", return_value=response):
                self.assertEqual(human_check(request, "signup"), expected)
        page = self.client.get(reverse("signup"))
        self.assertContains(page, "data-captcha-mode")
        self.assertIn("www.google.com/recaptcha/", page.headers["Content-Security-Policy"])

    @override_settings(RECAPTCHA_MODE="v2", RECAPTCHA_SITE_KEY="test-site-key", RECAPTCHA_SECRET_KEY="test-secret-key", RECAPTCHA_HOSTS={"auditfletch.ahmershah.dev"})
    def test_recaptcha_v2_and_provider_failure(self):
        from io import BytesIO
        from django.test import RequestFactory
        from .antibot import human_check
        request = RequestFactory().post("/account/login/", {"g-recaptcha-response": "test-token"})
        with patch("governance.antibot.urlopen", return_value=BytesIO(b'{"success":true,"hostname":"auditfletch.ahmershah.dev"}')):
            self.assertTrue(human_check(request, "login"))
        with patch("governance.antibot.urlopen", side_effect=OSError):
            self.assertFalse(human_check(request, "login"))

    @override_settings(RESEND_API_KEY="mock-only-key", EMAIL_BACKEND="governance.mail.ResendBackend")
    def test_resend_email_adapter(self):
        from unittest.mock import MagicMock
        from django.core.mail import send_mail
        import json
        response = MagicMock()
        response.__enter__.return_value.status = 200
        response.__enter__.return_value.read.return_value = b'{"id":"accepted"}'
        with patch("governance.mail.urlopen", return_value=response) as request:
            self.assertEqual(send_mail("Verification", "Code 123456", "test@example.test", ["recipient@example.test"], html_message="<p>Code 123456</p>"), 1)
        sent = request.call_args.args[0]
        self.assertEqual(sent.full_url, "https://api.resend.com/emails")
        self.assertEqual(json.loads(sent.data)["to"], ["recipient@example.test"])
        self.assertIn("html", json.loads(sent.data))


class IdentityTests(TestCase):
    def setUp(self):
        cache.clear()

    @override_settings(REQUIRE_EMAIL_VERIFICATION=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_email_verification_and_password_recovery(self):
        password = "Strong-Example-Password!73"
        response = self.client.post(reverse("signup"), {
            "email": "verified@example.test", "organization": "Verified",
            "password1": password, "password2": password, "accept_terms": "on",
        })
        self.assertRedirects(response, reverse("activate"))
        user = User.objects.get(username="verified@example.test")
        self.assertFalse(user.is_active)
        self.assertTrue(EmailActivation.objects.filter(user=user).exists())
        code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)
        self.assertEqual(self.client.get(reverse("activate")).status_code, 200)
        self.assertEqual(self.client.post(reverse("activate"), {"email": user.email, "code": code}).status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertEqual(self.client.post(reverse("activate"), {"email": user.email, "code": code}).status_code, 400)
        self.assertEqual(self.client.post(reverse("login"), {"username": user.username, "password": password}).status_code, 302)
        self.client.logout()
        self.assertEqual(self.client.post(reverse("password_reset"), {"email": user.email}).status_code, 302)
        reset_code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
        response = self.client.post(reverse("password_reset_confirm"), {"email": user.email, "code": reset_code, "new_password1": "Changed-Password!73", "new_password2": "Changed-Password!73"})
        self.assertEqual(response.status_code, 302)
        user.refresh_from_db()
        self.assertTrue(user.check_password("Changed-Password!73"))
        self.assertEqual(self.client.post(reverse("password_reset_confirm"), {"email": user.email, "code": reset_code, "new_password1": "Another-Password!73", "new_password2": "Another-Password!73"}).status_code, 400)

    def test_mfa_setup_login_replay_and_recovery(self):
        import pyotp
        member = create_member("mfa@example.test", Organization.objects.create(name="MFA"))
        self.client.force_login(member.user)
        url = reverse("account_security")
        self.assertContains(self.client.get(url), "Disabled")
        response = self.client.post(url, {"action": "begin", "password": "bad"})
        self.assertContains(response, "Incorrect password")
        response = self.client.post(url, {"action": "begin", "password": "Example-Only-Password!83"})
        self.assertContains(response, "Scan this QR code")
        self.assertEqual(self.client.get(reverse("enrollment_qr")).headers["Content-Type"], "image/svg+xml")
        secret = self.client.session["mfa_enrollment"]["secret"]
        otp = pyotp.TOTP(secret)
        code = otp.now()
        response = self.client.post(url, {"action": "confirm", "code": code})
        self.assertContains(response, "Save your recovery codes")
        recovery = re.search(r'<li>([\w-]{24})</li>', response.content.decode()).group(1)
        security = AccountSecurity.objects.get(user=member.user)
        self.assertNotIn(secret, security.encrypted_secret)
        self.assertEqual(len(security.recovery_hashes), 8)
        self.assertEqual(self.client.get(reverse("enrollment_qr")).status_code, 404)
        self.client.logout()
        response = self.client.post(reverse("login"), {"username": member.user.username, "password": "Example-Only-Password!83"})
        self.assertRedirects(response, reverse("mfa_challenge"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)
        self.assertEqual(self.client.post(reverse("mfa_challenge"), {"code": code}).status_code, 400)
        self.assertEqual(self.client.post(reverse("mfa_challenge"), {"code": recovery}).status_code, 302)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)
        security.refresh_from_db()
        self.assertEqual(len(security.recovery_hashes), 7)
        next_code = otp.at((int(time.time()) // 30 + 1) * 30)
        self.assertEqual(self.client.post(url, {"action": "disable", "password": "Example-Only-Password!83", "code": next_code}).status_code, 302)
        self.assertFalse(AccountSecurity.objects.filter(user=member.user).exists())

    @override_settings(REQUIRE_EMAIL_VERIFICATION=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_resend_invalidates_previous_activation(self):
        self.client.post(reverse("signup"), {
            "email": "resend@example.test", "organization": "Resend",
            "password1": "Example-Strong-Password!73", "password2": "Example-Strong-Password!73", "accept_terms": "on",
        })
        code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
        self.assertRedirects(self.client.post(reverse("resend_activation"), {"email": "resend@example.test"}), reverse("activate"))
        self.assertEqual(self.client.post(reverse("activate"), {"email": "resend@example.test", "code": code}).status_code, 400)
        self.assertEqual(self.client.post(reverse("resend_activation"), {"email": "missing@example.test"}).status_code, 302)
        self.assertEqual(len(mail.outbox), 2)

    @override_settings(REQUIRE_EMAIL_VERIFICATION=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_email_code_expiry_and_attempt_limit(self):
        from django.utils import timezone
        email = "expired@example.test"
        self.client.post(reverse("signup"), {"email": email, "organization": "Expiry", "password1": "Example-Strong-Password!73", "password2": "Example-Strong-Password!73", "accept_terms": "on"})
        activation = EmailActivation.objects.get(user__email=email)
        code = re.search(r"code is (\d{6})", mail.outbox[-1].body).group(1)
        self.assertEqual((activation.expires_at - activation.issued_at).total_seconds(), 600)
        self.assertNotIn(code, activation.token_hash)
        wrong = "000001" if code == "000000" else "000000"
        for _ in range(5):
            self.assertEqual(self.client.post(reverse("activate"), {"email": email, "code": wrong}).status_code, 400)
        self.assertEqual(self.client.post(reverse("activate"), {"email": email, "code": code}).status_code, 400)
        EmailActivation.objects.filter(pk=activation.pk).update(attempts=0, expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.client.post(reverse("activate"), {"email": email, "code": code}).status_code, 400)

    def test_cancel_and_expire_authenticator_enrollment(self):
        member = create_member("cancel@example.test", Organization.objects.create(name="Cancel MFA"))
        self.client.force_login(member.user)
        url = reverse("account_security")
        self.assertEqual(self.client.get(reverse("mfa_challenge")).status_code, 302)
        self.client.post(url, {"action": "begin", "password": "Example-Only-Password!83"})
        self.assertContains(self.client.post(url, {"action": "confirm", "code": "invalid"}), "Enter a current code")
        self.assertEqual(self.client.post(url, {"action": "cancel"}).status_code, 302)
        self.assertEqual(self.client.get(reverse("enrollment_qr")).status_code, 404)
        self.client.post(url, {"action": "begin", "password": "Example-Only-Password!83"})
        session = self.client.session
        session["mfa_enrollment"] = {**session["mfa_enrollment"], "expires": 0}
        session.save()
        self.assertEqual(self.client.get(reverse("enrollment_qr")).status_code, 404)
        self.assertContains(self.client.get(url), "Disabled")


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class ConcurrencyTests(TransactionTestCase):
    def test_ten_simultaneous_transitions(self):
        cache.clear()
        org = Organization.objects.create(name="Concurrent org")
        users = [create_member(f"user{i}@example.test", org) for i in range(10)]
        record = Record.objects.create(organization=org, kind="controls", title="Concurrent control", status="draft", owner=users[0].user, created_by=users[0].user)
        clients = [Client() for _ in users]
        for client, member in zip(clients, users):
            client.force_login(member.user)
        barrier = Barrier(len(clients))

        def submit(client):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                return client.post(reverse("transition", args=[record.pk]), {"status": "active", "version": 1}).status_code
            finally:
                connections["default"].close()

        with ThreadPoolExecutor(max_workers=len(clients)) as pool:
            results = list(pool.map(submit, clients))
        self.assertEqual(results.count(302), 1, results)
        self.assertEqual(results.count(409), 9, results)
        record.refresh_from_db()
        self.assertEqual(record.version, 2)
        self.assertEqual(record.event_set.count(), 1)


    def test_duplicate_worker_delivery_during_inspection(self):
        from .inspection import process_one

        org = Organization.objects.create(name="Inspection queue")
        actor = create_member("worker@example.test", org).user
        record = Record.objects.create(
            organization=org, kind="evidence", title="Quarterly review", status="submitted",
            created_by=actor, owner=actor,
        )
        data = b"Quarterly review"
        item = EvidenceFile.objects.create(
            record=record, filename="review.txt", content=data, size=len(data),
            sha256=hashlib.sha256(data).hexdigest(), scan_state="queued", extracted_text="",
        )
        started = ThreadEvent()
        resume = ThreadEvent()

        def inspect(artifact):
            started.set()
            self.assertTrue(resume.wait(timeout=15))
            return {"scan_state": "clean", "extracted_text": "Quarterly review"}

        def first_delivery():
            try:
                process_one(item.pk)
            finally:
                connections["default"].close()

        with patch("governance.inspection.inspect_content", side_effect=inspect) as processor:
            with ThreadPoolExecutor(max_workers=1) as pool:
                first = pool.submit(first_delivery)
                try:
                    self.assertTrue(started.wait(timeout=10))
                    process_one(item.pk)
                    item.refresh_from_db()
                    self.assertEqual(item.scan_state, "scanning")
                    self.assertEqual(item.extracted_text, "")
                    self.assertFalse(Event.objects.filter(organization=org).exists())
                finally:
                    resume.set()
                first.result(timeout=10)
            processor.assert_called_once()

        item.refresh_from_db()
        self.assertEqual((item.scan_state, item.attempts, item.retry_at), ("clean", 1, None))
        self.assertEqual(item.extracted_text, "Quarterly review")
        event = Event.objects.get(organization=org, action="Evidence scan")
        self.assertEqual(event.snapshot["record"], str(record.pk))
        self.assertTrue(verify_event(event))
