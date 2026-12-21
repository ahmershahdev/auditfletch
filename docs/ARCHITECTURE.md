# Proposed architecture and logical data model

Django platform for evidence-driven internal governance, audit scheduling, policy controls and accountable review workflows with Python document processing.

The design is initially a modular application with purposeful service boundaries. Validate at M1, document decisions, and update at M10 to represent implemented services. Local Docker Compose provides deterministic backend/data/worker environments, while native clients run on supported device/emulator build profiles if relevant.

```mermaid
flowchart TD
    U["Accessible operations and user web console"] --> A["Django domain, authorization and workflow services"]
    A --> P["DRF API plus scoped Flask processing API"]
    P --> D[Domain authorization and business invariants]
    D --> B["PostgreSQL, Redis and controlled object storage"]
    D --> W["Celery and Python processing workers"]
    W --> D
    D --> Q[Quarantined uploads and scanned artifacts]
    D --> O[Structured audit, metrics and traces]
    W --> O
```

## Logical ERD

```mermaid
erDiagram
    ORG ||--o{ CONTROL : owns
    CONTROL ||--o{ EVIDENCE_REQUEST : requires
    CONTROL ||--o{ EVIDENCE : supports
    AUDIT ||--o{ FINDING : records
    FINDING ||--o{ REMEDIATION : resolves
    POLICY ||--o{ POLICY_VERSION : versions
    RISK ||--o{ CONTROL : mitigated_by
```

## Planned technology

| Layer | Approach |
|---|---|
| Stack | Python, Django/DRF, Flask for dedicated ingestion or processing APIs, Celery, PostgreSQL, Redis, Pandas/Polars or specialized Python libraries, accessible web console, OpenAPI and Docker Compose |
| Domain specialization | Django DRF, Flask document-processing adapter, OCR, Celery, rule engine, PostgreSQL. |
| Quality | pytest, coverage.py branch measurement, Django tests, Flask test client, contract/integration tests, Playwright, k6, Docker Compose |
| Operations | Docker Compose, GitHub Actions, local seeded environments, health checks and observability |

## Design and ownership

- Separate presentation, domain behavior, application services, adapter/repository contracts, persistence and controlled workers. Choose data modeling, validation and transactions based on integrity requirements. Avoid unnecessary microservices and dependencies.
- Keep authoritative state in authorized application services, with scoped identifiers and ownership. Document job isolation, APIs, event schemas, signatures, replay, retry and concurrency. Mobile clients use versioned local state and reconnect reconciliation, while backend services validate permissions/invariants.
- Maintain API schema, migration/seed, integration simulator, model/data licensing where relevant, accessibility and documentation. No hardcoded credentials, sensitive sample records or real payment/medical/financial actions in demo environments.
- Define roles: Control owner, policy manager, evidence contributor, auditor, reviewer, risk manager, administrator. Establish an access matrix and data/field restrictions, audit history and deletion/retention behavior before implementing modules.
- In M1 pin toolchains and dependency versions, establish local run/test commands and meaningful ADRs. In M10 update diagrams and include final screenshots and verified build/test evidence.
