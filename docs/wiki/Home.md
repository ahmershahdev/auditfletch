<p align="center">
  <a href="https://github.com/ahmershahdev/auditfletch"><img src="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/static/brand/glacier-mark.svg" width="84" height="84" alt="Auditfletch logo"></a>
</p>
<h1 align="center">Auditfletch</h1>
<p align="center"><strong>Trace an audit finding from the original control to the evidence that closed it.</strong></p>
<p align="center">
  <a href="#run-the-demo">Installation</a> ·
  <a href="https://github.com/ahmershahdev/auditfletch/wiki/Workflows">Workspace guide</a> ·
  <a href="https://github.com/ahmershahdev/auditfletch/wiki/Architecture">Architecture</a> ·
  <a href="https://github.com/ahmershahdev/auditfletch/wiki/Qualification">Test results</a> ·
  <a href="https://github.com/ahmershahdev/auditfletch/blob/main/SECURITY.md">Security</a>
</p>

<p align="center">0.1.0-rc.1 preview · <a href="https://github.com/ahmershahdev/auditfletch/releases">Releases</a> · <a href="https://github.com/ahmershahdev/auditfletch/pkgs/container/auditfletch-app">App image</a> · <a href="https://github.com/ahmershahdev/auditfletch/pkgs/container/auditfletch-processor">Processor image</a> · <a href="https://github.com/ahmershahdev/auditfletch">Source code</a></p>

Auditfletch is a self-hosted governance, risk and compliance workspace. Owners document controls, contributors submit evidence, and reviewers decide whether the evidence covers the review period. An auditor can follow the same record chain to a finding, corrective action and sign-off.

[Local demo status and seven pending reviews](#local-demo-status)

## Explore the project

Start with a quarterly access review. The log lists both accounts, but who approved their permissions?

| Resource | What to look for |
|---|---|
| [Project page and gallery](https://ahmershah.dev/projects/auditfletch) | Compare the control, request and finding across desktop and phone layouts. |
| [Narrated walkthrough](https://ahmershah.dev/projects/auditfletch/walkthrough-720.mp4) | Follow the review and see the workspace block a premature closure. 7:25, MP4, synthetic narration. [English captions](https://ahmershah.dev/projects/auditfletch/walkthrough.vtt) |
| [Engineering article](https://ahmershah.dev/blogs/auditfletch-one-file-two-workers) | Follow one evidence file through duplicate delivery, a worker interruption and recovery. 8 min read. |
| [Case study](https://ahmershah.dev/blogs/auditfletch-case-study-closing-an-access-review) | See why a file with two reviewed accounts can leave the approval question open. 8 min read. |

## Product screenshots

<table>
  <tr>
    <td width="50%" valign="top">
      <a href="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/docs/screenshots/home.png"><img src="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/docs/screenshots/home.png" width="100%" alt="Public homepage showing the path from controls to evidence and audit review"></a>
      <br><strong>Explore the workflow</strong><br>Follow the checkpoints from a control to its review.
    </td>
    <td width="50%" valign="top">
      <a href="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/docs/screenshots/overview.png"><img src="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/docs/screenshots/overview.png" width="100%" alt="Synthetic workspace showing approved control coverage, open risks and work in progress"></a>
      <br><strong>Prioritize work</strong><br>See pending decisions, open risks and overdue assignments.
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <a href="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/docs/screenshots/evidence.png"><img src="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/docs/screenshots/evidence.png" width="100%" alt="Dark evidence detail screen with an access review export, status selector and activity history"></a>
      <br><strong>Review evidence</strong><br>Open the artifact, check its coverage dates and record a decision.
    </td>
    <td width="50%" valign="top">
      <a href="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/docs/screenshots/reports.png"><img src="https://raw.githubusercontent.com/ahmershahdev/auditfletch/main/docs/screenshots/reports.png" width="100%" alt="Reports view grouping record counts by workstream and state, with scoped export controls"></a>
      <br><strong>Report the outcome</strong><br>Check which workstreams still have open records.
    </td>
  </tr>
</table>

These screens use synthetic workspace data. Select any image to inspect the full capture.



## Run the demo

Use Python 3.12 for a local walkthrough. The development server uses SQLite and creates a development key in the ignored `runtime/` directory. It supports local text validation. Choose Docker Compose for the PostgreSQL database, task queue, isolated scanner and OCR.

### Install with Python

```sh
git clone https://github.com/ahmershahdev/auditfletch.git
cd auditfletch
python -m venv .venv
```

Activate the environment with `.\.venv\Scripts\Activate.ps1` in PowerShell or `source .venv/bin/activate` on macOS and Linux.

```sh
python -m pip install -r requirements-dev.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 127.0.0.1:8000
```

Open [the local login page](http://127.0.0.1:8000/account/login/). Use the synthetic account in `runtime/demo-account.txt`. The seeder generates a random password. Keep that file private. To try registration, use the one-time code printed in the local development console.

### Start the inspection stack

You need Docker with Compose v2 or later and enough memory for the scanner definitions. Copy `.env.example` to `.env`. Generate **three different values** by running the following command three times. Assign them to `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD` and `INSPECTION_KEY`. Set `SITE_URL=http://127.0.0.1:8000` for this loopback profile.

```sh
python -c "import secrets; print(secrets.token_urlsafe(64))"
python -c "from pathlib import Path; Path('runtime').mkdir(exist_ok=True)"
docker compose config --quiet
docker compose up -d --build --wait
docker compose exec app python manage.py seed_demo
docker compose cp app:/app/runtime/demo-account.txt ./runtime/docker-demo-account.txt
docker compose ps
```

The two profiles use different databases and share the default port. Stop the development server before starting Compose. Check [service startup and recovery](https://github.com/ahmershahdev/auditfletch/wiki/Operations) if a document stays queued while the scanner initializes.

## Technology

| Layer | Implementation |
| --- | --- |
| Browser | Django templates, responsive CSS, JavaScript, Inter and Manrope |
| Application | Python 3.12, Django 5.2, Gunicorn and a read-only OpenAPI 3.1 interface |
| Records and jobs | PostgreSQL 17, Redis 7, Celery workers |
| File inspection | Werkzeug, ClamAV, headless OpenCV and Tesseract OCR |
| Operations | Docker Compose, Caddy for the HTTPS configuration and WhiteNoise for static assets |
| Verification | pytest, coverage.py, Chromium, Firefox, WebKit, Playwright, Istanbul and k6 |

## Read a record

Sign in and open the [session API schema](http://127.0.0.1:8000/workspace/api/v1/openapi.json). To browse a control register, request [the first page of controls](http://127.0.0.1:8000/workspace/api/v1/records/?kind=controls&page=1). The endpoint returns up to 50 records. Use `GET /workspace/api/v1/records/{id}/` to inspect a record by UUID. The API uses the active membership. An authenticated request for another organization’s record returns 404.


## How a review works

A quarterly access check starts with an owner and a due date. The owner requests an account list. A contributor uploads the export. A reviewer compares it with the approved list and can reject it with a note. If the audit uncovers an old administrator account, the owner removes that access and supplies fresh proof. The reviewer verifies the fix before closing the finding and the audit.

| Task | What the workspace records |
| --- | --- |
| Set up controls and policies | The framework, owner, department, version, review cycle and attestations |
| Assess a risk | Likelihood, impact, a linked control and the response decision |
| Collect evidence | A request, coverage dates, file digest, inspection state and reviewer decision |
| Run an audit | Scope, sample, checklist, findings, linked actions and closure evidence |
| Report and recover | Coverage gaps, aging, scoped exports, signed event history and restore verification |

## Architecture

Django handles browser changes and scoped API reads. A Celery worker leases pending files in PostgreSQL. The inspection service receives bounded bytes and returns inspection results. It has no workspace database credentials.

```mermaid
flowchart LR
    User[Browser] -->|Local HTTP| Web[Django and Gunicorn]
    Client[Session API client] -->|Read only| Web
    Web -->|Scoped records and files| DB[(PostgreSQL)]
    Web -->|Queue and rate limits| Cache[(Redis)]
    Cache -->|Task IDs| Worker[Celery worker]
    Worker <-->|Leases and results| DB
    Worker -->|File inspection| Inspector[Werkzeug processor]
    Inspector -->|Stream| AV[ClamAV]
    Inspector -->|Image text| OCR[Tesseract]
```

## Data model

A record represents a control, policy, risk, request, evidence item, audit, finding, action or exception. The parent link ties related work together. A separate optional reference points to closure evidence. Every decision names a record version.

```mermaid
erDiagram
    ORGANIZATION ||--o{ MEMBERSHIP : includes
    USER ||--o| MEMBERSHIP : joins
    ORGANIZATION ||--o{ WORKSPACE_POLICY : versions
    ORGANIZATION ||--o{ RECORD : scopes
    USER ||--o{ RECORD : owns
    USER ||--o{ RECORD : creates
    RECORD |o--o{ RECORD : parent_of
    RECORD |o--o{ RECORD : proves_closure_of
    RECORD ||--o| EVIDENCE_FILE : attaches
    RECORD ||--o{ DECISION : receives
    USER ||--o{ DECISION : signs
    ORGANIZATION ||--o{ EVENT : logs
    RECORD |o--o{ EVENT : concerns
    USER ||--o{ EVENT : performs
    RECORD ||--o{ REMINDER : schedules
    USER ||--o{ REMINDER : receives
```

The [architecture guide](https://github.com/ahmershahdev/auditfletch/wiki/Architecture) explains team access, decision rules, data ownership, background processing and report replay.


## Security and deployment

Use synthetic evidence for the demo. Members of the same workspace can read records across departments. A department is an ownership label. Store confidential evidence only where the membership boundary matches its audience.

- Invitations, roles, session revocation, optional authenticator codes and independent approval rules control who can make decisions.
- The isolated processing profile holds uploads until inspection finishes. Read permissions, inspection state, dates and digest checks govern further use.
- Retention can remove eligible file contents. Closure proof stays protected. Keep a separate checkpoint and test restoration with the original signing key.
- Use the [private reporting instructions](https://github.com/ahmershahdev/auditfletch/blob/main/SECURITY.md) for sensitive concerns. See [security engineering](https://github.com/ahmershahdev/auditfletch/wiki/Security) for the threat model and [operations](https://github.com/ahmershahdev/auditfletch/wiki/Operations) for HTTPS, mail and restore requirements.

## Search and discovery

The public catalog provides canonical links, page-specific descriptions, social previews, breadcrumbs and JSON-LD. Check [the sitemap](http://127.0.0.1:8000/sitemap.xml) against [robots.txt](http://127.0.0.1:8000/robots.txt) after changing the site origin. Account and workspace surfaces use noindex directives. Authentication and organization scoping enforce access.

The [short public index](https://github.com/ahmershahdev/auditfletch/blob/main/llms.txt) and [expanded index](https://github.com/ahmershahdev/auditfletch/blob/main/llms-full.txt) describe the public site. The loopback crawl checked 13 routes. Search indexing and visitor performance require observations from a live deployment.

## Test the candidate

Run from the project root with the development environment active. Browser instrumentation requires Node.js 22 and its lockfile. Use a disposable database for concurrent and seeded scenarios.

```sh
npm ci --ignore-scripts
python -m playwright install chromium
python manage.py check
python manage.py makemigrations --check --dry-run
python -m ruff check governance auditfletch processor scripts
python -m pytest -q
python scripts/browser_interactions.py
python -m pytest -q scripts/browser_review.py
```

| Verification | Result |
| --- | --- |
| [CI tests](https://github.com/ahmershahdev/auditfletch/actions/runs/51850068133) | 104 Python tests, 33 subtests and 12 Chromium journeys passed. |
| Python application coverage | All 2,042 measured statements and 654 branch outcomes covered. |
| Instrumented browser JavaScript | All 589 statements, 89 functions and 290 branch outcomes covered. |
| Responsive workflows | Keyboard and recovery checks passed in Chromium, Firefox and WebKit at phone and desktop widths. |
| Concurrent roles | Five clients across five roles, then ten across all eight roles |
| Evidence batch | 499 accepted files and one expected rejection out of 500 |
| Session soak | 25 active sessions for ten minutes, 3,102 requests, zero HTTP failures, p95 of 222 ms |

## Local demo status

The project owner accepted the supervised local demo under [LH-08](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#lh-08-local-handoff) at [`b4d14b2`](https://github.com/ahmershahdev/auditfletch/commit/b4d14b2c4eae524c02aee19c45abed7c7a70e21a). Run it on the local machine with synthetic data. Seven decisions remain with the reviewers below before full roadmap sign-off.

**Sign-in performance needs a retest.** Three of eight 25-client bursts exceeded the four-second target. During the [latest run](https://github.com/ahmershahdev/auditfletch/wiki/Qualification#handoff-recheck), p95 reached 4.53 seconds while host CPU averaged 97.7%. All 35 functional checks passed. Ten clients signed in and 15 received retry guidance. The [earlier trials](https://github.com/ahmershahdev/auditfletch/wiki/Qualification#latency-repeats) include all seven previous bursts and three staged spikes.

| Record | Responsible roles | What to verify |
|---|---|---|
| [AR-01](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#ar-01-account-and-worker-controls) | Independent application reviewer and worker operator | Verify account permissions, session changes and recovery after the inspection service stops. |
| [PR-02](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#pr-02-policy-owner-and-reviewer) | Policy manager and a separate reviewer | Check two approval cycles, due dates and one attestation per approved version. |
| [EV-03](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#ev-03-evidence-processing) | Scanner operator and evidence reviewer | Approve the definition set and compare extracted text and digests with representative samples. |
| [AC-04](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#ac-04-archive-custody) | Independent archive custodian | Retrieve the checkpoint from separate storage, compare the restored journal and issue a dated retention receipt. |
| [RC-05](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#rc-05-receiving-team-and-restore) | Receiving team and recovery operator | Confirm delivery totals, duplicate handling and recovery under the receiver?s retention policy. |
| [AX-06](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#ax-06-accessibility-and-device-review) | Accessibility reviewer | Observe keyboard, touch and screen reader behavior on physical devices, including search and error recovery. |
| [OP-07](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#op-07-operations-and-independent-review) | Service operator and independent reviewer | Repeat the sign-in test on a quiet host, investigate any further misses and record the operational assessment. |

Open the matching record above and use the [decision form](https://github.com/ahmershahdev/auditfletch/wiki/Reviews#decision-form) to submit a dated decision through a [pull request](https://github.com/ahmershahdev/auditfletch/blob/main/docs/REVIEWS.md). Keep restricted evidence with its custodian.

## Project resources

[Setup and recovery](https://github.com/ahmershahdev/auditfletch/wiki/Operations) · [Workspace guide](https://github.com/ahmershahdev/auditfletch/wiki/Workflows) · [Architecture](https://github.com/ahmershahdev/auditfletch/wiki/Architecture) · [Design](https://github.com/ahmershahdev/auditfletch/wiki/Design) · [Test matrix](https://github.com/ahmershahdev/auditfletch/wiki/Quality) · [Release checks](https://github.com/ahmershahdev/auditfletch/wiki/Verification)

[Contributing](https://github.com/ahmershahdev/auditfletch/blob/main/CONTRIBUTING.md) · [Code of conduct](https://github.com/ahmershahdev/auditfletch/blob/main/CODE_OF_CONDUCT.md) · [Security policy](https://github.com/ahmershahdev/auditfletch/blob/main/SECURITY.md) · [Apache License 2.0](https://github.com/ahmershahdev/auditfletch/blob/main/LICENSE)
