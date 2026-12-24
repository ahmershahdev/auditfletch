FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN groupadd --system app && useradd --system --gid app --home-dir /app app
COPY requirements-linux.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install --timeout 90 --retries 5 --only-binary=:all: --require-hashes -r requirements-linux.txt
COPY auditfletch auditfletch
COPY governance governance
COPY templates templates
COPY static static
COPY manage.py llms.txt llms-full.txt ./
RUN mkdir runtime && chown app:app runtime
USER app
RUN DJANGO_DEBUG=1 python manage.py collectstatic --noinput && rm runtime/development.key
EXPOSE 8000
CMD ["gunicorn", "auditfletch.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--threads", "2", "--access-logfile", "-", "--access-logformat", "%(h)s %(m)s %(s)s %(L)s", "--error-logfile", "-", "--timeout", "30"]
