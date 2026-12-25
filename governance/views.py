import csv
import hashlib
import secrets
from datetime import timedelta
from difflib import get_close_matches
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import content_disposition_header
from django.views.decorators.http import require_POST, require_safe, require_http_methods
from django.utils.cache import get_conditional_response
from django.core.paginator import Paginator
from django.core.exceptions import ValidationError

from .forms import PolicyForm, current_policy
from .models import Decision, Suspension, WorkspacePolicy
from .operations import alerts, decision_error, save_decision
from .inspection import intact, readable_states
from .forms import InviteForm, RecordForm, SignupForm
from .models import AccountSecurity, EvidenceFile, Event, Invitation, Membership, Organization, Record
from .middleware import pause_response, rate_count
from .antibot import captcha_context, human_check
from .workflows import PARENTS, SECTIONS, available_transitions, can_create, can_edit, record_event, team_event, verify_event


@require_safe
def home(request):
    return render(request, "home.html", {"public_page": True, "canonical_path": "/"})


@require_safe
def guide(request):
    return render(request, "guide.html", {"public_page": True, "canonical_path": "/guide/"})


@require_safe
def favicon(request):
    content = (settings.BASE_DIR / "static" / "brand" / "glacier-favicon.ico").read_bytes()
    etag = f'"{hashlib.sha256(content).hexdigest()}"'
    response = HttpResponse(content, content_type="image/x-icon")
    response["ETag"] = etag
    response["Cache-Control"] = "public, max-age=0, must-revalidate"
    return get_conditional_response(request, etag=etag, response=response)


@require_safe
def health(request):
    from django.core.cache import cache
    from django.db import connection
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
        cache.get("health:probe")
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


@require_safe
def discover(request, name):
    if name == "robots.txt":
        body = f"User-agent: *\nAllow: /\nDisallow: /workspace/\nDisallow: /account/\nDisallow: /health/\nSitemap: {settings.SITE_URL}/sitemap.xml\n"
        response = HttpResponse(body, content_type="text/plain")
    elif name == "sitemap.xml":
        from .public import public_paths
        response = render(request, "sitemap.xml", {"public_paths": public_paths()}, content_type="application/xml")
    elif name in {"llms.txt", "llms-full.txt"}:
        response = HttpResponse((settings.BASE_DIR / name).read_text(encoding="utf-8"), content_type="text/plain; charset=utf-8")
    else:
        raise Http404
    etag = f'"{hashlib.sha256(response.content).hexdigest()}"'
    response["ETag"] = etag
    response["Cache-Control"] = "public, max-age=3600, must-revalidate"
    return get_conditional_response(request, etag=etag, response=response)


class SignIn(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True

    def post(self, request, *args, **kwargs):
        if not human_check(request, "login"):
            form = self.get_form()
            form.add_error(None, "Please complete the security check.")
            return self.form_invalid(form)
        email = request.POST.get("username", "").strip().lower()[:150]
        if email and rate_count("identity", email, 600) > 30:
            return pause_response(request, 600)
        return super().post(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return {**super().get_context_data(**kwargs), **captcha_context("login", self.request)}

    def form_valid(self, form):
        user = form.get_user()
        if AccountSecurity.objects.filter(user=user).exists():
            from .identity import begin_challenge
            return begin_challenge(self.request, user, self.get_success_url())
        self.request.session.pop("mfa_challenge", None)
        return super().form_valid(form)

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        form.fields["username"].label = "Email address"
        form.fields["username"].widget.attrs["placeholder"] = "you@company.com"
        form.fields["password"].widget.attrs["placeholder"] = "Your password"
        return form

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if "data" in kwargs:
            kwargs["data"] = kwargs["data"].copy()
            kwargs["data"]["username"] = kwargs["data"].get("username", "").strip().lower()
        return kwargs


@require_http_methods(["GET", "POST"])
def signup(request, token=None):
    if request.user.is_authenticated:
        return redirect("dashboard")
    invitation = None
    if token:
        invitation = get_object_or_404(Invitation, token_hash=hashlib.sha256(token.encode()).hexdigest(), used_at__isnull=True, expires_at__gt=timezone.now())
    form = SignupForm(request.POST if request.method == "POST" else None, initial={"email": invitation.email} if invitation else {})
    if invitation:
        form.fields.pop("organization")
        form.fields["email"].disabled = True
    if request.method == "POST" and not human_check(request, "signup"):
        form.add_error(None, "Please complete the security check.")
    elif request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                if invitation:
                    Organization.objects.select_for_update().get(pk=invitation.organization_id)
                    invitation = Invitation.objects.select_for_update().get(pk=invitation.pk)
                    if invitation.used_at or invitation.expires_at <= timezone.now():
                        raise Http404
                    org = invitation.organization
                    role = invitation.role
                    invitation.used_at = timezone.now()
                    invitation.save(update_fields=["used_at"])
                else:
                    org = Organization.objects.create(name=form.cleaned_data["organization"])
                    role = Membership.Role.ADMIN
                user = form.save(commit=False)
                user.is_active = not settings.REQUIRE_EMAIL_VERIFICATION
                user.save()
                Membership.objects.create(organization=org, user=user, role=role)
                team_event(org, user, "Joined workspace" if invitation else "Created workspace", {"role": role, "terms_accepted": "2026-12-23"})
            if not user.is_active:
                from .identity import send_activation
                request.session["verification_email"] = user.email
                if not send_activation(user):
                    request.session["delivery_error"] = "We couldn't send your code. Request a new one below."
                return redirect("activate")
            login(request, user)
            return redirect("dashboard")
        except IntegrityError:
            form.add_error("email", "This email is already registered.")
    return render(request, "registration/signup.html", {"form": form, "invitation": invitation, **captcha_context("signup", request)})


def workspace(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.member:
            raise Http404
        if request.member.role == Membership.Role.OBSERVER and request.method not in {"GET", "HEAD", "OPTIONS"}:
            return HttpResponse("Read-only auditors cannot modify workspace records.", status=403)
        return view(request, *args, **kwargs)
    return wrapped


def workspace_render(request, template, response_status=200, **context):
    nav = [(kind, value[0]) for kind, value in SECTIONS.items()]
    return render(request, template, {"member": request.member, "navigation": nav, **context}, status=response_status)


def scoped(request):
    return Record.objects.filter(organization=request.member.organization)


def search_suggestions(records, query=""):
    terms = []
    for title, reference in records.values_list("title", "reference")[:6]:
        use_reference = reference and (query.casefold() in reference.casefold() if query else not terms)
        term = reference if use_reference else title
        term = term.strip()[:40].rstrip()
        if term and term not in terms:
            terms.append(term)
        if len(terms) == 3:
            break
    return terms


@workspace
@require_safe
def workspace_search(request):
    query = request.GET.get("q", "").strip()[:120]
    assigned = request.GET.get("assigned") == "me"
    results = scoped(request).select_related("owner")
    if assigned:
        results = results.filter(owner=request.user).exclude(status__in=["approved", "accepted", "closed", "mitigated", "archived"])
    if query:
        results = results.filter(
            Q(title__icontains=query) | Q(reference__icontains=query)
            | Q(description__icontains=query) | Q(artifact__scan_state__in=readable_states(), artifact__extracted_text__icontains=query)
        )
    suggestions = search_suggestions(results, query)
    if request.GET.get("suggest") == "1":
        return render(request, "search_suggestions.html", {
            "suggestions": suggestions, "query": query, "assigned": assigned,
        })
    if not query and not assigned:
        results = results.none()
    page = Paginator(results, 20).get_page(request.GET.get("page"))
    return workspace_render(request, "search.html", active="search", query=query, assigned=assigned,
                            page=page, suggestions=suggestions)


def lock_workspace(request):
    Organization.objects.select_for_update().get(pk=request.member.organization_id)
    member = Membership.objects.select_related("user", "organization").get(pk=request.member.pk)
    if not member.user.is_active or member.access_revision != request.session.get("access_revision"):
        return False
    request.member = member
    return True


def workspace_error(request, heading, detail, status, record=None):
    return workspace_render(request, "workspace_error.html", response_status=status, heading=heading, detail=detail, record=record, active=record.kind if record else "")


@workspace
@require_safe
def dashboard(request):
    records = scoped(request)
    finished = Q(status__in=["approved", "accepted", "closed", "mitigated", "archived"])
    past_due = ~finished & Q(due_date__lt=timezone.localdate())
    summary = records.aggregate(
        **{kind: Count("id", filter=Q(kind=kind)) for kind in SECTIONS},
        approved_controls=Count("id", filter=Q(kind="controls", status="approved")),
        open_risks=Count("id", filter=Q(kind="risks") & ~Q(status__in=["mitigated", "accepted"])),
        pending_evidence=Count("id", filter=Q(kind="evidence", status__in=["submitted", "review"])),
        overdue=Count("id", filter=past_due),
    )
    total_controls = summary["controls"]
    approved_controls = summary["approved_controls"]
    pending = records.exclude(finished)
    overdue = records.filter(past_due).order_by("due_date", "pk")
    metrics = [
        ("Control coverage", f"{round(approved_controls / total_controls * 100) if total_controls else 0}%", f"{approved_controls} of {total_controls} approved", reverse("record_list", args=["controls"])),
        ("Open risks", summary["open_risks"], "Awaiting mitigation", reverse("record_list", args=["risks"])),
        ("Evidence to review", summary["pending_evidence"], "Pending decisions", reverse("record_list", args=["evidence"])),
        ("Overdue work", summary["overdue"], "Past the assigned due date", reverse("reports") + "#completeness"),
    ]
    modules = [(kind, value[0], summary[kind]) for kind, value in SECTIONS.items()]
    largest_module = max(count for _, _, count in modules) or 1
    activities = Event.objects.filter(organization=request.member.organization).select_related("actor", "record")[:6]
    return workspace_render(
        request, "dashboard.html", reminders=alerts(request.member)[:10], active="dashboard", metrics=metrics,
        suggestions=search_suggestions(records),
        modules=modules, largest_module=largest_module, recent=pending.select_related("owner")[:6],
        overdue=overdue.select_related("owner")[:5], activities=activities,
    )


@workspace
@require_safe
def record_list(request, kind):
    if kind not in SECTIONS:
        raise Http404
    section = SECTIONS[kind]
    records = scoped(request).filter(kind=kind).select_related("owner")
    search = request.GET.get("q", "").strip()[:120]
    status = request.GET.get("status", "")
    if search:
        query = Q(title__icontains=search) | Q(reference__icontains=search) | Q(description__icontains=search)
        if kind == "evidence":
            query |= Q(artifact__scan_state__in=readable_states(), artifact__extracted_text__icontains=search)
        records = records.filter(query)
    if status in section[3]:
        records = records.filter(status=status)
    page = Paginator(records, 20).get_page(request.GET.get("page"))
    return workspace_render(request, "records.html", active=kind, kind=kind, section=section, page=page, search=search, status=status, can_create=can_create(request.member, kind))


@workspace
@require_safe
def record_detail(request, pk):
    record = get_object_or_404(scoped(request).select_related("owner", "related", "created_by"), pk=pk)
    child_types = [
        (kind, SECTIONS[kind][2]) for kind, parents in PARENTS.items()
        if record.kind in parents and can_create(request.member, kind)
        and (record.kind == "controls" or record.status not in {"closed", "accepted", "mitigated", "archived"})
    ]
    return workspace_render(request, "detail.html", active=record.kind, record=record, readable=readable_states(),
        decisions=record.decision_set.select_related("actor").order_by("-version")[:20],
        may_attest=request.member.role != "observer" and record.status == "approved" and record.kind in {"policies", "controls"}, section=SECTIONS[record.kind], edit=can_edit(request.member, record), transitions=available_transitions(request.member, record), events=record.event_set.select_related("actor")[:30], children=record.children.filter(organization=request.member.organization).select_related("owner")[:30], child_types=child_types)


@workspace
@require_http_methods(["GET", "POST"])
def record_form(request, kind=None, pk=None):
    record = get_object_or_404(scoped(request), pk=pk) if pk else None
    kind = record.kind if record else kind
    if kind not in SECTIONS:
        raise Http404
    permitted = can_edit(request.member, record) if record else can_create(request.member, kind)
    if not permitted:
        return render(request, "error.html", {"code": 403, "heading": "Access restricted", "detail": "Your role cannot make this change."}, status=403)
    form = RecordForm(request.POST if request.method == "POST" else None, request.FILES or None, member=request.member, kind=kind, instance=record)
    if request.method == "GET" and not record and "related" in form.fields and request.GET.get("related"):
        try:
            parent = form.fields["related"].queryset.filter(pk=request.GET["related"]).first()
            if parent:
                form.initial["related"] = parent.pk
        except (ValidationError, ValueError):
            pass
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            if not lock_workspace(request) or (not record and not can_create(request.member, kind)):
                return workspace_error(request, "Access changed", "Your role cannot make this change. Sign in again.", 403)
            if record:
                locked = get_object_or_404(scoped(request).select_for_update(), pk=pk)
                if locked.version != form.cleaned_data["version"] or not can_edit(request.member, locked):
                    form.add_error(None, "This record changed. Reopen it before saving.")
                    return render(request, "record_form.html", {"form": form, "record": record, "section": SECTIONS[kind], "kind": kind, "member": request.member, "navigation": [(k, v[0]) for k, v in SECTIONS.items()], "active": kind}, status=409)
            if form.policy.revision != current_policy(request.member.organization).revision:
                return workspace_error(request, "Rules changed", "Reopen the form to apply the latest rules.", 409)
            saved = form.save(commit=False)
            if record:
                saved.version = locked.version + 1
            else:
                saved.organization = request.member.organization
                saved.kind = kind
                saved.created_by = request.user
                saved.status = SECTIONS[kind][3][0]
                saved.version = 1
                if saved.related and saved.related.kind in {"requests", "audits", "findings", "risks"}:
                    parent = scoped(request).get(pk=saved.related_id)
                    if parent.status in {"closed", "accepted", "mitigated", "archived"}:
                        form.add_error("related", "This linked record has already been resolved.")
                        return workspace_render(request, "record_form.html", active=kind, kind=kind, section=SECTIONS[kind], record=record, form=form)
            if form.cleaned_data.get("upload"):
                artifact = form.cleaned_data["upload"]
                if EvidenceFile.objects.filter(record__organization=request.member.organization, record__related=saved.related, sha256=artifact["sha256"]).exists():
                    form.add_error("upload", "This file is already attached to the selected evidence request.")
                    return workspace_render(request, "record_form.html", active=kind, kind=kind, section=SECTIONS[kind], record=record, form=form)
            if saved.kind == "actions" and saved.closure_proof_id:
                if not scoped(request).filter(pk=saved.closure_proof_id, kind="evidence", status="accepted",
                        artifact__scan_state__in=readable_states()).exists():
                    return workspace_error(request, "Evidence changed", "Choose accepted closure evidence.", 409)
            saved.save()
            if form.cleaned_data.get("upload"):
                EvidenceFile.objects.create(record=saved, **form.cleaned_data["upload"])
            record_event(saved, request.user, "Updated" if record else "Created")
        messages.success(request, "Record saved.")
        return redirect("record_detail", pk=saved.pk)
    return workspace_render(request, "record_form.html", active=kind, kind=kind, section=SECTIONS[kind], record=record, form=form)


@workspace
@require_POST
def transition(request, pk):
    with transaction.atomic():
        if not lock_workspace(request):
            return workspace_error(request, "Access changed", "Your role cannot make this change. Sign in again.", 403)
        record = get_object_or_404(scoped(request).select_for_update(), pk=pk)
        if str(record.version) != request.POST.get("version"):
            return workspace_error(request, "Record updated", "Someone changed this record while you were working. Review the latest version and try again.", 409, record)
        status = request.POST.get("status", "")
        if status not in available_transitions(request.member, record):
            return workspace_error(request, "Transition unavailable", "Your role or the current workflow status prevents this change.", 403, record)
        if record.kind == "evidence" and status == "accepted":
            if not hasattr(record, "artifact") or record.artifact.scan_state not in readable_states():
                return workspace_error(request, "Inspection required", "Only successfully inspected files can be accepted.", 409, record)
            artifact = record.artifact
            if not intact(artifact):
                return workspace_error(request, "Evidence integrity failed", "The stored digest does not match this artifact. Review its provenance before accepting it.", 409, record)
        if record.kind == "requests" and status in {"submitted", "accepted", "closed"}:
            evidence = record.children.filter(kind="evidence", organization=request.member.organization)
            if status in {"accepted", "closed"}:
                today = timezone.localdate()
                evidence = evidence.filter(
                    Q(period_start__isnull=True) | Q(period_start__lte=today),
                    Q(period_end__isnull=True) | Q(period_end__gte=today),
                    status="accepted", artifact__scan_state__in=readable_states(),
                )
            if not evidence.exists():
                return workspace_error(request, "Evidence required", "Link the required evidence before moving this request forward.", 409, record)
        if record.kind == "findings" and status == "closed" and record.children.filter(kind="actions", organization=request.member.organization).exclude(status="closed").exists():
            return workspace_error(request, "Remediation remains open", "Close linked remediation before closing this finding.", 409, record)
        if record.kind == "audits" and status == "closed" and record.children.filter(kind="findings", organization=request.member.organization).exclude(status="closed").exists():
            return workspace_error(request, "Findings remain open", "Close outstanding findings before closing this audit.", 409, record)
        policy = current_policy(request.member.organization)
        note = request.POST.get("note", "").strip()
        if len(note) > 500:
            return workspace_error(request, "Review note too long", "Use at most 500 characters.", 400, record)
        problem = decision_error(record, status, request.user, policy, note)
        if problem:
            return workspace_error(request, "Review required", problem, 409, record)
        record.status = status
        record.version += 1
        expiry = save_decision(record, request.user, status, note)
        if expiry:
            record.due_date = expiry
        record.save(update_fields=["status", "version", "due_date", "updated_at"])
        record_event(record, request.user, f"Moved to {record.status_label}")
        if note:
            team_event(record.organization, request.user, "Decision rationale", {
                "record": str(record.pk), "version": record.version, "note": note,
            })
    messages.success(request, "Workflow updated.")
    return redirect("record_detail", pk=pk)


@workspace
@require_safe
def download(request, pk):
    artifact = get_object_or_404(EvidenceFile, record__organization=request.member.organization, record_id=pk)
    if not intact(artifact):
        return HttpResponse("Evidence integrity verification failed.", status=409)
    return HttpResponse(bytes(artifact.content), content_type="application/octet-stream", headers={"Content-Disposition": content_disposition_header(True, artifact.filename)})


@workspace
@require_safe
def reports(request):
    from .rules import evaluate
    rows = scoped(request).values("kind", "status").annotate(total=Count("id")).order_by("kind", "status")
    policy = current_policy(request.member.organization)
    coverage = scoped(request).filter(kind="controls").values("framework").annotate(
        total=Count("id"), approved=Count("id", filter=Q(status="approved")),
    ).order_by("framework")
    aging = scoped(request).filter(kind__in=["findings", "actions"]).exclude(status="closed").order_by("created_at")[:20]
    return workspace_render(request, "reports.html", policy=policy, coverage=coverage, aging=aging, active="reports", rows=rows, rules=evaluate(scoped(request), policy.risk_threshold))


@workspace
@require_safe
def audit_export(request):
    if request.member.role not in {"admin", "auditor", "reviewer", "observer"}:
        return workspace_error(request, "Access restricted", "This role does not have access to signed history exports.", 403)
    events = Event.objects.filter(organization=request.member.organization).order_by("id")
    payload = []
    previous = ""
    for event in events.iterator():
        linked = event.signature_version == 1 or event.previous_signature == previous
        payload.append({
            "id": event.pk, "record": str(event.record_id) if event.record_id else None,
            "actor": event.actor_id, "action": event.action, "snapshot": event.snapshot,
            "timestamp": event.timestamp.isoformat(), "signature": event.signature,
            "signature_version": event.signature_version, "previous_signature": event.previous_signature,
            "verified": linked and verify_event(event),
        })
        previous = event.signature
    return JsonResponse({"organization": request.member.organization_id, "events": payload}, headers={
        "Content-Disposition": 'attachment; filename="auditfletch-history.json"'
    })


@workspace
@require_safe
def export(request):
    template = request.GET.get("template", "register")
    rows = scoped(request)
    if template == "remediation":
        rows = rows.filter(kind__in=["findings", "actions"]).exclude(status="closed")
    elif template == "coverage":
        rows = rows.filter(kind="controls")
    elif template == "sandbox":
        if request.member.role not in {"admin", "auditor", "observer"}:
            return HttpResponse(status=403)
        return JsonResponse({"sandbox": True, "counts": list(rows.values("kind", "status").annotate(
            count=Count("id")).order_by("kind", "status"))})
    elif template != "register":
        return HttpResponse(status=400)
    if request.member.role not in {"admin", "reviewer", "auditor", "observer"}:
        rows = rows.filter(owner=request.user)
    response = HttpResponse(content_type="text/csv", headers={"Content-Disposition": 'attachment; filename="auditfletch-report.csv"'})
    writer = csv.writer(response)
    writer.writerow(["Type", "Reference", "Title", "Status", "Owner", "Due date", "Version"])
    def safe(value):
        text = str(value or "")
        return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")) else text
    for record in rows.select_related("owner").iterator():
        writer.writerow([safe(value) for value in [record.get_kind_display(), record.reference, record.title, record.status_label, record.owner.username, record.due_date, record.version]])
    return response


@workspace
@require_http_methods(["GET", "POST"])
def team(request):
    if request.member.role != Membership.Role.ADMIN:
        return HttpResponse("Administrator access required.", status=403)
    form = InviteForm(request.POST if request.method == "POST" else None)
    invite_url = None
    if request.method == "POST" and form.is_valid():
        from django.contrib.auth import get_user_model
        email = form.cleaned_data["email"].lower()
        with transaction.atomic():
            if not lock_workspace(request) or request.member.role != "admin":
                return HttpResponse(status=403)
            pending = Invitation.objects.filter(organization=request.member.organization, email=email, used_at__isnull=True, expires_at__gt=timezone.now())
            if get_user_model().objects.filter(username=email).exists() or pending.exists():
                form.add_error("email", "This address already has an account or active invitation.")
            else:
                token = secrets.token_urlsafe(32)
                Invitation.objects.create(organization=request.member.organization, email=email, role=form.cleaned_data["role"], token_hash=hashlib.sha256(token.encode()).hexdigest(), expires_at=timezone.now() + timedelta(days=2))
                invite_url = request.build_absolute_uri(reverse("invite", args=[token]))
                team_event(request.member.organization, request.user, "Invited team member", {"email": email, "role": form.cleaned_data["role"]})
    members = Membership.objects.filter(organization=request.member.organization).select_related("user")
    pending = Invitation.objects.filter(organization=request.member.organization, used_at__isnull=True, expires_at__gt=timezone.now()).order_by("expires_at")
    roles = [(key, label) for key, label in Membership.Role.choices if key != Membership.Role.ADMIN]
    return workspace_render(request, "team.html", active="team", members=members, form=form, invite_url=invite_url, pending=pending, roles=roles)


@workspace
@require_POST
def change_member(request, pk):
    if request.member.role != Membership.Role.ADMIN:
        return HttpResponse("Administrator access required.", status=403)
    with transaction.atomic():
        if not lock_workspace(request) or request.member.role != "admin":
            return HttpResponse(status=403)
        member = get_object_or_404(Membership.objects.select_for_update().select_related("user"), pk=pk, organization=request.member.organization)
        if member.role == Membership.Role.ADMIN:
            return HttpResponse("Administrator access cannot be changed here.", status=403)
        action = request.POST.get("action")
        if action == "role":
            role = request.POST.get("role")
            if role not in Membership.Role.values or role == Membership.Role.ADMIN:
                return HttpResponse("Invalid role.", status=400)
            member.role = role
        elif action in {"disable", "enable"}:
            if action == "disable":
                reason = request.POST.get("reason", "").strip()
                if not reason or len(reason) > 300 or not member.user.is_active:
                    return HttpResponse("Supply a reason for suspending an active member.", status=400)
                Suspension.objects.create(member=member, imposed_by=request.user, reason=reason)
            elif member.user.is_active or not Suspension.objects.filter(member=member).exists():
                return HttpResponse("Only a suspended account can be reinstated here.", status=400)
            else:
                Suspension.objects.filter(member=member).delete()
            member.user.is_active = action == "enable"
            member.user.save(update_fields=["is_active"])
        else:
            return HttpResponse("Invalid action.", status=400)
        member.access_revision += 1
        member.save(update_fields=["role", "access_revision"])
        team_event(request.member.organization, request.user, "Changed team access", {
            "member": member.user_id, "role": member.role, "active": member.user.is_active,
            "reason": request.POST.get("reason", "").strip()[:300] if action == "disable" else "",
        })
    messages.success(request, "Team access updated.")
    return redirect("team")


@workspace
@require_POST
def revoke_invite(request, pk):
    if request.member.role != Membership.Role.ADMIN:
        return HttpResponse("Administrator access required.", status=403)
    with transaction.atomic():
        if not lock_workspace(request) or request.member.role != "admin":
            return HttpResponse(status=403)
        invitation = get_object_or_404(Invitation.objects.select_for_update(), pk=pk, organization=request.member.organization, used_at__isnull=True)
        invitation.expires_at = timezone.now()
        invitation.save(update_fields=["expires_at"])
        team_event(request.member.organization, request.user, "Revoked invitation", {"email": invitation.email, "role": invitation.role})
    messages.success(request, "Invitation revoked.")
    return redirect("team")


def csrf_failure(request, reason=""):
    return render(request, "error.html", {"code": 403, "heading": "Session verification failed", "detail": "Reload the page and submit your form again."}, status=403)


def not_found(request, exception):
    from .public import public_paths

    destinations = [*public_paths(), reverse("login"), reverse("signup")]
    matches = get_close_matches(request.path_info.lower().rstrip("/") + "/", destinations, n=1, cutoff=0.8)
    return render(request, "404.html", {"suggestion": matches[0] if matches else None}, status=404)


def server_error(request):
    return render(request, "error.html", {"code": 500, "heading": "Something went wrong", "detail": "Please try again in a moment."}, status=500)


@workspace
@require_http_methods(["GET", "POST"])
def policy_settings(request):
    if request.member.role != "admin":
        return HttpResponse(status=403)
    org = request.member.organization
    policy = current_policy(org)
    form = PolicyForm(request.POST if request.method == "POST" else None, instance=policy)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            if not lock_workspace(request) or request.member.role != "admin":
                return HttpResponse(status=403)
            if current_policy(org).revision != form.cleaned_data["revision"]:
                return workspace_error(request, "Rules changed", "Reload before saving another revision.", 409)
            updated = WorkspacePolicy(organization=org, **form.cleaned_data)
            updated.revision += 1
            updated.save()
            team_event(org, request.user, "Published rules", {
                field: form.cleaned_data[field] for field in form.fields if field != "revision"
            } | {"revision": updated.revision})
        messages.success(request, f"Published revision {updated.revision}.")
        return redirect("policy_settings")
    return workspace_render(request, "policy_settings.html", form=form, revision=policy.revision, active="settings")


@workspace
@require_POST
def attest(request, pk):
    with transaction.atomic():
        if not lock_workspace(request):
            return HttpResponse(status=403)
        record = get_object_or_404(scoped(request).select_for_update(), pk=pk)
        if (record.status != "approved" or record.kind not in {"controls", "policies"}
                or str(record.version) != request.POST.get("version")):
            return workspace_error(request, "Review the latest version", "Attest to the latest approved version.", 409)
        _, created = Decision.objects.get_or_create(
            record=record, version=record.version, actor=request.user, action="attested",
        )
        if created:
            record_event(record, request.user, "Attested")
    messages.success(request, f"Attestation recorded for version {record.version}.")
    return redirect("record_detail", pk=pk)


@workspace
@require_POST
def inspection_retry(request, pk):
    with transaction.atomic():
        if not lock_workspace(request) or request.member.role != "admin":
            return HttpResponse(status=403)
        count = EvidenceFile.objects.filter(record__organization=request.member.organization,
            record_id=pk, scan_state="failed").update(scan_state="queued", attempts=0, retry_at=None)
        if not count:
            return HttpResponse(status=409)
        team_event(request.member.organization, request.user, "Inspection requeued", {"record": str(pk)})
    return redirect("record_detail", pk=pk)


@require_http_methods(["GET", "POST"])
def appeal(request):
    from django.contrib.auth import get_user_model
    if request.method == "POST":
        email = request.POST.get("email", "").strip().lower()[:150]
        if not human_check(request, "appeal") or rate_count("appeal", email, 900) > 5:
            return pause_response(request, 900)
        note = request.POST.get("appeal", "").strip()
        if not 1 <= len(note) <= 500:
            return HttpResponse("Enter up to 500 characters.", status=400)
        user = get_user_model().objects.filter(username=email, is_active=False, membership__suspension__isnull=False).first()
        valid = (user or get_user_model()()).check_password(request.POST.get("password", ""))
        if valid and user:
            with transaction.atomic():
                org = Organization.objects.select_for_update().get(pk=user.membership.organization_id)
                if Suspension.objects.filter(member__user=user, appeal="").update(appeal=note):
                    team_event(org, user, "Appeal submitted", {"member": user.pk})
        messages.success(request, "Eligible requests go to your workspace administrator for review.")
        return redirect("login")
    return render(request, "registration/appeal.html", captcha_context("appeal", request))
