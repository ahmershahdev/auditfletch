from functools import wraps

from django.core.paginator import Paginator
from django.http import JsonResponse
from django.views.decorators.http import require_safe

from .models import Record
from .workflows import SECTIONS, snapshot


def authenticated_api(view):
    @require_safe
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return JsonResponse({"error": "Authentication required."}, status=401)
        member = request.member
        if not member:
            return JsonResponse({"error": "Workspace access required."}, status=403)
        return view(request, Record.objects.filter(organization=member.organization), *args, **kwargs)
    return wrapped


def serialize(record):
    return {"id": str(record.pk), **snapshot(record), "updated_at": record.updated_at.isoformat()}


@authenticated_api
def records(request, scoped):
    kind = request.GET.get("kind")
    if kind:
        if kind not in SECTIONS:
            return JsonResponse({"error": "Unknown record type."}, status=400)
        scoped = scoped.filter(kind=kind)
    page = Paginator(scoped, 50).get_page(request.GET.get("page"))
    return JsonResponse({
        "page": page.number, "pages": page.paginator.num_pages,
        "total": page.paginator.count, "records": [serialize(record) for record in page],
    })


@authenticated_api
def record(request, scoped, pk):
    item = scoped.filter(pk=pk).first()
    if not item:
        return JsonResponse({"error": "Record not found."}, status=404)
    data = serialize(item)
    if item.kind == "evidence" and hasattr(item, "artifact"):
        artifact = item.artifact
        data["artifact"] = {"inspection": artifact.scan_state, "filename": artifact.filename, "size": artifact.size, "sha256": artifact.sha256}
    return JsonResponse(data)


@authenticated_api
def schema(request, scoped):
    return JsonResponse({
        "openapi": "3.1.0",
        "info": {"title": "Auditfletch workspace API", "version": "1.0.0"},
        "servers": [{"url": "/workspace/api/v1"}],
        "security": [{"cookieAuth": []}],
        "components": {"securitySchemes": {"cookieAuth": {"type": "apiKey", "in": "cookie", "name": "sessionid"}}},
        "paths": {
            "/records/": {"get": {
                "summary": "List records in the current organization",
                "parameters": [
                    {"name": "kind", "in": "query", "schema": {"type": "string", "enum": list(SECTIONS)}},
                    {"name": "page", "in": "query", "schema": {"type": "integer", "minimum": 1}},
                ],
                "responses": {"200": {"description": "Paginated records"}, "400": {"description": "Invalid record type"}, "401": {"description": "Authentication required"}},
            }},
            "/records/{id}/": {"get": {
                "summary": "Retrieve a scoped record",
                "parameters": [{"name": "id", "in": "path", "required": True, "schema": {"type": "string", "format": "uuid"}}],
                "responses": {"200": {"description": "Record details"}, "401": {"description": "Authentication required"}, "404": {"description": "Record unavailable"}},
            }},
        },
    })
