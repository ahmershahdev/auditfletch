# Auditfletch enterprise delivery roadmap

All ten milestones are planned and tracked. Incrementally implement, test and verify each workstream. Dates remain open until estimated. Each milestone has one tracking issue with two detailed workstreams and explicit acceptance checks.

## M1 - Product research, domain architecture and delivery foundation

- [ ] Define product scope, roles, journeys, original design and accessibility targets. Analyze at least three relevant design/product references and meaningful industry workflows. Document role/action matrix, logical ERD, architecture, domain invariants, security threats, data licensing and local sandbox boundaries. Roles: Control owner, policy manager, evidence contributor, auditor, reviewer, risk manager, administrator.
- [ ] Establish repository conventions, pinned toolchains, modular architecture, API contracts, fixtures, Compose plan, CI and test strategy. Planned stack: Python, Django/DRF, Flask for dedicated ingestion or processing APIs, Celery, PostgreSQL, Redis, Pandas/Polars or specialized Python libraries, accessible web console, OpenAPI and Docker Compose.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M2 - Secure platform, identity and test foundation

- [ ] Implement supported registration/invitation, verified normalized unique and non-disposable email policy, strong password authentication and MFA where accounts apply, scoped RBAC/tenancy, session/token lifecycle, admin bans/appeals and role/action tests.
- [ ] Implement typed validation, protected API, CSRF and nonce CSP for browser surfaces, rate limits, authorization and safe projections, audit, quarantine scanning, signature/replay defense, secure local configuration, CI gates and baseline integration/smoke tests. Add framework and worker security controls.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M3 - Control framework and policy registry

- [ ] Organization/department structures, configurable control frameworks, policy versioning, scoped ownership, attestations and review cycles.
- [ ] Risk register, likelihood/impact rubric, control mapping, remediation actions, due dates and policy editor.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M4 - Evidence collection and document processing

- [ ] Evidence requests, secure file quarantine, OCR/text extraction worker, metadata and provenance, evidence hashes/versioning.
- [ ] Typed rules check evidence completeness, link evidence/control/period, review/accept/reject, safe extraction and document search.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M5 - Audit and remediation lifecycle

- [ ] Audit scope, plan, checklist, assignment, sampling workflow, findings, severity, review and signed approval.
- [ ] Remediation action tracking, exception and risk acceptance workflow, closure evidence, overdue notifications and immutable history.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M6 - Reporting and team operations

- [ ] Dashboards, framework coverage, evidence expiry, issue aging, role-scoped export, report templates and auditor read-only modes.
- [ ] Configurable workflow approvals, external integration sandbox, retention, audit logging, manager review and secure notifications.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M7 - Python document/rule automation and integrity

- [ ] OCR and structured field extraction with confidence/manual review, versioned rules, duplicate detection and deterministic workflow scheduling.
- [ ] File corruption and malicious content tests, permission-aware search, evidence chain integrity, large batch processing and recovery.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M8 - Design excellence, security and operational resilience

- [ ] Complete purposeful mobile/web interfaces and all loading, empty, errors, offline/reconnect, accessibility, dark/light/system themes and responsive workflows. Add public-page SEO, structured data, breadcrumbs, clean URLs, gzip/Brotli, safe caching/invalidation, 404, public-only llms.txt and performance/visual reviews where relevant.
- [ ] Verify threat model, injection, access/tenant checks, signatures and audit, replay/races, abuse controls, resource/PDoS, malicious/corrupt file quarantine and scanner failure, secret/dependency/container scans, data retention, backup/restore, observability and safe recovery. Regulatory/employee records, forged evidence, unauthorized document access, rule changes, malicious uploads or extracted instructions, false compliance claims; demonstrate configurable controls, not legal certification.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M9 - Full branch coverage, E2E, concurrent users and stress repair

- [ ] Require 100% scoped first-party project-wide branch coverage with module gates and documented generated/vendor exclusions only. Build role/action-to-test matrix. Exercise every supported task, failure, retry and denied action with unit, integration, contract, E2E and specific regression tests. pytest unit/integration with deterministic fixtures, Django ORM/database transactions and Flask process/API contracts, Celery worker integration, failure and retry/replay, parser/adversarial edge cases and explicit worker concurrency. Benchmark memory/runtime and throughput on seeded batch/stream workloads.
- [ ] Run local Docker-backed smoke and complete workflows with 5 then 10 independent concurrent users or clients across roles, including race barriers. Use native E2E for mobile and Playwright for browser surfaces; run k6 load/stress/spike/soak on local environment, container restarts, faults, backup/restore, security and usability. Record failures, repair bugs, add regressions and rerun.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.

## M10 - Release validation, portfolio documentation and wiki

- [ ] Reproduce clean clone build and seed, run full CI/coverage, E2E and 5/10-user scenarios, load/stress, security, data integrity and stack-specific evaluation. Fix release blockers and retest. Publish measured reports, reproducible commands, limitations, SBOM, local Docker demo and release tag. Hosted deployment optional.
- [ ] Create original logo, actual architecture/ERD and stack diagrams (Mermaid), accurate setup, demo, API/user guides, model cards where appropriate, real screenshot grid (2x2 or 3x3) with alt text and aligned formatting. Update accurate public llms.txt/llms-full.txt and GitHub wiki/sidebar. Verify links and real evidence.

**Exit criteria:** Both workstreams meet acceptance, required checks pass, risks and actual verification are documented. Update tests and final evidence before closing the milestone.
