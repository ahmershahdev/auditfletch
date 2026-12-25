# Deployment and operations

## Local

Use the README's Python setup or Docker Compose. The local Compose application listens on loopback. PostgreSQL and Redis are available to the app through its private container network.

Create a local .env from .env.example. Set DJANGO_SECRET_KEY, POSTGRES_PASSWORD and INSPECTION_KEY to independent random values. Generate each using Python secrets.token_urlsafe(64). For a loopback demo, set SITE_URL=http://127.0.0.1:8000. Keep the file ignored. Workers and the processor require the same inspection key. Rotate them together on restart.

## Account credentials

New passwords use [the Django Argon2id hasher](https://docs.djangoproject.com/en/5.2/topics/auth/passwords/#using-argon2-with-django) with its standard parameters. A successful password check automatically upgrades an existing PBKDF2 entry. The first sign-in can therefore cost more than later sign-ins. Existing users can keep their passwords. An upgrade can invalidate an older session on another device.

Keep `argon2-cffi` and the pinned bindings installed on all processes that read accounts, including any previous build used for recovery. Test a new synthetic user and an existing user after rebuilding. On this version of Django, budget about 100 MiB per simultaneous Argon2 operation in addition to normal worker memory. Preserve the sign-in limits when sizing the local demo. The browser reports the wait and the API returns JSON with the same retry interval.

## Account email and bot protection

Registration and password recovery each issue a six-digit code. Enter the latest code within 10 minutes. After five incorrect entries, request a replacement. Successful verification or password change consumes the code. Each address can request up to four sends per purpose in 10 minutes.

While the mail provider responds, the application reserves delivery for 30 seconds per account and purpose. Verification starts only after the provider accepts the message. If a worker stops mid-send, request a fresh code after the reservation expires. A delayed response for the earlier message cannot change the replacement code.

With debug enabled and no Resend key, Django writes a private local email for each send under `runtime/mailbox/`. Open the newest file in a mail reader. Never publish this directory or include it in logs, support bundles or screenshots. Test data should use synthetic addresses. The Django test suite uses isolated mailboxes and simulated provider responses.

**Resend.** Use a sending domain verified in Resend. Set `RESEND_API_KEY` and `DEFAULT_FROM_EMAIL` in the server environment and keep `VERIFY_EMAIL=1`. Production requires the provider key. A successful request returns a message ID, which confirms acceptance. Check Resend's delivery events for bounces. Network retries reuse the original idempotency key. If delivery fails, the affected challenge expires and the user can request a replacement.

**Google reCAPTCHA.** Register the exact public hostname and set `RECAPTCHA_HOSTS` to a comma-separated allowlist of hostnames, without ports or URL schemes. For each deployment choose one mode.

| RECAPTCHA_MODE | Configuration and behavior |
| --- | --- |
| `adaptive` | Set `RECAPTCHA_SITE_KEY` and `RECAPTCHA_SECRET_KEY` for v3, plus `RECAPTCHA_V2_SITE_KEY` and `RECAPTCHA_V2_SECRET_KEY` for the checkbox. A valid v3 result below `RECAPTCHA_MIN_SCORE` (default 0.5) requests a v2 checkbox on that action for two minutes. The next successful challenge clears it. |
| `v2` | Use a checkbox key pair in the standard site and secret variables. |
| `v3` | Use the standard pair for v3. The server checks hostname, action and score for each protected submission. |
| `off` | Local testing without Google requests. The honeypot, CSRF, attempt limits and rate limits stay active. |

A failed provider check, malformed response or wrong hostname rejects the submission. Google tokens and email codes have separate lifetimes. With Compose, the web service reads these settings from its environment. With the Django development server, set the variables in its shell before starting it. Keep provider secrets out of browser assets and version control.

## Production

The production Compose override configures Caddy for the canonical hostname. Set DNS for `auditfletch.ahmershah.dev` to the deployment host, allow HTTPS and HTTP for certificate provisioning, and configure a trusted Resend sending key and verified sender domain. Production requires a strong `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD`, `RESEND_API_KEY` and an appropriate verified sender address. These values belong in deployment secrets. Use a stable, backed-up application secret across releases because it protects sessions, event signatures and encrypted authenticator seeds.

```sh
docker compose -f compose.yaml -f compose.production.yaml config --quiet
docker compose -f compose.yaml -f compose.production.yaml up -d --build
docker compose -f compose.yaml -f compose.production.yaml ps
docker compose -f compose.yaml -f compose.production.yaml exec app python manage.py check --deploy
```

Caddy terminates HTTPS, applies a 2 MB request body limit and overwrites the client IP header. The app is reachable through the private frontend network, with Caddy's fixed address configured as the trusted IP. Change both network and trusted-IP settings together if the deployment network uses another subnet.

The public canonical site, structured metadata, sitemap, robots and LLM documentation use the configured site URL. Private routes require authentication and include noindex headers.

## Backups and recovery

Schedule encrypted off-host PostgreSQL backups and test restoring them to a separate environment. For a local backup, use the container's database utility:

```sh
docker compose exec -T db pg_dump -Fc -U auditfletch auditfletch > auditfletch.dump
```

Store the dump and application secret securely and independently. A restore should run current migrations and verify record history and evidence digests. Redis counters are ephemeral abuse-control state. Container logs contain health and application errors. Keep Transactional email codes and invitation token URLs out of public logs and third-party analytics.

## Current operating boundaries

- Evidence upload has a 1 MiB per-file cap. Local Python tests can use direct text parsing. Compose and production require isolated scanning. See [inspection operations](#inspection-and-recovery).
- The application-signed history detects modifications to stored snapshots and gaps within the signature chain. Independent write-once storage and external timestamp anchoring are future hardening work.
- A single organization membership per user is currently supported. Admins can invite, change roles, revoke invitations and disable or enable non-admin access.
- Production readiness includes successful environment-specific deployment, Resend delivery, TLS, backups, penetration testing and load/soak testing. These depend on the target infrastructure.

## Inspection and recovery

Keep the web service, worker, processor, scanner, database and Redis on the same verified release. Start the database and shared cache before migrating. Back up the database and application signing key before migration. Review the new nullable fields and old evidence state with the migration plan.

```sh
docker compose config --quiet
docker compose up --build -d --wait
docker compose exec app python manage.py showmigrations governance
docker compose exec app python manage.py check
docker compose logs --tail 30 worker processor scanner
docker compose exec app python manage.py maintain_workspace
```

The dispatcher runs every 15 seconds and reads up to 24 eligible jobs from the database. On timeout or inspection failure it reschedules after 2, 4, 8 and 16 minutes. After the fifth unsuccessful attempt, an administrator can retry from the evidence page. A two-minute lease allows another worker to resume an interrupted scan. A response for an expired lease cannot replace a newer result or restore a purged file. Start exactly one embedded scheduler for the single-worker demo.

If scanner signatures are unavailable, allow the scanner to initialize and inspect its health. Leave quarantined data unavailable. Restore network and definitions first. Afterward, compare the scan state, digest and event sequence on a known synthetic artifact. Operating and delivery logs may contain confidential account codes in the development profile. Limit access and avoid sharing raw log files.

The worker processes reminders and retention hourly. Retention is opt-in and requires at least 30 days. It erases the file data and extraction for a closed evidence request after the period elapses. Referenced closure evidence stays protected. Metadata, hashes, record history, backups and the retention event have a separate lifecycle. Decide how long the organization must keep each class of data before enabling expiry. Restore backups in a separate database before allowing the scheduler to process restored records.

The app and processor use different images. The processor runs unprivileged, with a read-only root filesystem, bounded tmpfs, CPU, process count and memory. Redis accepts traffic from the application network only. Broker tasks pass database identifiers. The processor authenticates requests with INSPECTION_KEY and has no application storage credentials. Manage PostgreSQL backups, the signing key and the inspection key independently.

## Synthetic release checks

Use the [local qualification guide](QUALIFICATION.md) on a disposable project. Run the browser and k6 scripts only against the disposable workspace. Keep the one-time demo credential file in the ignored runtime directory. Review human-readable results before marking a check complete. Publish only aggregate measurements and synthetic captures.

## Isolated Compose and verification profiles

Generate a separate random value for each local key. The Compose key INSPECTION_KEY is mandatory in the isolated evidence profile. Both the worker and processor need the same value. For a loopback profile set SITE_URL to the actual loopback origin. Production configuration additionally requires the application's HTTPS hostname, Redis, Resend and database configuration. Check the effective Compose configuration with the quiet flag so the command output contains no credentials.

To run the branch gate in an unprivileged container use COVERAGE_FILE=/app/runtime/.coverage and pytest -p no:cacheprovider. A development project can run the Django shell from the script's file contents. Example for a clean synthetic system:

```powershell
docker compose exec -T app python manage.py maintain_workspace
docker compose exec -T app python manage.py migrate --check
docker compose exec -T app python manage.py check
docker compose logs --tail 25 scanner processor worker
```

The [user workflows](WORKFLOWS.md) describe closure rules. The [release evidence](QUALIFICATION.md) includes the database restore counts and the digest test. Never run the synthetic load fixture on the data being restored.

## Recurring reviews and escalation

A policy manager who owns an approved policy can send it for review again. The approved version stays locked. Independent review still applies if enabled. Approval schedules the next review. Each attestation belongs to one person and one record version.

The worker creates one in-app reminder for the owner for a given record, date and category. Administrators see current reminders across their own workspace, with the responsible account shown for delegated work. Other members see only their own reminders. The dashboard hides reminders after reassignment, date changes or completion. The next maintenance run creates the reminder for a new owner when needed.

A rejected exception ends the request. It drops out of open assignments and overdue counts. Rejected evidence can return to review, so it stays on the owner's list and triggers a reminder once overdue. Archived policies leave the overdue list. Approved exceptions and recurring reviews have separate expiry and review reminders.

## Local report delivery and replay

Use the operator command on a synthetic workspace, with the workspace ID from the demo fixture. These example commands use ID 1. Use an unused filename inside a restricted directory and keep the SHA-256 printed by the first command separately. The receiving folder represents the local integration sandbox. It represents a single organization and refuses to replace an existing delivery.

```powershell
python manage.py sandbox_report 1 runtime/review-01.json
python manage.py sandbox_report 1 runtime/review-01.json --verify
```

New receipts use schema 2. The verifier replays schema 1 receipts with the original overdue calculation, including rejected exceptions past their due date. Schema 2 excludes those exceptions. Use the updated verifier for both versions.

The JSON consumer can read the result counts directly. The signed receipt contains a grouped set of decision inputs, the evidence coverage flag, local date, rule revision, risk threshold and saved journal head. Its contents are readable and may reveal internal compliance details. Keep it private. The receiving process verifies the signature, checks that the recorded journal prefix is still present and replays version 1 against the original facts. Later edits or a newly published threshold do not change historical outcomes. A changed result, different workspace, unrecognized version, damaged receipt or truncated journal stops verification. Preserve the original signing key or its trusted fallback with the restore environment.

For a restore, keep the web service, schedulers and workers offline. Use the dedicated synthetic restore settings and the same application signing key. Run the journal and file verifier in the restored database before reopening the service. A restore with expired, unreferenced evidence stays quarantined. Apply `python manage.py maintain_workspace` on the isolated restore after checking the policy. Each pass handles at most 100 eligible files per workspace. Repeat until the verifier succeeds. Evidence referenced as closure proof is protected. Verify the stored receipt and its independently retained digest as an additional restore check. Retention in the working database cannot remove data from pre-existing backup media. Keep backups under the retention schedule of their storage system.

## Updating the container dependencies

The inspection service uses headless OpenCV to decode JPEG and PNG files after ClamAV accepts the upload. It checks the file signature against the extension, limits decoding to six million pixels and sends a fresh three-channel PNG to Tesseract. The image libraries belong to the processor and test environments. Rebuild the processor and restart it when its lock changes.

The release builds target Linux x86-64 with CPython 3.12. The web and inspection builds verify their own `requirements-linux.txt` against the selected wheels. CI verifies `requirements-ci.txt` and checks the development inputs offline. After changing a requirement, resolve each environment in a clean Python 3.12 Linux container. Use `python -m pip install --ignore-installed --dry-run --only-binary=:all: --report report.json -r requirements.txt` in each service context. Repeat at the root with `requirements-dev.txt` for CI. Review every resolved version and origin. Copy each selected wheel's SHA-256 digest into the corresponding lock and rebuild both images.

Regenerate both CycloneDX 1.6 inventories with CycloneDX-Python 7.2.1 after changing the locks.

```sh
cyclonedx-py requirements requirements-linux.txt --sv 1.6 --output-reproducible --validate -o docs/app.cdx.json
cyclonedx-py requirements processor/requirements-linux.txt --sv 1.6 --output-reproducible --validate -o docs/processor.cdx.json
```

The web code and templates belong to root in the image. The service account writes generated assets and demo state under `/app/runtime`. The internal inspection endpoint accepts only keyed worker uploads. It rejects requests carrying a browser origin or cookies before reading the body.
