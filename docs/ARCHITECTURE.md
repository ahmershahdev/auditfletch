# Implemented architecture

Auditfletch uses Django for the browser, authentication and workflow mutations. PostgreSQL stores the records and evidence. Celery workers use Redis to schedule processing and deadlines. A private Werkzeug processor inspects bytes using ClamAV and runs OCR with Tesseract. Desktop development supports SQLite and process-local caching.

```mermaid
flowchart TD
    U[Browser on loopback] --> W[Gunicorn / Django]
    W --> A[Authentication and tenant authorization]
    A --> D[Record workflow services]
    D --> P[(PostgreSQL)]
    A --> R[(Redis)]
    R --> T[Celery evidence and workspace tasks]
    T <--> P
    T --> F[Internal Werkzeug processor]
    F --> C[ClamAV scanner]
    F --> O[Bounded Tesseract OCR]
    D --> E[Quarantined files and SHA-256 digests]
    E --> P
    D --> H[Signed history and completeness checks]
    H --> P
    W --> S[Public website, guide and discovery files]
    W --> M[Resend activation and recovery]
```

The web and API entry points enforce scope before fetching records. Role-specific creation and edit permissions live in the workflow module. Record writes and transitions acquire an organization lock and validate the current record version. Related records are constrained to the current organization and expected parent type. Audit and finding closure checks run within the same transaction.

Each upload has a persistent job state, filename, size and digest. The worker obtains a two-minute lease in the database, verifies the digest, and sends the bounded file and an extension to the inspection network. It waits outside the database transaction. The processor streams the file to the scanner and extracts text from supported formats. Only the current lease may save the result. A signature records the outcome. File access, acceptance and evidence-backed closure require an eligible inspection state. The artifact check recomputes the digest before download.

All user writes recheck membership revision under an organization lock. Optimistic record versions protect forms and transitions. Snapshots include evidence dates, departmental metadata, checklist, sample, review interval and remediation proof. A policy revision freezes the configured review and reporting rules. Per-record decisions store actor, action, rationale, revision and expiry. A database constraint deduplicates attestations. The reminder job uses one row per due date, owner, category and record. Its dashboard query filters by current owner, due date and organization.

```mermaid
erDiagram
    USER ||--o| MEMBERSHIP : belongs_to
    ORGANIZATION ||--o{ MEMBERSHIP : includes
    ORGANIZATION ||--o{ INVITATION : issues
    ORGANIZATION ||--o{ RECORD : owns
    RECORD |o--o{ RECORD : links
    ORGANIZATION ||--o{ WORKSPACE_POLICY : configures
    MEMBERSHIP ||--o| SUSPENSION : may_receive
    RECORD ||--o{ DECISION : records
    USER ||--o{ DECISION : makes
    USER ||--o{ REMINDER : receives
    RECORD ||--o{ REMINDER : schedules
    RECORD |o--o{ RECORD : backs_closure
    RECORD ||--o| EVIDENCE_FILE : contains
    RECORD |o--o{ EVENT : changes
    ORGANIZATION ||--o{ EVENT : records
    USER ||--o{ EVENT : acts
    USER ||--o| ACCOUNT_SECURITY : protects
    USER ||--o{ RECORD : assigned
    USER ||--o{ RECORD : creates
    USER ||--o{ SUSPENSION : imposes
    USER ||--o| PASSWORD_RECOVERY : requests
    USER ||--o| EMAIL_ACTIVATION : activates
```

The Record kind distinguishes controls, policies, risks, exceptions, requests, evidence, audits, findings and actions, each with an allowed relationship and transition graph. All share version, owner, organization, description, due date and history. Risk records additionally have likelihood, impact and severity. The workspace API provides paginated session-scoped read projections and an OpenAPI description.

## Implemented role and action matrix

| Role | Create workflow records | Review and decisions | Team administration |
|---|---|---|---|
| Administrator | All record kinds | Allowed transitions for all records | Invite, revoke invitations, change non-admin roles and access |
| Control owner | Controls, evidence requests, evidence, remediation | Operational transitions on owned or created records | â€” |
| Policy manager | Policies | Operational transitions on owned or created policies, including resubmission of owned approved versions | â€” |
| Evidence contributor | Evidence | Submit and progress owned or created evidence for review | â€” |
| Read-only auditor | Read and export within the organization | No record changes or attestations | Access denied |
| Auditor | Evidence requests, audits, findings | Operational transitions on owned or created records | â€” |
| Reviewer | â€” | Review-state decisions and transitions on records created by other users | â€” |
| Risk manager | Risks, remediation | Operational transitions on owned or created records | â€” |

Authenticated members can read organization-scoped records. Edits require a permitted role and ownership or creation authority, with administrator access across the organization. Decision-state records retain their history through workflow transitions. Signed history exports are available to administrators, auditors and reviewers.

## Infrastructure

- Python 3.12, Django 5.2 LTS, Django ORM, PostgreSQL 17, Redis 7, WhiteNoise, Gunicorn and Caddy.
- Browser templates use progressive enhancement with minimal vanilla JavaScript.
- Redis provides shared request counters and the Celery broker. Scheduled tasks reread the database. The scanner and processor have no public ports.
- WhiteNoise creates compressed fingerprinted assets. Public discovery files have content-derived ETags. Private pages and authenticated responses have no-store cache control.
- Production startup requires environment-supplied secrets, database configuration, Redis, Resend and HTTPS configuration.

See [operations](OPERATIONS.md) and [verification](VERIFICATION.md). The roadmap records the remaining enterprise extension work.

## Processing and scheduling

A request links a control to one or more uploads. Each upload has an immutable file association and separate acceptance state. The isolated processor has no database or broker credentials. The web app waits for an inspection result before offering download or review. The worker signs the resulting state inside the same organization lock as the file update. A stale worker has to match the scan lease and stored digest. The signed text snapshots use the actor and previous signature. A missing external anchor still permits undetectable truncation at the end of a chain. Preserve independent backups for reconciliation.

The daily review interval is measured from approval. Every new approval creates a decision for the new version and sets its next deadline. The choice of independent review prevents the creator or owner from recording the final decision. Administrators can publish a newer policy revision, including a retention period or risk threshold. Reminders appear in the assigned owner's workspace, where authenticated access and the current organization filter still apply.

A credentialed read of the sandbox endpoint aggregates counts by record kind and state. The operation has no external destination. It includes no titles, email addresses, record bodies or files. Each CSV export uses the current organization and an owner constraint for operational roles. [Operations](OPERATIONS.md) covers configuration and [the workflow guide](WORKFLOWS.md) maps each rule to a console action.

## Report replay and journal checkpoints

The report page streams workspace records in batches with a database existence check for accepted, in-period evidence. Six versioned checks consume those facts. Counts include every match. Each rule keeps at most ten record examples for the page. The operator sandbox delivery groups equivalent rule inputs, omits titles, actor names and uploaded bytes, and records the date, revision, threshold, totals and verified journal head in a signed receipt. The receiver verifies that receipt against the saved history prefix and runs the original rule version on the archived data. Aggregate delivery works on a private local filesystem. The preview endpoint continues to serve scoped status counts.

The operator controls where receipts are stored. Each checkpoint covers events up to its recorded head. A separate custodian must protect a copy and its expected digest against receipt replacement. The journal protects the decision history. The receipt records how the application evaluated the then-current inputs. File digests and proof references remain subject to the artifact lifecycle and restore checks.

## Foundation acceptance and toolchain

The supported user journey starts with a workspace administrator inviting colleagues. A control owner assigns a policy, a contributor supplies a file, and a reviewer checks it. An auditor samples records and raises a finding. The owner links a remediation action, and a reviewer verifies closure. The risk manager may assess residual risk separately. Read-only observers can inspect the outcome. The [workspace guide](WORKFLOWS.md) maps those tasks to the console. The [design notes](DESIGN.md) record product comparisons, visual research and browser checks. The [threat model](SECURITY-ENGINEERING.md) and [operations manual](OPERATIONS.md) define the trust boundaries.

| Area | Contract or invariant | Local proof |
|---|---|---|
| Invitations and membership | Registration ties the normalized account to a single organization. Membership changes invalidate older access. | Identity tests and `test_invitation_is_single_use_and_scoped` |
| Control owners and policy managers | A new control or policy has a workspace owner. Renewals preserve the previously approved decision. | `test_optimistic_conflict_and_policy_history` and `test_two_policy_cycles_keep_review_and_attestations_distinct` |
| Evidence contributors | Requests and uploaded evidence belong to the same organization. Review depends on artifact state and coverage dates. | `test_full_evidence_and_audit_lifecycle` and the inspection batch |
| Auditors, reviewers and observers | Findings keep audits open. Observers have read-only access. Workspace rules can require separate reviewers. | `scripts/browser_review.py`, `test_workspace_rules_and_approval_scope` |
| Risk managers | Risk scores and time-based checks respect workspace policy. | `test_risk_policy_and_report_search` and history replay |
| Administrators | Deadline escalation stays within the workspace. Retention honors referenced proof. | `test_manager_alerts_are_current_and_limited_to_their_workspace`, restore quarantine test |
| Session API | Workspace list and detail use safe methods and return scoped data. The session schema is available at `/workspace/api/v1/openapi.json`. | `test_api_and_completeness_rules` and scoped record tests |
| Inspection service | Werkzeug handles bounded processing requests and Celery maintains leases. The database owns retry state. | Processor test suite, service outage and batch qualification |

The [demo build inventory](demo-build.json) records all six local image IDs, registry digests where available, tool versions and source input checksums. The Python packages and browser coverage dependency use exact versions and a lockfile. Use the captured digests to compare a local build. Registry tags can advance between builds. The local qualification uses generated workspaces, fixture emails on test domains and synthetic documents. Use unique test-only signing material. No customer data or third-party certification datasets are needed. The Inter and Manrope license files accompany the self-hosted fonts. The alpine art was generated for this project. Product references supply workflow research and the external reference designs retain their original rights.

Django serves a session-authenticated, read-only JSON API using its existing views and OpenAPI contract. Browser writes continue through Django forms and the workflow service. Werkzeug handles inspection. Specialized file libraries perform the extraction. This project has a browser interface and supports mobile web layouts.
