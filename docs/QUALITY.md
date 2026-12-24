# Verification, benchmarking and release plan

The first-party Python application uses pytest, branch coverage, server-rendered workflow tests, Celery contracts, Werkzeug inspection tests and PostgreSQL concurrency tests. CI enforces 100% measured statement and branch coverage. See [measured scope](QUALIFICATION.md) for browser and workload results.

## Tests throughout development

- Maintain a role/task/endpoint-to-test traceability matrix covering every supported user workflow, permitted/forbidden operation, domain invariant, device permission, worker job, integration, schema and error state. Test with seeded synthetic fixtures and isolated local services.
- Require **100% project-wide first-party branch coverage** in M9 and M10. Gate each authored module/language and aggregate where meaningful, transparently exclude only generated/vendor fixtures, measure line/function metrics and exception paths too, and add behavioral assertions and mutation/property-based tests for critical invariants. Verify chosen coverage tooling and collect native/Dart VM branch data where needed rather than claiming line coverage is branch coverage. Record instrumented E2E coverage where supported and explicit tests for SQL stored logic/native paths.
- Planned tooling: pytest, coverage.py branch measurement, Django tests, Werkzeug test client, contract/integration tests, Playwright, k6, Docker Compose.
- pytest unit/integration with deterministic fixtures, Django ORM/database transactions and Werkzeug process/API contracts, Celery worker integration, failure and retry/replay, parser/adversarial edge cases and explicit worker concurrency. Benchmark memory/runtime and throughput on seeded batch/stream workloads.
- Test concurrency with barriers, retries, abort and timeouts, duplicate/out-of-order events, stale versions, idempotency, state reconciliation and race conditions. Verify no cross-tenant or unauthorized actions. Test corrupt and oversized files, XSS/injection, auth/session/CSRF/CSP, throttling, bans, secret handling and resource exhaustion. Use EICAR and harmless synthetic malicious-input fixtures, with scanner unavailable/quarantine path.
- Use accessibility (automated and manual keyboard/screen reader checks), visual regression, responsive design, loading/empty/error/offline states and controlled network failure. Native mobile flows run on supported devices/emulators and public/companion web surfaces use Playwright Chromium/Firefox/WebKit.
- Use Docker Compose and isolated test services for backend, API, data stores and workers. Test clean build, seed, readiness/health, container restart, service failure, resource ceilings, queue replay, recovery, migration compatibility and backup/restore. Native emulator/device runs can use the same local containerized APIs; do not misrepresent isolated API clients as emulators or iOS support.

## Multi-user and performance gates

- Run smoke, then five independent role-based clients and ten concurrent clients through the complete workflow matrix, with distinct users, role scopes, shared operations and deterministic seed. Run real UI device/browser scenarios as available and concurrent local API clients for backend contention. If emulator capacity is limited, record device batching and combined API assertions separately.
- Reproduce each break using request IDs, console logs, network traces, screenshots, seed, error and affected invariants. Fix defects and add regression tests. Rerun affected and full suite after repair.
- Run k6 or equivalent smoke/baseline/load 5/10 users, ramped stress/breakpoint, spike and soak workloads on the isolated stack. Record p50/p95/p99, throughput, memory/CPU, queue lag, DB query performance and failure rate, with explicit per-workload budgets and environmental limits. Test overload behavior and recovery rather than treating stress as a pass when errors occur.
- For native apps measure launch, scroll/frame, battery/CPU/storage, image/media memory and reconnect timing with representative fixtures. For data/ML workloads track training reproducibility, accuracy/quality baselines, drift, inference latency/resource and pipeline integrity separate from software coverage. For SQL Server validate actual dialect, execution plans, constraints and reconciliation.
- Publish actual logs, report artifacts, branch coverage numbers, security/adversarial findings, benchmark charts, and evidence of final rerun. Record unverified device or optional deployment limits honestly.

## Project-specific journey and abuse cases

Control owner creates evidence request, contributor uploads synthetic document, extraction creates metadata, auditor reviews evidence, creates finding, reviewer approves remediation, signed audit export verified.

Regulatory/employee records, forged evidence, unauthorized document access, rule changes, malicious uploads or extracted instructions, false compliance claims; demonstrate configurable controls, not legal certification.

Include each M3–M7 subworkflow from ROADMAP.md in the test matrix. Roles: Control owner, policy manager, evidence contributor, auditor, reviewer, risk manager, administrator.

## Final completion (M10)

Verify a clean clone, install/build/seed, all test gates, final 5/10-user scenarios, benchmark and security reports, restore drill, actual screenshots and architecture, public documentation, SBOM and version release. Hosted deployment is optional.

## References

- [Stack-specific official testing or operational documentation](https://docs.djangoproject.com/en/dev/howto/deployment/checklist/)
- [Playwright](https://playwright.dev/)
- [Grafana k6 scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/)
- [OWASP ASVS](https://asvs.owasp.org/)
- [OWASP MASVS](https://mas.owasp.org/)

## Release roles and control points

| Task | Decision boundary | Checks |
|---|---|---|
| Create, edit and assign | Roles, active owner, organization, record status, access revision and version | WorkflowTests, BoundaryTests, ConcurrencyTests |
| Invite or change access | Administrator, expiring invitation and current membership. A role change revokes existing sessions. | WorkflowTests, BoundaryTests and OperationsTests |
| Approve and attest | Review status, author and owner, risk rationale and expiry, locked revision, actor and record version | WorkflowTests and OperationsTests |
| Upload and retry | Related request scope, duplicate digest and quarantined artifact. Administrators can retry a failed inspection. | OperationsTests, processor/tests.py and inspection_qualification.py |
| Accept and download | Inspection state, coverage dates for requests, digest, review note on low OCR confidence | WorkflowTests, OperationsTests and inspection outage check |
| Close an audit | Samples and checks when used, no unresolved findings, accepted remediation proof when required | WorkflowTests and OperationsTests |
| Report, preview and export | Scoped queries, owner filters, CSV formula protection and signed chain verification | WorkflowTests, OperationsTests, browser_qualification.py and verify_restore.py |
| Reminders and deletion | Hourly schedule, deadline uniqueness, optional closed-request retention and proof references | OperationsTests, auditfletch/jobs.py and maintain_workspace |
| Offline and mobile | Connection event, preserved input while page stays open, keyboard, horizontal overflow and transitions | browser_qualification.py at 390 and 1440 pixels |

The [qualification report](QUALIFICATION.md) defines the Python coverage scope. The role scripts use synthetic workspaces. Browser emulation, live network traffic, Django request clients, unit fixtures and fault injections verify different properties. Record the exact engine, fixture, duration and environment with every result.
