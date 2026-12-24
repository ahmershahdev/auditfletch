"""Run with manage.py shell in a disposable, loopback-only Compose project."""
import json
import secrets
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from governance.models import Membership, Organization, Record
from governance.workflows import record_event

if not settings.DEBUG or settings.DATABASES["default"]["HOST"] != "db":
    raise RuntimeError("Use the disposable Docker development stack.")
accounts = []
with transaction.atomic():
    org = Organization.objects.create(name="Synthetic performance lab")
    roles = Membership.Role.values
    for index in range(25):
        email = f"synthetic-{secrets.token_hex(8)}@example.test"
        password = secrets.token_urlsafe(32)
        user = get_user_model().objects.create_user(username=email, email=email, password=password)
        member = Membership.objects.create(user=user, organization=org, role=roles[index % len(roles)])
        accounts.append({"email": email, "password": password, "role": member.role})
        item = Record.objects.create(organization=org, owner=user, created_by=user,
                                     kind="controls", status="draft", title=f"Sample control {index}")
        record_event(item, user, "Synthetic load fixture")
out = Path(settings.BASE_DIR) / "runtime" / "accounts.json"
out.write_text(json.dumps(accounts), encoding="utf-8")
out.chmod(0o600)
