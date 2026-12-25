# Auditfletch enterprise delivery roadmap

The release target is a loopback-only Compose demonstration. Use the [workspace guide](WORKFLOWS.md) to try the implemented features and [local qualification](QUALIFICATION.md) to check the results. A checked line below records a completed workstream with evidence. An open line still has an acceptance condition to verify or implement. Milestone sign-off requires all of its exit criteria.

| Milestone | Evidence in this workspace | Remaining acceptance work |
|---|---|---|
| M1 | [Design research](DESIGN.md), [role and test traceability](ARCHITECTURE.md), migrations, fixtures, contract, CI and [local image identifiers](demo-build.json) | Local foundation checked. Reconfirm the immutable candidate before release. |
| M2 | Email verification, TOTP, scoped invitations, session revocation, role enforcement, suspension appeals and isolated inspection | Record the independent decisions in [AR-01](REVIEWS.md#ar-01-account-and-worker-controls) |
| M3 | [Control mapping, risk threshold and exception expiry](QUALIFICATION.md#workflow-acceptance), two policy cycles, dated approvals and attestations | Collect the policy manager and reviewer decisions in [PR-02](REVIEWS.md#pr-02-policy-owner-and-reviewer). |
| M4 | [500-file worker batch](QUALIFICATION.md), OCR, verified digests, retention, and a real ClamAV match on a harmless local fixture. | Complete scanner definition acceptance with the operator in [EV-03](REVIEWS.md#ev-03-evidence-processing). |
| M5 | [Six-role audit](QUALIFICATION.md), blocked premature closure, reviewed proof, event signatures and a signed journal checkpoint. | Record retention and checkpoint custody with the independent archive in [AC-04](REVIEWS.md#ac-04-archive-custody). |
| M6 | Admin deadline alerts, owner notices, read-only observer export, signed sandbox receipt and post-restore retention gate. | Obtain receiver confirmation and repeat under their recovery policy in [RC-05](REVIEWS.md#rc-05-receiving-team-and-restore). |
| M7 | [Mixed load and verified restore](QUALIFICATION.md#combined-workload-and-restore), review notes, scheduled reminders, 500-file batch and schema 1 replay | Both local checks passed. Repeat after changing worker limits or the inspection stack. |
| M8 | [26 public accessibility observations](QUALIFICATION.md), responsive workspace, theme, keyboard, backup quarantine and scanner checks. | Record [assistive technology checks](REVIEWS.md#ax-06-accessibility-and-device-review) and [independent review](REVIEWS.md#op-07-operations-and-independent-review). |
| M9 | [Workflow checks](QUALIFICATION.md#workflow-acceptance), 25 staged sessions, eight roles in the ten-client run, retry guidance, keyboard recovery and a mixed worker run | Record physical-device results and review the timing misses. The last three sign-in bursts and two staged spikes passed. [Retest details](QUALIFICATION.md#latency-repeats). |
| M10 | [Clean checkout](QUALIFICATION.md), migration, seed, restore, SBOM comparison, guide, screenshots, diagrams and wiki sources | [Owner accepted the supervised local demo](REVIEWS.md#lh-08-local-handoff) at `b4d14b2`. The seven designated reviews remain open for full milestone sign-off. |

The [workflow results](QUALIFICATION.md#workflow-acceptance) connect the checked implementation items to repeatable scenarios. An independent review, receiver confirmation or separate archive requires evidence from its owner. The detailed criteria below preserve the original acceptance standards. See [verification](VERIFICATION.md) for previous checkpoints.

## Review decisions

The owner accepted a supervised loopback demo on 26 December 2026. See the
[handoff record](REVIEWS.md#lh-08-local-handoff) for the tested commit and deferrals.
The original exit criteria below still apply to full acceptance.

The [technical decisions](REVIEWS.md#technical-decisions) cover all eight records. [PR #46](https://github.com/ahmershahdev/auditfletch/pull/46) fixed skip navigation and verified duplicate worker delivery.

Use the [acceptance register](REVIEWS.md) to review a specific commit and record the outcome.
The register includes a decision form, reviewer roles and evidence links. Independent reviews
require a decision from the designated role. The owner can record local acceptance separately.

## M1 - Product research, domain architecture and delivery foundation

- [x] Define product scope, roles, journeys, original design and accessibility targets. Analyze at least three relevant design/product references and meaningful industry workflows. Document role/action matrix, logical ERD, architecture, domain invariants, security threats, data licensing and local sandbox boundaries. Roles: Control owner, policy manager, evidence contributor, auditor, reviewer, risk manager, administrator.
- [x] Establish repository conventions, pinned toolchains, modular architecture, API contracts, fixtures, Compose plan, CI and test strategy. Planned stack: Python, Django/DRF, Werkzeug for dedicated ingestion or processing APIs, Celery, PostgreSQL, Redis, Pandas/Polars or specialized Python libraries, accessible web console, OpenAPI and Docker Compose.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M2 - Secure platform, identity and test foundation

- [ ] Implement supported registration/invitation, verified normalized unique and non-disposable email policy, strong password authentication and MFA where accounts apply, scoped RBAC/tenancy, session/token lifecycle, admin bans/appeals and role/action tests.
- [ ] Implement typed validation, protected API, CSRF and nonce CSP for browser surfaces, rate limits, authorization and safe projections, audit, quarantine scanning, signature/replay defense, secure local configuration, CI gates and baseline integration/smoke tests. Add framework and worker security controls.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M3 - Control framework and policy registry

- [ ] Organization/department structures, configurable control frameworks, policy versioning, scoped ownership, attestations and review cycles.
- [x] Risk register, likelihood/impact rubric, control mapping, remediation actions, due dates and policy editor.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M4 - Evidence collection and document processing

- [ ] Evidence requests, secure file quarantine, OCR/text extraction worker, metadata and provenance, evidence hashes/versioning.
- [x] Typed rules check evidence completeness, link evidence/control/period, review/accept/reject, safe extraction and document search.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M5 - Audit and remediation lifecycle

- [x] Audit scope, plan, checklist, assignment, sampling workflow, findings, severity, review and signed approval.
- [ ] Remediation action tracking, exception and risk acceptance workflow, closure evidence, overdue notifications and immutable history.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M6 - Reporting and team operations

- [x] Dashboards, framework coverage, evidence expiry, issue aging, role-scoped export, report templates and auditor read-only modes.
- [ ] Configurable workflow approvals, external integration sandbox, retention, audit logging, manager review and secure notifications.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M7 - Python document/rule automation and integrity

- [x] OCR and structured field extraction with confidence/manual review, versioned rules, duplicate detection and deterministic workflow scheduling.
- [x] File corruption and malicious content tests, permission-aware search, evidence chain integrity, large batch processing and recovery.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M8 - Design excellence, security and operational resilience

- [ ] Complete purposeful mobile/web interfaces and all loading, empty, errors, offline/reconnect, accessibility, dark and light themes and responsive workflows. Add public-page SEO, structured data, breadcrumbs, clean URLs, gzip/Brotli, safe caching/invalidation, 404, public-only llms.txt and performance/visual reviews where relevant.
- [ ] Verify threat model, injection, access/tenant checks, signatures and audit, replay/races, abuse controls, resource/PDoS, malicious/corrupt file quarantine and scanner failure, secret/dependency/container scans, data retention, backup/restore, observability and safe recovery. Regulatory/employee records, forged evidence, unauthorized document access, rule changes, malicious uploads or extracted instructions, false compliance claims; demonstrate configurable controls, not legal certification.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M9 - Full branch coverage, E2E, concurrent users and stress repair

- [ ] Require 100% scoped first-party project-wide branch coverage with module gates and documented generated/vendor exclusions only. Build role/action-to-test matrix. Exercise every supported task, failure, retry and denied action with unit, integration, contract, E2E and specific regression tests. pytest unit/integration with deterministic fixtures, Django ORM/database transactions and Werkzeug process/API contracts, Celery worker integration, failure and retry/replay, parser/adversarial edge cases and explicit worker concurrency. Benchmark memory/runtime and throughput on seeded batch/stream workloads.
- [ ] Run local Docker-backed smoke and complete workflows with 5 then 10 independent concurrent users or clients across roles, including race barriers. Use native E2E for mobile and Playwright for browser surfaces; run k6 load/stress/spike/soak on local environment, container restarts, faults, backup/restore, security and usability. Record failures, repair bugs, add regressions and rerun.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M10 - Release validation, portfolio documentation and wiki

- [ ] Reproduce clean clone build and seed, run full CI/coverage, E2E and 5/10-user scenarios, load/stress, security, data integrity and stack-specific evaluation. Fix release blockers and retest. Publish measured reports, reproducible commands, limitations, SBOM, local Docker demo and release tag. Hosted deployment optional.
- [x] Create original logo, actual architecture/ERD and stack diagrams (Mermaid), accurate setup, demo, API/user guides, model cards where appropriate, real screenshot grid (2x2 or 3x3) with alt text and aligned formatting. Update accurate public llms.txt/llms-full.txt and GitHub wiki/sidebar. Verify links and real evidence.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.
