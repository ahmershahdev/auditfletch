# Security engineering and threat model

Status: planned controls and release requirements. Implement and verify controls during each milestone, starting with identity and request boundaries in M2.

## Security baseline

- Use OWASP ASVS 5.0 Level 2 as a traceable control baseline. Maintain a threat model with assets, trust boundaries, abuse cases, controls, residual risk, security test identifiers and evidence. Review OWASP API, web and generative-AI risks.
- Validate requests at every boundary with typed schemas, field allowlists, strict size/depth limits and safe output encoding. Reject MongoDB operator injection, SQL injection if SQL is introduced, mass assignment, prototype pollution, template/command injection, path traversal, unsafe redirects, SSRF, XXE, XSS, CRLF, request smuggling and insecure deserialization. Allowlist query filters and projections to prevent overfetching private fields. Use parameterized queries and safe driver APIs.
- Authenticate with verified, normalized, unique email and email ownership checks; disposable-domain detection with maintained policy/list, typo feedback and review path for false positives. Strong passwords (length, breached-password blocklist, no arbitrary forced rotation), Argon2id or an appropriately configured vetted password hasher, MFA and recovery codes, hashed expiring one-time verification/reset tokens, session revocation, secure HttpOnly SameSite cookies, rotation and replay defense. Avoid enumeration, brute-force lockout abuse and credential stuffing. Recovery and invite flows receive equal protection.
- Enforce RBAC, tenant/object/field-level authorization and least privilege for services, owners and admins. Reject IDOR/BOLA, privilege escalation, stale access, cross-tenant query/cache leaks, and unauthorized GraphQL/API projections if applicable. Re-check permissions for every sensitive action.
- Apply CSRF tokens and origin checking for cookie-authenticated mutations, nonce-based CSP (fresh per HTML response, no unsafe-inline/eval), HSTS when HTTPS is active, restrictive framing, MIME sniffing and referrer/permissions policy, CORS allowlists, HTTPS and secure cookie settings. Test headers and session handling. Local development has an explicitly isolated configuration.
- Rate limits and throttling per IP/account/tenant/route, auth and sensitive operation quotas, payload/connection/request timeouts, concurrency and queue caps, slow-client protection, resource ceilings, backpressure and graceful 429/503; guard DoS, application-layer flooding and permanent denial-of-service (PDoS) scenarios such as destructive state changes or resource exhaustion. Never claim full DDoS immunity.
- Record suspicious activity, temporary cooldowns/suspensions, reviewed permanent bans and scoped blocklists for accounts, tokens and abusive sources. Include reason, actor, duration, expiration, revocation and appeal/unban. Prevent evasion without collecting unnecessary PII. Enforce at API, sockets, background jobs and AI action boundaries.
- Audit security and business events with actor, tenant, request ID, action, outcome, timestamp, policy decision and redacted before/after fields as appropriate. Tamper-evident append-only audit records; hash chain or signature with verification and restricted keys where integrity requirements warrant. Keep secrets and raw sensitive prompts out of logs.
- Store secrets only in environment/secret stores, never in Git, images, frontend bundles or model artifacts. Use key rotation, short-lived scoped service credentials, secure random tokens and encryption in transit/at rest according to data risk. Verify HMAC or asymmetric digital signatures for webhooks and signed business artifacts, validate timestamps, prevent replay and use constant-time verification through established libraries.
- Apply transactions, unique constraints, atomic conditional updates, optimistic versions, idempotency keys, outbox/inbox deduplication, lease expiry, and retry policies to preserve invariants under duplicate/out-of-order events, race conditions, timeouts and concurrent requests. Validate stale edits and compensation paths.
- Keep public media and private objects separate. Upload to quarantine, allowlist extensions and MIME/magic bytes, enforce per-file/user/tenant quotas and decompression limits, reject truncated/corrupt/polyglot/malformed content, sanitize names, re-encode images when appropriate, parse documents in constrained workers, isolate untrusted content, verify content hashes and scan with ClamAV using updated signatures. Scanner outage fails closed or leaves in quarantine. Serve screened files only with access control and safe Content-Disposition. Test with harmless EICAR fixture, malformed files, archive bombs simulated safely, oversized uploads, and path traversal cases.
- Maintain privacy-by-design, data minimization, retention and deletion rules, consent where needed, account export, backup/restore tests, secure logs, scoped access and safe demo data. Never use real customer records in test fixtures or model training without authorization.
- CI/CD: dependency/lockfile review, SAST (CodeQL or equivalent), dependency audits, secret scanning (Gitleaks), SBOM, container and IaC scan (Trivy), minimal workflow permissions, pinned action SHAs, isolated PR jobs, no untrusted PR secret exposure, reproducible artifacts, image digest pins and provenance/signatures where supported. No automatic hosted deployment without authorization. Patch cadence and security reporting in SECURITY.md.

## AI action and adversarial security

- Treat prompts, uploaded files, retrieved documents, OCR, URLs, chat history, model responses and tool results as untrusted. Enforce access checks before retrieval, use source provenance, isolate tenant embeddings, constrain egress and block unsafe remote fetches.
- Keep authoritative conversation state and permissions on the server. Do not accept forged system/tool roles, approvals, tool results or policy changes from users. Never put secrets inside model instructions.
- Separate parsing/retrieval from privileged execution. Require typed allowlisted tools, strict argument/output schemas, permission and invariant checks in the Node domain API, action-specific approval for high-risk effects, idempotency, dry-run previews, timeouts and budgets. Confirm changed plans again. No arbitrary shell, SQL, file access, URL or code execution from model output.
- Test direct and indirect prompt injection, hidden text in PDFs/images, instruction overrides, forged conversation/tool messages, encoded and multilingual payloads, data exfiltration, cross-tenant retrieval, malicious tool parameters, model denial-of-service, poisoning, answer leakage, hallucination and unauthorized action. Use benign fixtures and simulated tooling. Record legitimate task success, attack success rate, false positives and refusals separately.
- Track data provenance/licenses, train/test splits, drift, model/data versions, uncertainty, baseline comparisons and rollback. Restrict model artifacts, verify checksums, avoid unsafe pickle or untrusted deserialization, and review high-impact decisions before execution.

- For predictive/classification/speech/vision workloads, protect datasets, training configurations and model artifacts with checksums/versions, restricted access and safe loading. Validate lineage, data splits, poisoning/corruption, false positives, drift, calibration and resource limits. Model input and generated/extracted text remain untrusted. Apply prompt injection and action-tool tests if language-model actions are included in scope.

## Project-specific abuse and failure cases

Regulatory/employee records, forged evidence, unauthorized document access, rule changes, malicious uploads or extracted instructions, false compliance claims; demonstrate configurable controls, not legal certification.

Validate the complete journey using authorized/synthetic accounts and local fixtures. Record user/role, request IDs, expected/observed state, and actual remediation/retest evidence.

Control owner creates evidence request, contributor uploads synthetic document, extraction creates metadata, auditor reviews evidence, creates finding, reviewer approves remediation, signed audit export verified.

## Release evidence

Maintain a control-to-test matrix. Release gates include authorization, data integrity, malware quarantine, resource limits, secrets/dependency scans, and project-specific adversarial cases. Fix release-blocking defects and document actual results, incident response, recovery and residual issues.

## References

- [OWASP ASVS](https://asvs.owasp.org/)
- [OWASP MASVS](https://mas.owasp.org/)
- [OWASP File Upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html)
- [OWASP LLM prompt injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html)
