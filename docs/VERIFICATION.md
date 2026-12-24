# Verification results

## Current qualification

See [local release evidence](QUALIFICATION.md) for measured branch counts, browser results, worker batch, scanner fault, backup restore, workload parameters and open release checks. The results below describe earlier revisions.

## Historical navigation refinement

- 28 application tests passed on SQLite and 28 passed on PostgreSQL with Redis. The navigation markup regression is included in the suite. The 90% combined coverage gate passed.
- Chromium passed 26 interaction assertions for chevron alignment, open/close animation, rotation, exclusive dropdowns, keyboard Enter/Space/Tab/Escape, focus restoration, outside-click dismissal, mobile menu behavior, reduced motion and zero JavaScript errors.
- The final Docker application passed six viewport geometry checks at 320, 360, 390, 768, 1024 and 1440 pixels. Open menus fit within the viewport, with no horizontal overflow or header overlap.
- Final homepage Lighthouse mobile scores were Accessibility 100, Best Practices 100 and SEO 100, with 48 checks passed.
- The release target is local-only. The Docker application and its databases remain healthy, and hosted deployment is outside scope.

## Glacier redesign and account verification

- 27 tests passed on SQLite and on PostgreSQL with Redis, including the ten-client concurrency test.
- Combined coverage is 90.13%, with 1,224 of 1,312 statements and 283 of 360 branches covered. The 90% application coverage gate passed.
- The one-time code tests verify a ten-minute lifetime, a five-attempt ceiling, invalidation on resend, expiry, activation replay and password-recovery replay. The Resend adapter and Google v2/v3 checks use mocked provider responses for deterministic verification.
- Chromium verified the new product dropdown, 13 public pages, workspace-wide search, password visibility and strength feedback, theme changes, native themed select support and a 390 px mobile viewport with a 390 px document width. The recorded browser paths reported zero JavaScript errors.
- The final glacier-blue homepage achieved Lighthouse mobile scores of 100 for accessibility, best practices and SEO, with 48 checks passed and zero failed after contrast refinements.
- The original 3D hero was optimized to a 94,766-byte WebP. The regenerated social preview is 1200 × 630 pixels and the raster icons are 64 × 64 and 180 × 180 pixels.
- Resend delivery uses the development console in the current local environment. Google reCAPTCHA is disabled because no keys are configured; honeypot checks and rate limiting remain active.

## Previous implementation baseline

The following checks were run on the local development environment using synthetic records.

| Check | Observed result |
|---|---|
| Django system and migration checks | Passed |
| SQLite automated suite | 22 tests passed |
| PostgreSQL and Redis automated suite | 22 tests passed, test database teardown succeeded |
| Combined statement and branch coverage | 92% (1,046 of 1,109 statements and 231 of 282 branches) |
| Docker Compose build and health | App, PostgreSQL and Redis healthy |
| Seeded demo | Authenticated HTTP sign-in returned 200 and verified workspace content |
| Concurrent transition barrier | Ten independent authenticated clients, one successful update, nine conflict responses, one history event |
| Chromium desktop and mobile workflows | Registration, control creation and transition, seeded overview, evidence, reports, account security, navigation, theme and logout exercised |
| Mobile viewport | 390 px viewport, 390 px document width, zero browser JavaScript errors in the recorded workflow |
| Lighthouse mobile homepage | Accessibility 100, Best Practices 100, SEO 100, 49 checks passed |
| Local cold homepage trace | LCP 1.74 s, CLS 0.00, TTFB 19 ms, unthrottled lab observation |
| Local HTTP load smoke | Five concurrent clients, 50/50 HTTP 200, p95 1,148.9 ms; ten concurrent clients, 100/100 HTTP 200, p95 387.0 ms |
| Production-mode serving check | Home and discovery endpoints returned 200, HSTS and CSP nonce present, manifest fingerprinted CSS served with Brotli and immutable public cache |
| PostgreSQL backup and restore | 14 synthetic records, 14 signed events and one evidence artifact restored to a separate database; all signatures and file digests verified |
| Dependency consistency | pip check passed |
| Production deployment checks | Django check --deploy reported the optional HSTS preload warning. HTTPS, HSTS, secure cookies and configured secrets passed the deployment checks |

Coverage is computed for the authored application packages, excluding generated migrations and test code. Statement coverage was 94.3% and branch coverage was 81.9%. Tests for authentication and recovery retain the production password hasher. Domain and concurrency tests use an isolated faster test hasher to keep repeated verification practical. The HTTP smoke mixed homepage, workflow guide, discovery and health resources, with separate runs at five and ten concurrent clients.

## Behavioral coverage

- Email activation and resend, password reset, TOTP enrollment and challenge, verified replay rejection, recovery codes, enrollment cancellation and expiration.
- Invitation use and revocation, cross-organization record/API rejection, membership revision invalidation, admin restrictions.
- Full control/request/evidence/audit/finding/remediation workflow, version conflicts, risk scores, linked record prefill and invalid transitions.
- Invalid, malformed, oversized, duplicate and tampered evidence. Search injection input, formula-safe CSV report projection, signed history modification and gap detection.
- CSRF, CSP nonce uniqueness, headers, anonymous API access, rate limits including trusted proxy IP handling, size limits, safe public discovery caching and real error statuses.

## Visual evidence

See the [README screenshot grid](../README.md#product-screenshots). All screenshots show the actual local running application with synthetic information.

## Remaining release qualification

The [release ledger](QUALIFICATION.md#release-sign-off) records the current evidence and outstanding release checks. External hosting remains outside the local demo target.
