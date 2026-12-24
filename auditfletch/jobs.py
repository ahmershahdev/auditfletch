import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "auditfletch.settings")
app = Celery("auditfletch", broker=os.environ.get("REDIS_URL", "redis://localhost:6379/0"))
app.conf.update(
    accept_content=["json"], task_serializer="json", task_ignore_result=True,
    worker_prefetch_multiplier=1, task_time_limit=75, task_soft_time_limit=60,
    task_acks_late=True, task_reject_on_worker_lost=True, broker_connection_retry_on_startup=True,
    beat_schedule={
        "inspect": {"task": "inspection.dispatch", "schedule": 15},
        "deadlines": {"task": "workspace.schedule", "schedule": 3600},
    },
)


@app.task(name="inspection.dispatch", expires=15)
def dispatch():
    from governance.inspection import pending_files
    for pk in pending_files().values_list("pk", flat=True)[:24]:
        scan.delay(pk)


@app.task(name="inspection.scan", expires=120)
def scan(pk):
    from governance.inspection import process_one
    process_one(pk)


@app.task(name="workspace.schedule", expires=3600)
def schedule():
    from governance.models import Organization
    for pk in Organization.objects.values_list("pk", flat=True).iterator():
        update_workspace.delay(pk)


@app.task(name="workspace.update", expires=3600)
def update_workspace(pk):
    from governance.operations import maintain
    maintain(pk)
