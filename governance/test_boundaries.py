import os
import runpy
import secrets
from datetime import timedelta
from io import BytesIO, StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import pyotp
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.http import Http404, HttpResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import identity, inspection, views
from .antibot import human_check
from .forms import RecordForm, SignupForm
from .inspection import process_one
from .middleware import SecurityHeaders, rate_count
from .models import AccountSecurity, Event, EvidenceFile, Invitation, Organization, Record, WorkspacePolicy
from .tests import create_member
from .workflows import available_transitions, event_signature


class StartupTests(SimpleTestCase):
    def load_configuration(self, **env):
        with patch.dict(os.environ, env, clear=True):
            return runpy.run_path(str(Path(__file__).absolute().parent.parent / "auditfletch" / "settings.py"))

    def test_required_production_components(self):
        from auditfletch.wsgi import application
        self.assertTrue(callable(application))
        env = {}
        for key, value, message in [
            ("DJANGO_SECRET_KEY", "insecure", "DJANGO_SECRET_KEY"),
            ("DJANGO_SECRET_KEY", secrets.token_urlsafe(64), "strong"),
            ("SITE_URL", "https://example.test", "HTTPS"),
            ("POSTGRES_HOST", "db", "PostgreSQL"),
            ("REDIS_URL", "redis://redis:6379", "REDIS_URL"),
            ("RESEND_API_KEY", "synthetic", "RESEND_API_KEY"),
            ("RECAPTCHA_MODE", "v3", "reCAPTCHA"),
        ]:
            if key == "SITE_URL":
                env[key] = "http://example.test"
            if key == "RECAPTCHA_MODE":
                env[key] = "unknown"
            with self.subTest(message=message), self.assertRaisesRegex(ImproperlyConfigured, message):
                self.load_configuration(**env)
            env[key] = value
            if key == "POSTGRES_HOST":
                env.update(POSTGRES_USER="test", POSTGRES_DB="test", POSTGRES_PASSWORD="test")
        with self.assertRaisesRegex(ImproperlyConfigured, "keys"):
            self.load_configuration(**env)
        env.update(RECAPTCHA_SITE_KEY="public", RECAPTCHA_SECRET_KEY="test", TRUST_HTTPS_PROXY="1")
        config = self.load_configuration(**env)
        with self.assertRaisesRegex(ImproperlyConfigured, "v2 keys"):
            self.load_configuration(**{**env, "RECAPTCHA_MODE": "adaptive"})
        adaptive = self.load_configuration(
            **{**env, "RECAPTCHA_MODE": "adaptive", "RECAPTCHA_V2_SITE_KEY": "checkbox", "RECAPTCHA_V2_SECRET_KEY": "test"}
        )
        self.assertEqual(adaptive["RECAPTCHA_MODE"], "adaptive")
        self.assertTrue(config["SESSION_COOKIE_SECURE"])
        self.assertEqual(config["EVIDENCE_MODE"], "isolated")
        with self.assertRaisesRegex(ImproperlyConfigured, "isolated"):
            self.load_configuration(**env, EVIDENCE_MODE="local")

    def test_local_key_reuse(self):
        with TemporaryDirectory() as folder, patch.object(Path, "resolve", return_value=Path(folder)/"pkg"/"settings.py"):
            first = self.load_configuration(DJANGO_DEBUG="1")
            next_run = self.load_configuration(DJANGO_DEBUG="1")
            self.assertEqual(first["SECRET_KEY"], next_run["SECRET_KEY"])
            self.assertGreaterEqual(len(first["SECRET_KEY"]), 50)

    @override_settings(RECAPTCHA_MODE="v2")
    def test_malformed_provider_response(self):
        factory = RequestFactory()
        self.assertFalse(human_check(factory.post("/"), "signup"))
        with patch("governance.antibot.urlopen", return_value=BytesIO(b"[]")):
            self.assertFalse(human_check(factory.post("/", {"g-recaptcha-response": "test"}), "signup"))

    def test_static_cache_and_expired_counter(self):
        factory = RequestFactory()
        response = SecurityHeaders(lambda req: HttpResponse(headers={"Cache-Control": "public"}))(factory.get("/static/logo.svg"))
        self.assertEqual(response["Cache-Control"], "public")
        with patch("governance.middleware.cache.incr", side_effect=[ValueError(), 1]):
            self.assertEqual(rate_count("expiry", "counter", 60), 1)
        with self.assertRaises(Http404):
            views.discover(factory.get("/"), "unused")
        self.assertEqual(views.not_found(factory.get("/unknown"), Http404()).status_code, 404)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
                   REQUIRE_EMAIL_VERIFICATION=False, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class BoundaryTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org = Organization.objects.create(name="Example")
        self.member = create_member("owner@demo.test", self.org)
        self.user = self.member.user
        self.client.force_login(self.user)
        self.control = Record.objects.create(organization=self.org, title="Annual review", kind="controls",
            status="draft", owner=self.user, created_by=self.user)
        self.data = {"title": "New", "owner": self.user.pk, "description": "Annual control"}

    def test_search_suggestions_follow_workspace_and_assignment(self):
        other = Organization.objects.create(name="Other workspace")
        now = timezone.now()
        records = (
            (self.org, "Annual review", "draft"),
            (self.org, "Access & privacy", "draft"),
            (self.org, "Archived work", "archived"),
            (other, "Separate workspace", "draft"),
        )
        for index, (org, title, status) in enumerate(records):
            record = Record.objects.create(
                organization=org, title=title, kind="controls", status=status,
                owner=self.user, created_by=self.user,
            )
            Record.objects.filter(pk=record.pk).update(updated_at=now + timedelta(seconds=index))
        overview = self.client.get(reverse("dashboard"))
        self.assertEqual(overview.context["suggestions"], ["Archived work", "Access & privacy", "Annual review"])
        assigned = self.client.get(reverse("workspace_search"), {"assigned": "me"})
        self.assertEqual(assigned.context["suggestions"], ["Access & privacy", "Annual review"])
        self.assertContains(assigned, "?q=Access%20%26%20privacy&amp;assigned=me")

    def test_live_suggestions_by_reference_and_title(self):
        self.control.reference = "RT-22"
        self.control.save()
        search = reverse("workspace_search")
        self.assertContains(self.client.get(search, {"suggest": "1", "q": "rt-2"}), ">RT-22</a>")
        self.assertContains(self.client.get(search, {"suggest": "1", "q": "rev"}), ">Annual review</a>")
        self.assertContains(self.client.get(search, {"suggest": "1", "q": "unrelated"}), "No matches")
        self.control.status = "archived"
        self.control.save()
        self.assertContains(self.client.get(search, {"suggest": "1", "assigned": "me"}), "Search all workspace")
        Record.objects.filter(organization=self.org).delete()
        self.assertContains(self.client.get(reverse("dashboard")), "Example searches")
        self.assertContains(self.client.get(search), "Example searches")

    def test_search_assignment_and_record_edit(self):
        self.assertEqual(str(self.org), self.org.name)
        initial = self.client.get(reverse("workspace_search"))
        self.assertEqual(initial.context["page"].paginator.count, 0)
        self.assertContains(initial, 'aria-describedby="search-help"')
        self.assertContains(self.client.get(reverse("workspace_search"), {"assigned": "me"}), "Annual review")
        self.assertEqual(self.client.get(reverse("record_list", args=["evidence"]), {"q": "2026"}).status_code, 200)
        self.assertEqual(self.client.get(reverse("record_new", args=["missing"])).status_code, 404)
        self.assertEqual(self.client.get(reverse("record_new", args=["requests"]), {"related": self.control.pk}).status_code, 200)
        result = self.client.post(reverse("record_edit", args=[self.control.pk]), {**self.data, "version": self.control.version})
        self.assertEqual(result.status_code, 302)
        self.control.refresh_from_db()
        self.assertEqual(self.control.title, "New")
        self.assertEqual(self.control.version, 2)
        with patch("governance.views.current_policy", return_value=WorkspacePolicy(revision=2)):
            self.assertEqual(self.client.post(reverse("record_new", args=["controls"]), self.data).status_code, 409)
        self.assertEqual(self.client.get(reverse("signup")).status_code, 302)
        self.assertEqual(self.client.get(reverse("workspace_search"), {"assigned": "me", "q": "New"}).status_code, 200)
        self.assertEqual(self.client.post(reverse("appeal"), {"email": self.user.email, "appeal": "Please review"}).status_code, 302)

    def test_stale_permissions_at_lock(self):
        original = self.member.access_revision
        with patch("governance.views.lock_workspace", return_value=False):
            for view, args, fields in [
                ("transition", [self.control.pk], {}), ("record_new", ["controls"], self.data),
                ("team", [], {"email": "revision@demo.test", "role": "reviewer"}),
                ("revoke_invite", [1], {}),
                ("attest", [self.control.pk], {}), ("change_member", [self.member.pk], {}),
                ("policy_settings", [], {"revision": 0, "risk_threshold": 10}),
            ]:
                with self.subTest(view=view):
                    self.assertEqual(self.client.post(reverse(view, args=args), fields).status_code, 403)
        request = RequestFactory().post("/")
        request.member = self.member
        request.session = {"access_revision": original + 1}
        self.assertFalse(views.lock_workspace(request))
        self.assertFalse(Event.objects.exists())

    def test_invalid_period_and_expiry(self):
        for dates in ({"period_start": "2025-11-03"}, {"period_start": "2025-11-03", "period_end": "2025-01-01"}):
            form = RecordForm({**self.data, **dates}, kind="evidence", member=self.member)
            self.assertIn("period_end", form.errors)
        form = RecordForm({**self.data, "related": self.control.pk, "due_date": timezone.localdate()},
                          kind="exceptions", member=self.member)
        self.assertIn("due_date", form.errors)
        form = RecordForm({**self.data, "related": self.control.pk, "due_date": timezone.localdate()+timedelta(days=3)},
                          kind="exceptions", member=self.member)
        self.assertTrue(form.is_valid(), form.errors)
        form = RecordForm({**self.data, "sample": "Example"}, kind="audits", member=self.member)
        self.assertIn("checklist", form.errors)
        self.assertEqual(self.client.post(reverse("record_new",args=["policies"]),
                        {**self.data, "related": self.control.pk}).status_code, 302)
        form = RecordForm(self.data, {"upload": SimpleUploadedFile("empty.txt", b"  ")}, kind="evidence", member=self.member)
        self.assertIn("upload", form.errors)

    def test_missing_workspace_and_review_role(self):
        role = create_member("observer@demo.test", self.org, "contributor")
        self.assertEqual(available_transitions(role, self.control), [])
        self.client.force_login(role.user)
        self.assertEqual(self.client.post(reverse("change_member", args=[role.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("revoke_invite", args=[999])).status_code, 403)
        account = get_user_model().objects.create_user(username="standalone@example.test")
        self.client.force_login(account)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 404)
        self.assertEqual(self.client.get(reverse("account_security")).status_code, 404)
        self.assertEqual(self.client.get(reverse("api_records")).status_code, 403)
        event = Event(organization=self.org, record=self.control, actor=self.user, action="Imported", signature_version=1)
        before = event_signature(event)
        event.previous_signature = "old"
        self.assertEqual(before, event_signature(event))

    def test_record_recheck_and_revocation(self):
        from . import forms
        audit = Record.objects.create(kind="audits", title="Closed", organization=self.org,
            created_by=self.user, owner=self.user, status="closed")
        original = forms.RecordForm.is_valid

        def resolve_parent(form):
            valid = original(form)
            Record.objects.filter(pk=audit.pk).update(status="closed")
            return valid

        Record.objects.filter(pk=audit.pk).update(status="in_progress")
        with patch.object(forms.RecordForm, "is_valid", resolve_parent):
            result = self.client.post(reverse("record_new", args=["findings"]), {
                **self.data, "related": audit.pk, "severity": "medium",
            })
        self.assertIn("related", result.context["form"].errors)
        self.assertFalse(Record.objects.filter(kind="findings").exists())
        risk = Record.objects.create(kind="risks", title="Open", organization=self.org,
            created_by=self.user, owner=self.user, status="open")
        evidence = Record.objects.create(kind="evidence", title="Accepted", organization=self.org,
            created_by=self.user, owner=self.user, status="accepted")
        artifact = EvidenceFile.objects.create(record=evidence, filename="item.txt", content=b"data",
            size=4, sha256="0"*64, extracted_text="data", scan_state="clean")
        data = {**self.data, "related": risk.pk, "severity": "medium", "closure_proof": evidence.pk}
        url = reverse("record_new", args=["actions"])
        self.assertEqual(self.client.post(url, data).status_code, 302)
        original = forms.RecordForm.is_valid

        def change_status(form):
            ok = original(form)
            Record.objects.filter(pk=evidence.pk).update(status="rejected")
            return ok

        with patch.object(forms.RecordForm, "is_valid", change_status):
            self.assertEqual(self.client.post(url, data).status_code, 409)
        with patch.object(inspection, "inspect_content", return_value={"scan_state": "invalid"}):
            EvidenceFile.objects.filter(pk=artifact.pk).update(scan_state="queued", retry_at=None)
            process_one(artifact.pk)
        self.assertEqual(self.client.get(reverse("download", args=[evidence.pk])).status_code, 409)

    def test_enrollment_and_challenge_expiry(self):
        from .identity import consume_code
        self.assertFalse(consume_code(self.user, "test"))
        password = "Example-Only-Password!83"
        url = reverse("account_security")
        self.client.post(url, {"action": "begin", "password": password})
        secret = self.client.session["mfa_enrollment"]["secret"]
        code = pyotp.TOTP(secret).now()
        def concurrent_enrollment(*args):
            AccountSecurity.objects.create(user=self.user,
                encrypted_secret=identity.cipher().encrypt(secret.encode()).decode())
            return 1

        with patch("governance.identity.valid_counter", side_effect=concurrent_enrollment):
            self.assertRedirects(self.client.post(url, {"action": "confirm", "code": code}), url)
        self.assertEqual(AccountSecurity.objects.filter(user=self.user).count(), 1)
        self.assertFalse(consume_code(self.user, "0"*65))
        self.assertContains(self.client.post(url, {"action": "disable"}), "Incorrect password")
        self.assertContains(self.client.post(url, {"action": "disable", "password": password, "code":"bad"}), "Invalid or used")
        self.assertEqual(self.client.post(url, {"action":"cancel"}).status_code, 302)
        self.assertEqual(self.client.post(url, {}).status_code, 200)
        self.client.logout()
        challenge = reverse("mfa_challenge")
        credentials = {"password": password, "username": self.user.username}
        self.client.post(reverse("login"), credentials)
        with patch("governance.identity.rate_count", return_value=11):
            self.assertEqual(self.client.post(challenge, {}).status_code, 429)
        session = self.client.session
        pending = session["mfa_challenge"]
        pending["auth_hash"] = "stale"
        session["mfa_challenge"] = pending
        session.save()
        self.assertRedirects(self.client.get(challenge), reverse("login"))
        self.client.post(reverse("login"), credentials)
        with patch("governance.identity.consume_code", return_value=True):
            self.assertRedirects(self.client.post(challenge, {}), reverse("dashboard"))

        self.client.logout()
        cache.clear()
        self.client.post(reverse("login"), credentials)
        session = self.client.session
        pending = session["mfa_challenge"]
        pending["target"] = ""
        session["mfa_challenge"] = pending
        session.save()
        with patch("governance.identity.consume_code", return_value=True):
            self.assertRedirects(self.client.post(challenge, {}), reverse("dashboard"))

    def test_code_refresh_and_password_feedback(self):
        self.client.logout()
        self.assertRedirects(self.client.get("/account/activate/unused/"), reverse("resend_activation"))
        self.assertRedirects(self.client.get("/account/password/reset/old/link/"), reverse("password_reset"))
        with patch("governance.identity.rate_count", return_value=16):
            for view in ("activate", "password_reset_confirm"):
                self.assertEqual(self.client.post(reverse(view), {"email": self.user.email}).status_code, 429)
        self.user.set_unusable_password()
        self.user.save()
        self.assertEqual(self.client.post(reverse("password_reset"), {"email": self.user.email}).status_code, 302)
        with patch("governance.identity.send_mail", side_effect=OSError):
            self.assertFalse(identity.send_code(self.user, "reset"))
        with patch("governance.identity.secrets.randbelow", side_effect=[42, 42, 43]):
            self.assertTrue(identity.send_code(self.user, "reset"))
            self.assertTrue(identity.send_code(self.user, "reset"))
        result = self.client.post(reverse("password_reset_confirm"), {
            "email": self.user.email, "code":"000043", "new_password1":"x", "new_password2":"y",
        })
        self.assertEqual(result.status_code, 400)

    def test_registration_races(self):
        self.client.logout()
        self.assertContains(self.client.post(reverse("login"), {"office_website": "filled"}), "security check")
        with patch("governance.views.rate_count", return_value=31):
            self.assertEqual(self.client.post(reverse("login"), {"username": "demo@test.example"}).status_code, 429)
        signup = {"email": "unique@example.test", "organization": "Synthetic",
            "password1": "Only-Example-Password!83", "password2": "Only-Example-Password!83", "accept_terms":"on"}
        self.assertContains(self.client.post(reverse("signup"), {**signup, "email": self.user.email}), "already exists")
        form = SignupForm(signup)
        self.assertTrue(form.is_valid(), form.errors)
        with patch("governance.views.SignupForm.save", side_effect=IntegrityError):
            self.assertContains(self.client.post(reverse("signup"), signup), "already registered")
        token = secrets.token_urlsafe(32)
        import hashlib
        invite = Invitation.objects.create(organization=self.org, email=signup["email"], role="owner",
            token_hash=hashlib.sha256(token.encode()).hexdigest(), expires_at=timezone.now()+timedelta(days=1))
        invite.used_at = timezone.now()
        with patch("governance.views.Invitation.objects.select_for_update") as locked:
            locked.return_value.get.return_value = invite
            self.assertEqual(self.client.post(reverse("invite", args=[token]), signup).status_code, 404)
        self.assertEqual(form.save().username, signup["email"])

    def test_seed_guard_and_filesystem_fallback(self):
        with override_settings(DEBUG=False), self.assertRaises(CommandError):
            call_command("seed_demo", stdout=StringIO())
        with TemporaryDirectory() as folder, override_settings(BASE_DIR=Path(folder), DEBUG=True):
            (Path(folder) / "runtime").mkdir()
            with patch("pathlib.Path.chmod", side_effect=OSError):
                call_command("seed_demo", stdout=StringIO())
            self.assertTrue((Path(folder) / "runtime" / "demo-account.txt").exists())


    def test_retired_assignment_and_stream_validation(self):
        from .forms import RecordForm
        WorkspacePolicy.objects.create(organization=self.org, revision=1, departments="Operations")
        self.control.department = "Legacy"
        form = RecordForm(instance=self.control, member=self.member, kind="controls")
        self.assertIn("Legacy", dict(form.fields["department"].choices))
        related = reverse("record_new", args=["requests"])
        self.assertFalse(self.client.get(related, {"related": secrets.token_hex(16)}).context["form"].initial.get("related"))
        with override_settings(EVIDENCE_MODE="local"):
            form = RecordForm(self.data, {"upload": SimpleUploadedFile("wide.csv", b"," * 1001)}, member=self.member, kind="evidence")
            self.assertIn("upload", form.errors)
        self.assertEqual(self.client.post(reverse("change_member", args=[self.member.pk]), {"action": "disable"}).status_code, 403)
        self.assertContains(self.client.post(reverse("team"), {"email": self.user.email, "role": "reviewer"}), "active invitation")

    def test_unknown_server_error_has_safe_body(self):
        request = RequestFactory().get("/")
        request.user = self.user
        request.member = self.member
        response = views.server_error(request)
        self.assertEqual(response.status_code, 500)
        self.assertNotIn(b"Traceback", response.content)

    def test_single_appeal_per_suspension(self):
        from .models import Suspension
        account = create_member("appeal@demo.test", self.org, "auditor")
        suspension = Suspension.objects.create(member=account, reason="Suspended",
            imposed_by=self.user, appeal="First appeal")
        account.user.is_active = False
        account.user.save()
        self.client.logout()
        response = self.client.post(reverse("appeal"), {"email": account.user.username,
            "password": "Example-Only-Password!83", "appeal":"Duplicate appeal"})
        self.assertEqual(response.status_code, 302)
        suspension.refresh_from_db()
        self.assertEqual(suspension.appeal, "First appeal")
