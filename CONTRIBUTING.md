# Contributing

1. Read the README, roadmap, architecture, design, security and quality plans.
2. Choose a milestone issue and workstream, agree on acceptance criteria and create a focused branch from main.
3. Implement the scoped capability across its normal entry points, preserving role scopes, data invariants, idempotency, error handling and existing contracts.
4. Run relevant checks using pytest, Ruff, type checks where practical, coverage.py, Django deployment check, pinned Python dependencies. Include branch coverage, integration/E2E/device evidence, security tests, model/benchmark evidence or database execution plans as applicable.
5. Submit a PR linking the milestone issue. Include implementation scope, actual verification commands/results, risks, screenshots for interfaces and migration/recovery notes.
6. Address review findings, add regression tests and update docs before merge.

Use synthetic or authorized data and licensed assets. Never commit secrets, private records, credentials, unlicensed media or real financial/health data. Report exploitable vulnerabilities privately through SECURITY.md.
