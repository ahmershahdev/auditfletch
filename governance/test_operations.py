import csv
import json
import os
from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from auditfletch import jobs
from . import inspection
from .forms import InviteForm, PolicyForm
from .models import Event, EvidenceFile, Organization, Record, WorkspacePolicy
from .operations import maintain
from .tests import create_member
from .workflows import verify_event


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class OperationsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org = Organization.objects.create(name="Test ledger")
        self.admin = create_member("admin@demo.test", self.org)
        self.user = self.admin.user
        self.client.force_login(self.user)

    def item(self, kind, title, **extra):
        return Record.objects.create(organization=self.org, kind=kind, title=title, created_by=self.user,
                                     owner=self.user, **extra)

    def test_replay_keeps_previous_deadline_rules(self):
        from .management.commands.sandbox_report import capture, summarize

        self.item("exceptions", "Rejected waiver", status="rejected",
                  due_date=timezone.localdate() - timedelta(days=1))
        receipt = capture(self.org)
        self.assertEqual(receipt["schema"], 2)
        self.assertEqual(receipt["results"]["Overdue work"], 0)
        legacy = {**receipt, "schema": 1}
        self.assertEqual(summarize(legacy)["Overdue work"], 1)

    def test_open_work_matches_register_reports_and_reminders(self):
        from .operations import alerts
        from .rules import evaluate

        yesterday = timezone.localdate() - timedelta(days=1)
        policy = self.item("policies", "Old policy", status="archived", due_date=yesterday)
        exception = self.item("exceptions", "Declined waiver", status="rejected", due_date=yesterday)
        evidence = self.item("evidence", "Needs another review", status="rejected", due_date=yesterday)
        self.assertFalse(policy.overdue)
        self.assertFalse(exception.overdue)
        self.assertTrue(evidence.overdue)
        dashboard = self.client.get(reverse("dashboard")).context
        self.assertEqual(list(dashboard["overdue"]), [evidence])
        assigned = self.client.get(reverse("workspace_search"), {"assigned": "me"})
        self.assertEqual(list(assigned.context["page"]), [evidence])
        work = next(rule for rule in evaluate(Record.objects.all()) if rule["title"] == "Overdue work")
        self.assertEqual(work["records"], [evidence])
        maintain(self.org.pk)
        self.assertEqual(alerts(self.admin).get().record, evidence)
        evidence.status = "accepted"
        evidence.save()
        self.assertFalse(alerts(self.admin).exists())

    def test_remediation_export_follows_current_assignment_and_closure(self):
        from .operations import alerts

        owner = create_member("control-owner@example.test", self.org, "owner")
        observer = create_member("observer@example.test", self.org, "observer")
        today = timezone.localdate()
        control = self.item("controls", "Account review", status="approved", framework="Quarterly access")
        self.item("controls", "Collect terminations", status="draft", framework=control.framework)
        risk = self.item("risks", "Delayed approval", related=control, status="mitigating", likelihood=4, impact=4)
        action = self.item("actions", "Inspect the backlog", status="in_progress", related=risk,
                           due_date=today - timedelta(days=3))
        report = self.client.get(reverse("reports"))
        self.assertContains(report, "1 of 2 approved")
        self.assertIn(action, report.context["aging"])
        self.assertNotIn(risk, report.context["aging"])
        self.assertContains(self.client.get(reverse("export"), {"template": "coverage"}), control.title)
        maintain(self.org.pk)
        self.assertEqual(alerts(self.admin).get().record, action)

        def open_items():
            response = self.client.get(reverse("export"), {"template": "remediation"})
            self.assertEqual(response.status_code, 200)
            return [row["Title"] for row in csv.DictReader(StringIO(response.content.decode()))]

        self.client.force_login(owner.user)
        self.assertEqual(open_items(), [])
        action.owner = owner.user
        action.save(update_fields=["owner"])
        maintain(self.org.pk)
        self.assertEqual(open_items(), [action.title])
        self.assertEqual(alerts(owner).get().record, action)
        self.assertEqual(alerts(self.admin).get().recipient, owner.user)

        self.client.force_login(observer.user)
        self.assertEqual(open_items(), [action.title])
        self.assertFalse(alerts(observer).exists())
        action.status = "closed"
        action.save(update_fields=["status"])
        self.assertEqual(open_items(), [])
        self.assertFalse(alerts(owner).exists())
        self.assertFalse(alerts(self.admin).exists())
        self.assertNotIn(action, self.client.get(reverse("reports")).context["aging"])

    def test_manager_alerts_are_current_and_limited_to_their_workspace(self):
        from .operations import alerts
        from .models import Reminder

        today = timezone.localdate()
        owner = create_member("policy@demo.test", self.org, "policy")
        other = create_member("elsewhere@demo.test", Organization.objects.create(name="Elsewhere"))
        policy = self.item("policies", "Annual access rules", status="approved", review_days=30, due_date=today)
        policy.owner = owner.user
        policy.save()
        maintain(self.org.pk)
        maintain(self.org.pk)
        self.assertEqual(Reminder.objects.count(), 1)
        self.assertEqual(alerts(other).count(), 0)
        self.assertEqual(alerts(owner).count(), 1)
        self.assertContains(self.client.get(reverse("dashboard")), owner.user.username)
        self.assertEqual(alerts(self.admin).get().record, policy)
        policy.owner = self.user
        policy.save()
        self.assertFalse(alerts(self.admin).exists())
        self.assertFalse(alerts(owner).exists())

    def test_two_policy_cycles_keep_review_and_attestations_distinct(self):
        from .models import Decision
        from .workflows import available_transitions
        policy = create_member("policy@demo.test", self.org, "policy")
        reviewer = create_member("independent@demo.test", self.org, "reviewer")
        WorkspacePolicy.objects.create(organization=self.org, revision=1, independent_review=True)
        record = self.item("policies", "Access policy", status="draft", review_days=30)
        record.created_by = policy.user
        record.owner = policy.user
        record.save()
        endpoint = reverse("transition", args=[record.pk])
        for cycle in (1, 2):
            self.client.force_login(policy.user)
            self.assertEqual(self.client.post(endpoint, {"status": "review", "version": record.version}).status_code, 302)
            record.refresh_from_db()
            self.assertEqual(self.client.post(endpoint, {"status": "approved", "version": record.version}).status_code, 403)
            self.client.force_login(reviewer.user)
            self.assertEqual(self.client.post(endpoint, {"status": "approved", "version": record.version}).status_code, 302)
            record.refresh_from_db()
            self.assertEqual(record.due_date, timezone.localdate() + timedelta(days=30))
            self.assertEqual(available_transitions(policy, record), ["review"])
            self.assertIn("archived", available_transitions(reviewer, record))
            self.client.force_login(policy.user)
            for _ in range(2):
                response = self.client.post(reverse("attest", args=[record.pk]), {"version": record.version})
                self.assertEqual(response.status_code, 302)
            self.assertEqual(Decision.objects.filter(record=record, action="attested").count(), cycle)
        self.assertEqual(list(Decision.objects.filter(action="approved").order_by("version").values_list(
            "version", flat=True)), [3, 5])

    def test_sandbox_delivers_once_and_replays_earlier_rules(self):
        import io
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from django.core.management.base import CommandError
        from .rules import evaluate
        from .workflows import record_event

        risk = self.item("risks", "Private incident", likelihood=3, impact=4, status="open")
        record_event(risk, self.user, "Opened")
        old = WorkspacePolicy.objects.create(organization=self.org, revision=1, risk_threshold=12)
        rows = Record.objects.filter(organization=self.org)
        self.assertEqual(evaluate(rows, 12)[-1]["count"], 1)
        with TemporaryDirectory() as temp:
            export = Path(temp) / "aggregate.json"

            def dispatch(*args, org=self.org):
                output = io.StringIO()
                call_command("sandbox_report", str(org.pk), str(export), *args, stdout=output)
                return json.loads(output.getvalue())

            original = dispatch()
            self.assertEqual(original["revision"], old.revision)
            self.assertEqual(original["results"]["High exposure"], 1)
            self.assertNotIn(risk.title, str(export.read_bytes()))
            with self.assertRaises(CommandError):
                dispatch()
            WorkspacePolicy.objects.create(organization=self.org, revision=2, risk_threshold=16)
            self.assertEqual(evaluate(rows, 16)[-1]["count"], 0)
            risk.status = "mitigated"
            risk.save()
            record_event(risk, self.user, "Updated")
            self.assertEqual(dispatch("--verify"), original)
            other = Organization.objects.create(name="Different ledger")
            with self.assertRaisesMessage(CommandError, "Wrong workspace"):
                dispatch("--verify", org=other)
            raw = export.read_bytes()
            payload = json.loads(raw)
            payload["results"].clear()
            export.write_text(json.dumps(payload))
            with self.assertRaisesMessage(CommandError, "delivered totals"):
                dispatch("--verify")
            export.write_text("{}")
            with self.assertRaisesMessage(CommandError, "unauthenticated"):
                dispatch("--verify")
            export.write_bytes(raw)
            Event.objects.filter(organization=self.org).update(action="Changed")
            with self.assertRaisesMessage(CommandError, "History verification"):
                dispatch("--verify")

    def test_rule_totals_use_all_matches_but_display_only_ten_records(self):
        from .rules import evaluate

        Record.objects.bulk_create([
            Record(organization=self.org, kind="risks", title=f"Risk {i}", owner=self.user,
                   created_by=self.user, likelihood=5, impact=4)
            for i in range(12)
        ])
        check = evaluate(Record.objects.filter(organization=self.org), 20)[-1]
        self.assertEqual(check["count"], 12)
        self.assertEqual(len(check["records"]), 10)

    def test_empty_report_and_truncated_history(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from django.core.management.base import CommandError
        from .workflows import team_event

        with TemporaryDirectory() as folder:
            team_event(self.org, self.user, "Scheduled", {})
            path = str(Path(folder) / "checkpoint.json")
            call_command("sandbox_report", str(self.org.pk), path)
            Event.objects.filter(organization=self.org).delete()
            with self.assertRaisesMessage(CommandError, "missing part"):
                call_command("sandbox_report", str(self.org.pk), path, "--verify")

    def test_retention_respects_closure_references_and_policy(self):
        from hashlib import sha256

        WorkspacePolicy.objects.create(organization=self.org, revision=1, retention_days=30)
        request = self.item("requests", "Old request", status="closed")
        cutoff = timezone.now() - timedelta(days=40)
        Record.objects.filter(pk=request.pk).update(updated_at=cutoff)
        for n in range(2):
            evidence = self.item("evidence", f"Review {n}", related=request, status="accepted")
            content = f"Item {n}".encode()
            EvidenceFile.objects.create(record=evidence, filename="test.txt", content=content, size=len(content),
                                         extracted_text=content.decode(), fields={"id": n},
                                         sha256=sha256(content).hexdigest(), scan_state="clean")
        self.item("actions", "Protected proof", closure_proof=evidence)
        call_command("maintain_workspace")
        maintain(self.org.pk)
        self.assertEqual(EvidenceFile.objects.get(scan_state="purged").extracted_text, "")
        self.assertEqual(EvidenceFile.objects.get(scan_state="clean").extracted_text, "Item 1")
        self.assertEqual(Event.objects.count(), 1)
        self.assertTrue(verify_event(Event.objects.get()))

    @override_settings(DEBUG=True)
    def test_restore_gate_requires_retention_before_reopening(self):
        import hashlib
        from pathlib import Path
        from runpy import run_path

        verifier = Path(__file__).parents[1] / "scripts" / "verify_restore.py"
        WorkspacePolicy.objects.create(organization=self.org, revision=1, retention_days=30)
        request = self.item("requests", "Completed request", status="closed")
        artifact = self.item("evidence", "Sample export", status="accepted", related=request)
        payload = b"Example"
        entry = EvidenceFile.objects.create(
            record=artifact, filename="sample.txt", content=payload, size=len(payload),
            scan_state="clean", extracted_text="Example", fields={"example": "1"},
            sha256=hashlib.sha256(payload).hexdigest(),
        )
        run_path(str(verifier))
        Record.objects.filter(pk=request.pk).update(updated_at=timezone.now()-timedelta(days=31))
        with self.assertRaisesMessage(ValueError, "maintenance"):
            run_path(str(verifier))
        maintain(self.org.pk)
        run_path(str(verifier))
        EvidenceFile.objects.filter(pk=entry.pk).update(fields={"old": "data"})
        with self.assertRaisesMessage(ValueError, "still contains data"):
            run_path(str(verifier))

    def test_bulk_deadline_boundary(self):
        from .models import Reminder
        due = timezone.localdate() - timedelta(days=1)
        Record.objects.bulk_create([
            Record(kind="controls", status="draft", title=f"Task {i}", organization=self.org,
                   owner=self.user, created_by=self.user, due_date=due)
            for i in range(101)
        ])
        jobs.update_workspace(self.org.pk)
        jobs.update_workspace(self.org.pk)
        self.assertEqual(Reminder.objects.count(), 101)
        with patch.object(jobs.update_workspace, "delay") as update:
            jobs.schedule()
            update.assert_called_once_with(self.org.pk)

    def test_disposable_and_directory_limits(self):
        for email in ["person@mailinator.com", "person@eu.mailinator.com"]:
            self.assertFalse(InviteForm({"email": email, "role": "owner"}).is_valid())
        valid = {"revision": 0, "risk_threshold": 25, "retention_days": 30}
        for value in [" A \n\n a", "a / b / c", "a / b / c / d / e / f"]:
            self.assertTrue(PolicyForm({**valid, "departments": value}).is_valid())
        for value in ["x" * 81, "a//b", "a/b/c/d/e/f/g", "x" * 78 + "/b"]:
            self.assertFalse(PolicyForm({**valid, "departments": value}).is_valid())
        self.assertEqual(self.client.post(reverse("policy_settings"), {"revision": 0}).status_code, 200)

    def test_membership_boundaries(self):
        member = create_member("other@demo.test", self.org, "contributor")
        url = reverse("change_member", args=[member.pk])
        self.assertEqual(self.client.post(url, {"action": "enable"}).status_code, 400)
        self.assertEqual(self.client.post(url, {"action": "undefined"}).status_code, 400)
        self.assertEqual(self.client.post(reverse("appeal"), {}).status_code, 400)
        self.assertEqual(self.client.post(reverse("appeal"), {"email": "absent@demo.test", "appeal": "Review"}).status_code, 302)
        with patch("governance.views.human_check", return_value=False):
            self.assertEqual(self.client.post(reverse("appeal"), {}).status_code, 429)
        self.assertContains(self.client.get(reverse("export"), {"template": "remediation"}), "Title")
        record = self.item("controls", "Not assigned", status="draft")
        self.client.force_login(member.user)
        self.assertEqual(self.client.post(reverse("inspection_retry", args=[record.pk])).status_code, 403)
        self.assertNotContains(self.client.get(reverse("export")), record.title)
        self.assertEqual(self.client.get(reverse("export"), {"template": "sandbox"}).status_code, 403)
        self.assertEqual(self.client.get(reverse("audit_export")).status_code, 403)
        self.assertEqual(self.client.post(reverse("attest", args=[record.pk])).status_code, 409)
        self.client.force_login(self.user)
        self.assertEqual(self.client.post(reverse("inspection_retry", args=[record.pk])).status_code, 409)

    @override_settings(EVIDENCE_MODE="isolated")
    def test_isolation_contract(self):
        from .forms import RecordForm
        control = self.item("controls", "Control", status="active")
        request = self.item("requests", "Request", related=control)
        data = {"title": "Receipt", "owner": self.user.pk, "related": request.pk}
        for name in ("test.pdf", "test.png", "test.txt"):
            form = RecordForm(data, {"upload": SimpleUploadedFile(name, b"Example")}, member=self.admin, kind="evidence")
            self.assertEqual(form.is_valid(), name != "test.pdf", form.errors)
        self.client.post(reverse("record_new", args=["evidence"]), {
            **data, "upload": SimpleUploadedFile("receipt.png", b"Example"),
        })
        artifact = EvidenceFile.objects.get()
        with patch.object(jobs.scan, "delay") as scan:
            jobs.dispatch()
            scan.assert_called_once_with(artifact.pk)
        with patch.object(inspection, "process_one") as worker:
            jobs.scan(artifact.pk)
            worker.assert_called_once_with(artifact.pk)
        EvidenceFile.objects.update(content=b"changed")
        jobs.scan(artifact.pk)
        artifact.refresh_from_db()
        self.assertEqual(artifact.scan_state, "invalid")
        self.assertNotIn("invalid", inspection.readable_states())
        self.assertFalse(inspection.pending_files().exists())
        self.assertEqual(self.client.get(reverse("download", args=[artifact.record_id])).status_code, 409)
        response = self.client.get(reverse("record_detail", args=[artifact.record_id]))
        self.assertNotContains(response, "Extracted text")
        self.assertNotContains(response, "Download receipt.png")

    @patch.dict(os.environ, {"PROCESSOR_URL": "http://processor:8080/inspect", "INSPECTION_KEY": "mock-key"})
    @patch("governance.inspection.HTTPConnection")
    def test_response_validation(self, connection):
        client = connection.return_value
        response = client.getresponse.return_value
        artifact = EvidenceFile(filename="test.json", content=b"{}")
        response.status = 503
        with self.assertRaises(OSError):
            inspection.inspect_content(artifact)
        response.status = 200
        response.read.return_value = b"[]"
        with self.assertRaises(ValueError):
            inspection.inspect_content(artifact)
        for state in ("blocked", "invalid"):
            response.read.return_value = json.dumps({"state": state}).encode()
            self.assertEqual(inspection.inspect_content(artifact), {"scan_state": state})
        clean = {"state": "clean", "text": "ok", "confidence": 100, "fields": {"Id": "3"}}
        for bad in ({"state": "unexpected"}, {"text": ""}, {"text": 9}, {"text": "\0"},
                    {"fields": []}, {"fields":{"field":{}}}, {"fields":{"":1}},
                        {"fields":{str(i): i for i in range(41)}}, {"confidence": True}, {"confidence": 150}):
            response.read.return_value = json.dumps({**clean, **bad}).encode()
            with self.assertRaises(ValueError):
                inspection.inspect_content(artifact)
        response.read.return_value = json.dumps(clean).encode()
        self.assertEqual(inspection.inspect_content(artifact)["fields"], {"Id": "3"})
        client.close.assert_called()


    def test_vendor_mail_failure_and_alternatives(self):
        from django.core.mail import EmailMultiAlternatives
        from .mail import ResendBackend

        email = EmailMultiAlternatives("Review", "Plain", to=["demo@example.test"],
            reply_to=["reply@example.test"], cc=["copy@example.test"], bcc=["archive@example.test"])
        email.attach_alternative("calendar", "text/calendar")
        email.attach_alternative("<p>Review</p>", "text/html")
        with patch("governance.mail.urlopen") as send:
            result = send.return_value.__enter__.return_value
            result.status = 202
            result.read.return_value = b'{"id":"queued"}'
            adapter = ResendBackend()
            self.assertEqual(adapter.send_messages([EmailMultiAlternatives(), email]), 1)
            data = json.loads(send.call_args.args[0].data)
            self.assertEqual(data["html"], "<p>Review</p>")
            self.assertEqual(data["reply_to"], email.reply_to)
            result.status = 400
            with self.assertRaises(OSError):
                adapter.send_messages([email])
            send.side_effect = TimeoutError
            self.assertEqual(ResendBackend(fail_silently=True).send_messages([email]), 0)

    def test_review_action_and_proof_validation(self):
        from .operations import decision_error
        policy = WorkspacePolicy(organization=self.org, revision=1, require_proof=True)
        item = self.item("actions", "Close")
        self.assertTrue(decision_error(item, "closed", self.user, policy, ""))
        item.closure_proof = self.item("controls", "Invalid type")
        self.assertTrue(decision_error(item, "closed", self.user, policy, ""))
        item.closure_proof = self.item("evidence", "Not scanned", status="accepted")
        EvidenceFile.objects.create(record=item.closure_proof, filename="test.txt", content=b"body",
                                    extracted_text="", sha256="0"*64, size=4, scan_state="clean")
        self.assertTrue(decision_error(item, "closed", self.user, policy, ""))
        exception = self.item("exceptions", "Expired waiver", due_date=timezone.localdate())
        self.assertTrue(decision_error(exception, "approved", self.user, policy, ""))
        self.assertEqual(self.client.post(reverse("transition", args=[item.pk]), {
            "status": "in_progress", "version": item.version, "note": "A" * 501,
        }).status_code, 400)

    def test_verification_policy_and_recovery_code_limits(self):
        from .identity import locked_code, send_code, valid_counter
        from .models import PasswordRecovery
        for bad in ["abc123", "100", "0000000", "??????"]:
            self.assertIsNone(valid_counter("unused", bad))
        self.assertFalse(send_code(self.user, "activate"))
        self.assertIsNone(locked_code(self.user, "activate", "444444"))
        self.assertIsNone(locked_code(self.user, "reset", "444444"))
        with patch("governance.identity.rate_count", return_value=5):
            self.assertFalse(send_code(self.user, "reset"))
        challenge = PasswordRecovery.objects.create(user=self.user, token_hash="expired",
            expires_at=timezone.now() - timedelta(minutes=1))
        self.assertIsNone(locked_code(self.user, "reset", "444444"))
        challenge.expires_at = timezone.now() + timedelta(minutes=1)
        challenge.save()
        for invalid in ("0", "a12345", "??????", "000001", "100000", "200000"):
            self.assertIsNone(locked_code(self.user, "reset", invalid))
        challenge.refresh_from_db()
        self.assertEqual(challenge.attempts, 5)
        for page in ["activate", "resend_activation", "password_reset", "password_reset_confirm"]:
            self.assertEqual(self.client.get(reverse(page)).status_code, 200)
        with patch("governance.identity.human_check", return_value=False):
            for page in ("resend_activation", "password_reset"):
                self.assertEqual(self.client.post(reverse(page), {}).status_code, 400)
        self.assertEqual(self.client.post(reverse("activate"), {}).status_code, 400)
        self.assertEqual(self.client.get(reverse("api_records"), {"page": -1}).status_code, 200)



    def test_expired_lease_does_not_restore_a_purged_file(self):
        from hashlib import sha256

        record = self.item("evidence", "Race", status="submitted")
        item = EvidenceFile.objects.create(record=record, filename="sample.txt", content=b"sample",
            extracted_text="", size=6, sha256=sha256(b"sample").hexdigest(), scan_state="queued")

        def purge(artifact):
            EvidenceFile.objects.filter(pk=artifact.pk).update(scan_state="purged", content=b"", retry_at=None)
            return {"scan_state": "clean", "extracted_text": "sample"}

        with patch("governance.inspection.inspect_content", side_effect=purge):
            inspection.process_one(item.pk)
        item.refresh_from_db()
        self.assertEqual(item.scan_state, "purged")
        self.assertFalse(item.extracted_text)
        self.assertFalse(Event.objects.exists())


    def test_checklist_needs_checks_and_observations(self):
        from .operations import decision_error

        policy = WorkspacePolicy(organization=self.org, revision=1)
        audit = self.item("audits", "Fieldwork", checklist="[x] Identity", sample="A23 / observed")
        self.assertEqual(decision_error(audit, "closed", self.user, policy, ""), "")
        audit.checklist = "[x] Test A\n[ ] Test B"
        self.assertTrue(decision_error(audit, "closed", self.user, policy, ""))
        audit.checklist = " "
        self.assertTrue(decision_error(audit, "closed", self.user, policy, ""))


    def test_audit_observer_can_inspect_but_cannot_mutate(self):
        self.item("controls", "Independently reviewed", status="approved")
        item = self.item("controls", "Open assignment", status="draft")
        observer = create_member("readonly@example.test", self.org, "observer")
        self.client.force_login(observer.user)
        self.assertContains(self.client.get(reverse("export")), item.title)
        self.assertContains(self.client.get(reverse("reports")), reverse("audit_export"))
        self.assertEqual(self.client.get(reverse("audit_export")).status_code, 200)
        self.assertTrue(self.client.get(reverse("export"), {"template": "sandbox"}).json()["sandbox"])
        self.assertEqual(self.client.get(reverse("record_new", args=["audits"])).status_code, 403)
        self.assertEqual(self.client.post(reverse("transition", args=[item.pk]),
                                         {"version": item.version, "status": "active"}).status_code, 403)
        self.assertEqual(self.client.post(reverse("attest", args=[item.pk])).status_code, 403)
        self.assertFalse(Event.objects.exists())


    def test_exception_expiry_date_must_be_in_the_future(self):
        from .forms import RecordForm

        parent = self.item("controls", "Linked access control", status="active")
        data = {"title": "Temporary waiver", "description": "Weekly review", "related": parent.pk,
                "owner": self.user.pk, "due_date": timezone.localdate()}
        form = RecordForm(data, member=self.admin, kind="exceptions")
        self.assertIn("due_date", form.errors)
        self.assertIn("future", str(form.errors["due_date"]))
