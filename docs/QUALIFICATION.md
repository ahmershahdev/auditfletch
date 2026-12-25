# Local release evidence

Scope: local application, loopback browser and synthetic Docker Compose project. No hosted release. The 100% gate covers application Python in auditfletch, governance and processor. The test files and generated migrations are omitted. Browser JavaScript, styles, templates, qualification scripts, shell commands and external software have separate functional checks. Coverage does not certify security or compliance.

The [acceptance register](REVIEWS.md) tracks the individual reviewer decisions and local handoff.

## Handoff recheck

On 26 December 2026 (UTC+05:00) the owner [accepted a supervised local demo](REVIEWS.md#lh-08-local-handoff)
of [`b4d14b2`](https://github.com/ahmershahdev/auditfletch/commit/b4d14b2c4eae524c02aee19c45abed7c7a70e21a) and deferred seven reviews. Both GitHub workflows passed
on that commit, including the [application job](https://github.com/ahmershahdev/auditfletch/actions/runs/51847710511).
The tree matched the clean checkout of `e9de881` used for the image builds.
The offline check matched the installed 31 app and six processor packages against
the inventories, applied migrations to an empty database and seeded 14 records.

A fresh, isolated loopback Compose project on that checkout passed Django's system
and migration drift checks. The [five-client and ten-client exercises](../scripts/parallel_qualification.py)
took 2.07 and 3.36 seconds respectively. The ten clients covered eight roles.
The [role exercise](../scripts/review_qualification.py) passed 72 register checks
and 24 export comparisons and verified two approval cycles.

### Shared sign-in under host load

The default three-worker, two-thread service ran the existing `sharedLogin` profile
with 25 synthetic clients from one IP. Ten opened sessions and 15 received retry
guidance. All 60 HTTP requests returned expected statuses and all 35 checks passed.
The four-second p95 gate failed. k6 exited with status 99.

| Median | p95 | p99 | Maximum | Host CPU before | Host CPU during |
|---:|---:|---:|---:|---:|---:|
| 2,384 ms | 4,527 ms | 4,569 ms | 4,581 ms | 84.0% | 97.7% |

Windows sampled total processor utilization once per second. The preceding
30 seconds yielded 29 samples. Eight samples covered the 8.02-second trial.
Host utilization includes the other programs on that machine. The measurements
cannot attribute the delay to a single process.

The follow-up required a 75-second cooldown and at least 15 samples
averaging below 25% CPU in the preceding 18 seconds.
The host never met both conditions during the observation period.
The [operations reviewer](REVIEWS.md#op-07-operations-and-independent-review)
owns the quiet-host retest before any performance commitment. Retain the same
sign-in rules, admission counts and latency budget.

## Coverage gates

Run the [application checks](../.github/workflows/application.yml) from the repository root. The coverage inventory checks every application Python file in the three packages above. The job omits migrations and tests. It fails on any missing measured statement or branch. Chromium also instruments every file under `static/js` with Istanbul. Adding an unmeasured script or missing any statement, function or branch outcome fails the interaction gate.

The local regression run on the application from PR #41 measured 2,042 Python statements and 654 branch outcomes. The expanded browser check measured 589 statements, 89 functions and 290 branch outcomes. All measured paths ran. The new search scenario covers keyboard navigation, assignment filters, a superseded response, network errors, redirected requests and recovery. The separate Django browser suite verifies live-server behavior and reduced motion. Templates, inline code, styles, build tooling, operator scripts and the load driver remain outside these numerical gates.

## Acceptance retest

The [eight technical decisions](REVIEWS.md#technical-decisions) use the following
local evidence. The load and recovery trials used the Compose application from
`5c854e7` with synthetic data. [PR #46](https://github.com/ahmershahdev/auditfletch/pull/46) adds the keyboard fix
and inspection regression at `05c40b5`.

The pull request passed both application jobs. Each ran 12 Chromium journeys,
104 tests and 33 subtests. The Python report showed all 2,042 statements and
654 branch outcomes covered within the [measured application scope](#coverage-gates).

### Worker and role checks

The new duplicate delivery case in [ConcurrencyTests](../governance/tests.py) holds
the external inspection open while another connection handles a second delivery.
The second delivery returned before the first finished. The database still showed
an active inspection, empty text and zero events. Both SQLite and PostgreSQL ended
with one call, one attempt, one signed event and no outstanding retry.

On a disposable PostgreSQL database, five concurrent clients across five roles
completed in 2.63 seconds. Ten distinct clients across eight roles took 1.96 seconds.
All 72 role checks and 24 CSV comparisons passed. The policy author received HTTP
403 on self-approval. A separate account approved both cycles and two submissions
per cycle produced one attestation per version.

### Keyboard and reflow

The new [browser test](../scripts/browser_review.py) initially failed in Chromium
because the main landmark did not receive focus. The corrected workspace passed
the targeted test in Chromium, Firefox and WebKit at 320 CSS pixels with reduced
motion. Chromium and Firefox reached the skip link using Tab. The WebKit harness
focused the link explicitly before pressing Enter. All three transferred focus
to main, exposed the search description, showed an empty result and a match,
and returned focus to the query on Escape. Chromium screenshots at 320 and
1,440 CSS pixels showed the focus outline and full result panel.
This checks browser focus and markup. Speech output and physical touch input
require direct observation.

### Receipt and restore

In a separate smaller drill, the source and restored databases matched on 53
records, 64 events, three artifacts and zero purged files. Verification, dump,
restore and comparison took 5.4 seconds. The same schema 2 receipt passed
`sandbox_report --verify` on both databases with identical results. Both
databases belonged to this test operator. The receiver still owns the retention
and custody decisions for its own environment.

### Latency repeats

The [existing k6 workload](../scripts/workspace_load.js) used the same 25
synthetic accounts, sign-in limits and four-second HTTP p95 target throughout.
The local Docker engine had four CPUs. The default service used three workers
with two threads each. A disposable override used four workers with one thread
each for comparison. The default configuration was restored after that trial.

| Profile and attempt | Workers x threads | Requests | Sessions | Checks passed / failed | Median ms | p95 ms | p99 ms |
|---|---|---:|---:|---:|---:|---:|---:|
| sessionSpike-1 | 4 x 1 | 130 | 19 | 99 / 6 | 132 | 1598 | 10858 |
| sessionSpike-2 | 4 x 1 | 210 | 25 | 185 / 0 | 43 | 694 | 1039 |
| sessionSpike-3 | 3 x 2 | 150 | 25 | 125 / 0 | 42 | 1051 | 1883 |
| sharedLogin-1 | 3 x 2 | 60 | 10 | 35 / 0 | 1828 | 4428 | 4480 |
| sharedLogin-2 | 4 x 1 | 60 | 10 | 35 / 0 | 1134 | 3003 | 3496 |
| sharedLogin-3 | 4 x 1 | 60 | 10 | 35 / 0 | 1142 | 3844 | 4072 |
| sharedLogin-4 | 4 x 1 | 60 | 10 | 35 / 0 | 2291 | 6060 | 6753 |
| sharedLogin-5 | 3 x 2 | 60 | 10 | 35 / 0 | 1582 | 3140 | 3172 |
| sharedLogin-6 | 3 x 2 | 60 | 10 | 35 / 0 | 1219 | 3224 | 3676 |
| sharedLogin-7 | 3 x 2 | 60 | 10 | 35 / 0 | 1312 | 3432 | 3788 |

All seven shared sign-in runs admitted ten users and returned retry guidance to
the other 15. Attempts 1 and 4 exceeded the latency target. The final three runs
on the original configuration passed with at least 73 seconds between runs.
The four-worker trial missed once in three attempts. These observations give
no basis for changing the worker count.

The first staged spike started immediately after shared sign-in. Six sessions
failed to open and k6 exited with a failed threshold despite a low aggregate p95.
The next two runs admitted all 25 users. Their p95 readings were 694 ms and
1,051 ms. The last run used the original service configuration. Allow at least
one minute for the previous admission counters to expire before a staged run.
Check the session count and latency together.

## Current workspace checks

The [clean checkout](https://github.com/ahmershahdev/auditfletch/commit/9db7a1f81ca6e2cd0e57b353711b15877ca09945) at `9db7a1f` built both Docker images.
The app image `23e68288dfea` and processor image `b831c1f929bb`
passed `pip check`. Their installed packages excluding pip matched all 31 app and
six processor SBOM entries. Django checks, migrations, schema drift detection
and a 14-record seed passed with networking disabled.

### Local load measurements

The isolated Compose stack used synthetic accounts and a local scanner snapshot.
The [k6 driver](../scripts/workspace_load.js) requires HTTP p95 below 4,000 ms.
All nine runs had zero HTTP failures and zero failed functional checks.
The shared sign-in attempts each opened ten sessions and deferred 15 with retry
guidance. Each session profile authenticated 25 clients before the timed workload.
Allow a full minute between sign-in bursts and repeat under comparable host load.

| Profile in run order within each group | Requests | Passed checks | Median ms | p95 ms | p99 ms | Latency gate |
|---|---:|---:|---:|---:|---:|---|
| smoke | 6 | 5 | 200 | 683 | 764 | Pass |
| baseline | 86 | 77 | 156 | 1600 | 3437 | Pass |
| sharedLogin (first) | 60 | 35 | 1938 | 7413 | 7463 | Miss |
| sharedLogin (second) | 60 | 35 | 4361 | 11076 | 11228 | Miss |
| sharedLogin (third) | 60 | 35 | 788 | 3440 | 3495 | Pass |
| sessionStress | 994 | 969 | 236 | 1129 | 2018 | Pass |
| sessionSpike (first) | 158 | 133 | 263 | 4466 | 5677 | Miss |
| sessionSpike (second) | 150 | 125 | 122 | 1433 | 1845 | Pass |
| sessionSoak | 3054 | 3029 | 126 | 486 | 883 | Pass |

Shared sign-in and spike latency varied across runs. A passing repeat leaves
repeatability open for [operations review](REVIEWS.md#op-07-operations-and-independent-review).
The ten-minute soak overlapped a 500-document batch. The worker finished in
272.52 seconds (1.835 files/s), with 499 clean results, one expected invalid JSON
and a 90% OCR confidence score on the image. Across 48 samples the largest observed
memory readings in MiB were 321.1 for the app, 177.2 for the worker, 45.8 for the
processor, 948.7 for the scanner, 4.93 for Redis and 67.91 for PostgreSQL.
Sampling can miss short peaks.

### Recovery evidence

Stopping the isolated processor moved four synthetic files to retry. After
restarting it and dispatching due work, all four finished on attempt two.
Three were clean and the deliberately malformed JSON was invalid.
See [extended document checks](#extended-document-checks) for the separate queue timeout.

A PostgreSQL dump restored into a separate empty database in the same local
stack. Source verification, dump, restore and rechecking took 18.0 seconds.
Both copies matched on 630 records, 1,235 events, 569 artifact digests and
zero purged files. Replaying the local sandbox receipt reproduced its totals
and digest. Independent custody and receiver confirmation remain pending.

## Local demo candidate

The [application checks](https://github.com/ahmershahdev/auditfletch/actions/runs/51680818818) passed on `29d819e`. A clean checkout built the app and processor. The local image IDs start with `484cf954c59b` and `3a2e63a48eea` respectively. Both passed `pip check`. The installed Python packages, excluding pip, matched the [31 app](app.cdx.json) and [six processor](processor.cdx.json) inventory entries. The app migrated an empty database, seeded the demo, passed Django checks and reported no pending model changes with networking disabled at runtime.

The results below use synthetic data. Email used a local inbox and the verification tests simulated the provider. This delivery ends at the reviewed main branch. A version tag, publication and hosting are outside its scope.

### Workflow checks

- SQLite exercised 2,016 application statements and 646 branch outcomes. The browser interaction gate exercised 526 statements, 79 functions and 254 branch outcomes across the instrumented scripts. See [CI](../.github/workflows/application.yml) for the PostgreSQL gate and exclusions.
- Nine Chromium tests covered verification, a wrong recovery code followed by a successful reset and sign-in, two tabs editing one record, guest error recovery, accessibility, themes, a multi-role audit, risk decisions and an evidence review retry. The automated accessibility check found zero violations across 20 page and theme combinations. Manual assistive technology review remains open.
- Chromium, Firefox and WebKit exercised a seeded local workspace at 390 and 1,440 CSS pixels. Each run opened settings, reports, team and three creation forms, advanced and attested to a control by keyboard and retained an unsent draft across a disconnect. The initial rerun used Django and SQLite during a Docker interruption. A later Compose rerun exposed a keyboard timing issue. The menu now follows its trigger through the last part of a focus scroll. The runner waits for the enhanced button and the next saved version before changing the status again.
- The PostgreSQL barrier ran five clients across five roles, then ten clients across all eight roles. Writers created records and checked history and API results. Reviewers and observers exported the audit and received a 403 when creating controls. The clients used separate authenticated sessions. The load profiles below include password checks.

### Browser reruns

The review suite exercised nine journeys per engine. The local runs used synthetic users and SQLite. The [Chromium CI run](https://github.com/ahmershahdev/auditfletch/actions/runs/51797025204) used PostgreSQL. These are desktop engines with simulated viewport sizes.

| Engine | Result | Observations |
|---|---|---|
| Chromium | 9 of 9 in CI | The default engine also passed the local suite. |
| WebKit | 9 of 9 in one local run, 210.47 seconds | Guest recovery stalled during earlier parallel runs. It passed separately and in the full rerun. |
| Firefox | 8 of 9 together, then 1 of 1 on retry | The six-role audit hit the 15-second navigation timeout loading the login page. It passed in isolation with the same timeout. |

Firefox kept animations in closed menus pending. The accessibility test now waits up to 15 seconds for fonts and visible finite animations. It passed on all three engines. WebKit sometimes measured the previous page during a form redirect. The test now waits for navigation and checks the original POST status. Evidence correction, audit closure and risk review passed in both Firefox and WebKit.

### Shared sign-ins and active sessions

For one shared source IP, the sign-in policy permits ten submissions per minute. The `sharedLogin` profile starts 25 separate clients once. It checks the ten successful sessions and 15 deferred sign-ins, including retry guidance. Starting again during cooldown deferred all 25, failing the fresh-window count threshold. Wait at least a minute between independent runs.

| Profile | Requests | Checks passed | HTTP p95 | HTTP p99 |
|---|---:|---:|---:|---:|
| sharedLogin | 60 | 35 | 2.36 s | 2.43 s |
| sessionSpike | 150 | 125 | 1.44 s | 2.04 s |
| sessionStress | 1,030 | 1,005 | 224 ms | 487 ms |
| sessionSoak, ten minutes | 3,102 | 3,077 | 222 ms | 728 ms |

Each row passed the four-second p95 gate. Two independent shared-IP runs with the new hasher measured 3.42 and 2.36 seconds at p95. The session profiles staged 25 successful sign-ins and had zero HTTP failures. For `sessionSpike`, set `BURST_AT` to the current Unix time plus 223 seconds. The soak predates the password hasher change. Its slowest request took 4.29 seconds. The earlier shared-IP sign-in runs exceeded the latency budget under contention and the original simultaneous-login test still requires more admissions than the limit permits. The [initial measurements](#performance-and-recovery) retain those failures.

### Worker and database recovery

The `53aa579` Compose rehearsal processed 500 documents in 296.14 seconds. Of those, 499 passed and one invalid document was rejected. OCR read the synthetic word REVIEW at confidence 90. With the worker stopped, the second batch queued. After restart it finished 34 documents in 29.51 seconds with 33 accepted, one expected rejection and no unfinished jobs. Scanner definitions were at revision 28221. The observed high-water marks for scanner, worker and processor were 959.4, 159.1 and 56.4 MiB respectively. These component readings span different intervals.

A separate PostgreSQL restore matched 567 records, 1,119 journal events and 504 files in 5.7 seconds including verification. A second restore replayed the version 1 sandbox report and reproduced its digest. The full second check took 9.16 seconds. For the procedure, see [recovery operations](OPERATIONS.md).

## Combined workload and restore

The disposable Compose project ran PostgreSQL, Redis, the app, Celery, ClamAV and the processor on a four-CPU Docker engine with 7.70 GiB available. The app and worker used the [candidate image](#local-demo-candidate). The synthetic database retained earlier fixtures. Each count of processed files refers to a new batch. The scanner used a read-only local definition volume. All files, identities and workspaces were synthetic.

| Concurrent workload | Requests | HTTP errors | HTTP p95 | Batch time | Clean / invalid |
|---|---:|---:|---:|---:|---:|
| Ramp to 5 and then 10 clients with 126 files | 90 | 0 | 1.13 s | 66.64 s | 125 / 1 |
| Staged 25 sessions with 420 files | 1,002 | 0 | 1.01 s | 257.79 s | 419 / 1 |

The second run measured 195 ms at p50, 1.73 s at p99 and 2.91 s at maximum. It passed 977 k6 checks, completed 2.77 requests per second and processed 1.63 files per second. Each batch included a CSV, valid and invalid JSON, a synthetic OCR image and plain text. Both read the word REVIEW at confidence 90 and drained without pending jobs. The invalid document in each batch was expected.

For the second run, the highest simultaneous memory sample across the six containers was 1,590 MiB. The scanner peaked at 948.8 MiB against a 3 GiB limit, the worker at 181.5 MiB against 768 MiB and the processor at 65.69 MiB against 512 MiB. The app, database and Redis reached 337.3, 70.28 and 12.27 MiB respectively. None restarted or reported an out-of-memory event. These are 52 Docker stats samples. Shorter peaks between readings are possible. The scanner and worker limits apply per container. Other services shared the host. These observations apply to this machine and the synthetic workload.

After the queue drained, a PostgreSQL custom-format dump restored into a new empty database. The source and restored databases agreed on 1,192 records, 2,338 journal events and 1,086 artifacts. The restore verifier checked event order, signatures and file digests. The sandbox receiver replayed all six results using the archived revision and reproduced the receipt digest. Capture, backup, restore and comparison took 61.15 seconds in total.

### Repeat the mixed run

1. Follow the [synthetic data setup](#reproduce-on-synthetic-data) below. Keep k6 on the internal Compose network. Wait for healthy app, database and scanner services. Seed the worker account documented in the batch script and provide the OCR image. Use the same 25 synthetic accounts for each k6 profile.
2. Start k6 with `-e PROFILE=baseline` and the 126-file batch together. For the second run use `-e PROFILE=sessionStress`. Submit 420 files 90 seconds after starting that run. For p50, use the median in the k6 summary. Keep the one-minute cooldown between profiles.
3. Set `SAMPLE_COUNT` on the app process running `python manage.py shell` with [the producer](../scripts/inspection_qualification.py) as standard input. The worker consumes the jobs asynchronously. Poll `docker compose stats --no-stream` about every seven seconds until both processes finish. Save only aggregate counters. Check the four-second p95 threshold, all successful checks, expected file counts, container limits and restart counts.
4. Follow [the restore procedure](OPERATIONS.md) with the same synthetic keys in an isolated database. Run [the restore gate](../scripts/verify_restore.py) on both sides, then use `sandbox_report --verify` with the original receipt.

## Browser and role checks

Use the [synthetic setup](#reproduce-on-synthetic-data) with an empty disposable Compose project.
After loading the qualification users, run the role check inside the app container.

```sh
docker compose exec -T app python manage.py shell --verbosity 0 < scripts/review_qualification.py
```

In PowerShell, use `Get-Content -Raw scripts/review_qualification.py | docker compose exec -T app python manage.py shell --verbosity 0`.

The script uses development test sessions, checks each role against the workflow table and
rolls back its database writes. Use the demo fixture alone for the browser run. It requires
the seeded AC-01 control. Set `BROWSERS` to a comma-separated subset to isolate a failure.

| Check | Expected observation |
|---|---|
| Eight roles by nine sections | 72 lists and corresponding creation forms follow the role matrix. |
| CSV and API | Each role gets the expected workspace total and three exports match its permitted rows. |
| Policy manager and reviewer | Two review cycles, separate approvals, scheduled deadlines and one attestation per version after a duplicate submission. |
| Interrupted suggestions | The request fails locally, the field keeps its text, an empty search result explains the next step and keyboard selection works again. |
| Conflicting decisions | The first update increments the version once, the older tab receives HTTP 409 and the return link loads the saved version. |
| Offline draft | The connectivity indicator changes, reconnection succeeds and the draft text survives. |

The isolated rerun passed the role and report checks and both approval cycles. The
extended browser script passed on Chromium, Firefox and WebKit at 390 and 1,440 CSS
pixels. These six runs used synthetic data and one browser at a time. Compare the
[role matrix](ARCHITECTURE.md) with the [review guide](WORKFLOWS.md) for manual acceptance.

## Extended document checks

Use the seeded disposable worker setup in [Reproduce on synthetic data](#reproduce-on-synthetic-data).
Supply a synthetic PNG and JPEG that both clearly show the word **REVIEW** at
`/app/runtime/verification.png` and `/app/runtime/verification.jpg`. Start with a
drained worker queue. Set `SAMPLE_COUNT=22` and `EXTENDED_CORPUS=1` on the
`manage.py shell` process reading [the producer](../scripts/inspection_qualification.py).
Use synthetic documents only. The producer creates records, artifacts and history.

The four original examples include one intentionally invalid JSON file. The
additional cases cover six text documents including accented and multiline text,
four CSV variants including quoted commas and newlines, six JSON keys, and OCR
on PNG and JPEG. The script checks a known extraction marker and the stored
content digest for each additional file.

The fresh 22-file run took 4.33 seconds. The worker accepted 21 files and classified
the expected JSON error as invalid. All 18 extra text and digest checks passed.
An earlier concurrent run reached its 150-second deadline behind 500 outstanding
jobs. The same 22 files passed state, text and digest checks once the backlog
cleared. The producer now raises a timeout with queue counts before making content
assertions. Scanner definitions were an existing read-only local snapshot. This
exercise covers synthetic inputs and leaves live definition qualification open.

## Workflow acceptance

| Milestone | What the checks exercised | Repeat with |
|---|---|---|
| M3 | An administrator published a framework, department path and threshold of 12. A risk manager linked a risk scored 3 for likelihood and 4 for impact to the control. The risk appeared at the threshold. Separate policy owners and reviewers completed two cycles. | `test_risk_and_expiring_exception` and `test_two_policy_cycles_keep_review_and_attestations_distinct` |
| M4 | The browser corrected a reversed date range, linked the upload to its request and verified rejection, a second review and final closure. Only accepted evidence covered the control on its one valid day. The contributor found a second document using text in its CSV. | `test_request_after_rejected_evidence` and `test_period_coverage_and_document_search_after_review` |
| M5 | A reviewer approved a dated exception and documented risk acceptance. The audit required a completed checklist and sample notes. The closure workflow verified the accepted attachment before clearing the finding. | `test_review`, `test_audit_checklist_and_risk_note` and the mobile risk journey |
| M6 | A reassigned overdue action moved to its new owner's CSV and reminders. The manager saw the current assignee. A read-only observer could export open work. Closure removed the action from reminders, the open export and issue aging. | `test_remediation_export_follows_current_assignment_and_closure` |
| M7 | A low-confidence result required a review note. Repeated maintenance produced one current reminder. The worker completed the mixed batches above. | `test_scan_outage_replay_and_acceptance`, `test_manager_alerts_are_current_and_limited_to_their_workspace` and the sandbox replay |
| M10 | The full public guide and sitemap link to every public page. Both indexes reference only public paths and discovery files. The Markdown check resolved relative links and screenshot files in the repository. | `test_public_indexes_link_only_to_listed_pages_and_discovery_files` and [the wiki mapping](../scripts/publish-wiki.ps1) |

Run the Django suite with `python -m pytest -q` and the twelve Chromium journeys with `python -m pytest -q scripts/browser_review.py` after following the [setup instructions](../README.md). To repeat the browser suite in another engine, install its Playwright binary and set `REVIEW_BROWSER` to `firefox` or `webkit`. Chromium remains the CI default. Run one suite at a time when sharing a test database.

For example, run these commands from the activated environment in PowerShell.

```powershell
python -m playwright install chromium firefox webkit
$env:DJANGO_DEBUG = "1"
foreach ($engine in "chromium", "firefox", "webkit") {
    $env:REVIEW_BROWSER = $engine
    python -m pytest -v scripts/browser_review.py
    if ($LASTEXITCODE -ne 0) { throw "Review failed in $engine" }
}
Remove-Item Env:REVIEW_BROWSER
```

Use the [manual checklist](WORKFLOWS.md#final-local-review) to review the running demo. The load generator and inspection worker share an isolated stack. The browser tests use a separate test database. The automated journeys use synthetic roles. Representative user approval and independent custody remain separate acceptance decisions.

## Earlier measurements

## Environment and evidence

Django development profile, loopback virtual network, synthetic data, PostgreSQL 17, Redis 7, ClamAV 1.5.5 (database revision 28210), Tesseract 5.5.0 and k6 1.4.2. ClamAV had initialized when the file batch began. The app, worker, scanner, processor, PostgreSQL and Redis all reported healthy in a separate build with empty database volumes. The new demo migrated through 0009, seeded, and the homepage and health route returned 200. The demo CSV reached clean state. The project source was copied to a separate directory excluding Git internals, ignored runtime and environment files. Migration, static collection, seed, configuration and release checks succeeded using the installed interpreter. These original measurements preceded the committed clone check below.

- The [application inventory](app.cdx.json) and [processor inventory](processor.cdx.json) list the Python wheels pinned for the two service images. Each includes the SHA-256 digests from the corresponding Linux lock.
- [Local acceptance evidence](qualification.json) contains the measured module totals, browser sizes, sign-in scenarios and the five-minute sample. This aggregate omits job data, test account material and secrets.
- [Desktop workspace rules](screenshots/chromium-1440-settings.png) and [narrow reports](screenshots/chromium-390-reports.png) show the seeded release. The repeated Firefox and WebKit checks verified the page layout and interactions. The two screenshots were captured on Chromium.

## Measured results

| Check | Observation |
|---|---|
| SQLite, Python 3.12 | 74 pytest tests and 21 subtests passed. 205.63 s |
| Compose PostgreSQL and Redis, Python 3.12 | 74 tests and 21 subtests passed in 722.76 s, including the ten-client barrier. |
| Coverage | 1,919 of 1,919 statements and 602 of 602 branches, zero missing, on both databases. CI checks the combined percentage and the missing branch list of each measured module. |
| Migrations | Applied the review and processing migration from the existing schema. The next migration adds a read-only auditor choice. No pending model changes in the working copy. |
| Browser workflow | Chromium, Firefox and WebKit at 1,440 and 390 CSS pixels. All six passed login, workspace rules, reports, team, control/audit/exception forms, control approval, attestation and offline/reconnect checks. |
| Role scenarios | 5 clients across 5 roles completed in 6.61 s. 10 clients across those roles completed in 5.31 s. Each checked workspace access and role-specific reads, denial or creation, version changes where applicable and signed events. |
| Inspection | 50 synthetic files took 18.83 s, 2.655 items/s. 49 clean and one malformed JSON invalid. The synthetic OCR image contained REVIEW. Extractor confidence was 90. Peak Python allocation in the producer was 5,939,314 bytes. |
| Fault recovery | Stopped the isolated inspection service in the qualification stack. A file entered retry after its first attempt with download denied. Started the processor and made the retry due. The second attempt finished clean and the digest matched. |
| Restore | Restored a PostgreSQL custom dump to a separate database. Verified 114 records, 206 signed events including previous signatures and 52 file digests with the same application key. |
| Dependencies | Pip reported consistent dependencies locally and in the app and processor images. CycloneDX 1.6 inventories contain 30 application and 11 processor Python components. |

The PostgreSQL test container needed a writable coverage path. Use COVERAGE_FILE=/app/runtime/.coverage in an unprivileged container. The first run wrote to /app and failed to persist the report after the tests passed. The rerun used the runtime directory.

The final smoke run signed in to the fresh stack, opened workspace rules, reports, team, a control and two other creation forms. It verified the 15 demo history events, previewed the integration JSON and queried the scoped records API. The 390 px reports screen had a document width of 390 px. axe-core 4.10.3 reported no automated violations in 14 checks across seven authenticated routes at 390 and 1,440 px. Incomplete checks still require human review. The test opens a real browser and navigates through a synthetic approval cycle. Review onboarding, team invitations, suspension appeals, OCR, decisions, and restore with the separate tests listed in [Quality](QUALITY.md).

### Browser interaction regression

Run `npm ci --ignore-scripts`, `python -m playwright install chromium` and `python scripts/browser_interactions.py` after the development requirements are installed. The isolated Chromium run covered 319 statements, 52 functions and 141 branch outcomes in static/js/app.js. It covers keyboard focus, theme persistence, password visibility, form recovery, offline submission, a duplicate submit and provider callbacks using local fixtures. Live provider verification requires the configured service. The Istanbul gate checks both outcomes of measured JavaScript branches.

The duplicate-submit handler previously marked an initial POST as busy after the verification handler had canceled it. The handler now skips canceled events. A failed check can be retried and the verified retry reaches the submission handler once. The rebuilt application served the corrected asset on the loopback demo.

## Performance and recovery

Local k6 ran against loopback Docker with synthetic users. One container shared the same source IP for every login. The default gate requires all checks to pass, zero HTTP failures and a 95th percentile below four seconds. The first four profiles ran sequentially.

| Workload | Requests | Failing HTTP requests | p95 | p99 |
|---|---:|---:|---:|---:|
| Smoke | 10 | 0 | 2.25s | 3.2s |
| Baseline, 5 then 10 clients | 166 | 0 | 3.21s | 4.67s |
| Stress, peak 22 | 1,152 | 652 | 495.73ms | 2.3s |
| Spike, peak 25 | 270 | 45 | 6.35s | 7.21s |
| First five-minute soak | 844 | 93 | 268.6ms | 419.6ms |
| Paced baseline | 90 | 0 | 3.15s | 3.71s |
| Paced five-minute soak | 248 | 0 | 331.63ms | 2.72s |
| 25 active sessions, sustained | 1,022 | 0 | 297.77ms | 2.05s |
| 25 active sessions, burst | 246 | 0 | 1.56s | 2.47s |

The first shared-IP runs produced HTTP 429 at login, redirects to sign-in and unauthenticated API responses. The original harness kept requesting workspace pages after authentication failed. It now checks the login response and session before browsing. The shared authentication limit remains ten writes per minute. Rejected traffic also affects the apparent latency. Failed profiles remain recorded. The new runs use slower pacing, a separate metric for active sessions and an isolated fixture.

The two session profiles ramp 25 sign-ins over 200 seconds. The sustained profile holds the sessions for a further 110 seconds and ramps down. The burst profile waits for a common start time before releasing the first workspace reads. Each client waits six seconds after a read. Both runs achieved 25 authenticated sessions, 100% successful checks, zero HTTP failures and p95 below four seconds. The original fast login pressure exceeded the authentication budget. These measurements apply to the listed profiles only.

## Reproduce on synthetic data

Use a dedicated Compose project with disposable databases and a free loopback port. Record the project name. Keep the synthetic account files under the ignored runtime directory and remove access when testing is complete.

1. Use the development steps in the README. Run the Python gate below from the project root after installing requirements-dev.txt.
2. For PostgreSQL, configure POSTGRES_HOST, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB and a dedicated Redis database via REDIS_URL. Set DJANGO_DEBUG=1 and EVIDENCE_MODE=local for the test suite. The isolated-mode tests override this setting. A PostgreSQL role with test database creation permission is required. Rebuild the test image after asset changes. If mounting source files into an existing test image, mount the matching static directory as well and run `python manage.py collectstatic --noinput` inside the disposable test container before pytest. An earlier run mounted new templates against stale images, which prevented the four public-page cases from rendering.
3. Build and start Compose. Set a unique INSPECTION_KEY of at least 32 characters. Run `docker compose exec app python manage.py seed_demo --email qa-browser@auditfletch.example`. Copy /app/runtime/demo-account.txt to runtime/qual-test-account.txt for the local Playwright runner. Install its engines and run scripts/browser_qualification.py. Use the qualification workspace alone. The script creates a control on each run and writes captures to runtime.
4. On the disposable app, run scripts/qualification_users.py with manage.py shell, then scripts/parallel_qualification.py. Each script executes when loaded. Mount the fixture and scripts read-only, or copy them into /app/runtime. Copy /app/runtime/accounts.json to the ignored load directory with workspace_load.js. Run k6 on the Compose network, mounting that directory read-only as /qa. Each load profile expects 25 synthetic users. Separate independent runs by at least one minute to allow counters to expire.
5. The worker batch uses a synthetic /app/runtime/verification.png bearing the word REVIEW. Copy scripts/inspection_qualification.py to the worker runtime and run via manage.py shell after the scanner is ready. scripts/verify_restore.py checks a separately restored database. Use the source signing key, in a controlled environment.

```powershell
$env:DJANGO_DEBUG = "1"
$env:COVERAGE_FILE = "runtime/.coverage"
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py collectstatic --noinput
python -m ruff check governance auditfletch processor scripts
python -m coverage run --branch --source=governance,auditfletch,processor -m pytest -q
python -m coverage report --omit="*/migrations/*,*/tests.py,*/test_*.py" --precision=2 --show-missing --fail-under=100
python -m coverage json --omit="*/migrations/*,*/tests.py,*/test_*.py" -o runtime/coverage.json
python scripts/check_branches.py
```

## Inspection and recovery details

ClamAV reported 1.5.5 with definition database 28210. Tesseract reported 5.5.0. Scanner data changes independently of the Python lock. The scanner returned a successful inspection for the seeded CSV on the fresh stack. Simulated blocked and unavailable contract responses exercise quarantine handling. The live outage and retry exercised service failure and recovery on an ordinary synthetic document.

The workload scripts call only the synthetic development stack. The load generator uses a read-only mount with a local synthetic user file. Use the smoke, baseline, stress, spike and soak profiles to reproduce the initial shared-source limits. The sessionStress and sessionSpike profiles model active sessions. For sessionSpike, pass BURST_AT as a UTC epoch second about 223 seconds after starting k6. Use separate test runs with independent counter windows.

## Candidate rerun

SQLite and Compose PostgreSQL each passed 74 tests and 21 subtests. Each run covered 1,919 first-party Python statements and 602 branches. The restore verifier lives in the scripts folder. Include that directory alongside templates, static files and the application source when running the database suite from a mounted test image. The first rerun passed 73 tests and failed to load the verifier. The corrected container ran all 74 tests and the 100% coverage gate.

The loopback demo has a development HTTP configuration. After the rebuild all six services started. Some container probes timed out during the parallel database run. Three direct health requests returned 200 in 0.20 to 0.21 seconds and the container subsequently reported healthy. The production settings rehearsal with a temporary local HTTPS origin and synthetic mail configuration raised Django W021 for HSTS preload. An operator must determine whether every part of the intended domain is eligible. The loopback demo has no public TLS or mail delivery.

## Delivery checklist

- [x] Apply fresh migrations, seed, run the system check and reach the release-profile homepage and health route on loopback.
- [x] Run the same Python suite with SQLite and with PostgreSQL and Redis. Measure 100% statement and branch coverage in the declared application scope. Record generated and test exclusions.
- [x] Verify a separate PostgreSQL restore with the original signing key, compare evidence digests and inspect the history chain.
- [x] Measure signed-in clients using multiple roles, the concurrency barrier, extraction, outage recovery, real browser engines and paced load. Record the failing burst profiles alongside their reruns.
- [x] Generate Python component inventories, check dependency consistency and prepare wiki sources and local user documentation.
- [x] Repeat installation, seed and smoke checks in a clean clone of the local candidate.
- [x] Verify the [reviewed application revision](https://github.com/ahmershahdev/auditfletch/pull/31/checks). Check the [main workflow](https://github.com/ahmershahdev/auditfletch/actions/workflows/application.yml?query=branch%3Amain) for the latest merge.
- [ ] Finish the original [roadmap](ROADMAP.md) reviews, including manual accessibility, independent security review and the remaining browser workflows.
- [x] Record the owner-approved local handoff through passing pull requests on main. Tagging and deployment are excluded from this handoff.

## Interactive access review

The four example records illustrate a quarterly access review. Switch steps with the tabs, arrow buttons or keyboard. Chromium verified that the controls stayed reachable above the floating runner at widths of 320, 390 and 1,440 pixels. The runner tracks page progress horizontally and climbs in sync with the native return scroll. Frame measurements confirmed upward travel at all three widths. Chromium also exercised keyboard activation and the reduced-motion path. Firefox and WebKit passed the walkthrough and return checks at 390 and 1,440 pixels. Automated accessibility scans on the final step found zero violation groups at both widths in Chromium.

## Public redesign checks

The preceding SQLite and PostgreSQL runs each completed 68 tests and 21 subtests. During concurrent load the rate-limit test took more than its one-minute window. It now uses the test suite's fast password hasher for that one case. The actual request limit, production password settings and throttling period are unchanged. The first PostgreSQL pass produced a partial coverage result while the retention module was changing on the mounted host. The new run uses the finalized module. During the next PostgreSQL run, the test container omitted the restore verifier. Mount the scripts directory at /app/scripts with the matching source before starting the suite.

Chromium exercised the public navigation, evidence waypoint and keyboard return at 320, 390, 820 and 1,440 CSS pixels. Firefox and WebKit followed the controls waypoint and returned to the top at 390 and 1,440 pixels. The first narrow layout clipped the background and intercepted a waypoint. The adjusted layer order and crop passed the interaction checks. The first signed-in visual check also identified poor contrast on the overview heading. A second desktop and mobile inspection verified the white heading. Automated axe checks across the home, controls, guide, login and workspace routes found zero violation groups at 390 and 1,440 pixels. The automated scan requires complementary human review.

The loopback demo returned 13 public URLs in the sitemap. The final crawl checked 281 unique page and link combinations, including fragment targets. Both linked account routes had noindex headers. The robots file, sitemap, favicon and both machine-readable summaries returned HTTP 200. Each page rendered a unique title and meta description, one main heading and parseable JSON-LD. Canonical and Open Graph URLs agreed with each other and the sitemap path. These checks cover locally rendered markup. Public indexing, search appearance and field performance require observations from a publicly reachable release.

The workspace overview uses one organization-scoped aggregate for workstream counts, approved controls, open risks, pending evidence and overdue records. The regression fixture includes records from another organization and verifies that the overview excludes them. Inventory bars use the largest workstream as the scale.

## Additional local milestone evidence

- A Chromium live-server test signed in six synthetic users across two policy cycles. It covered independent review, duplicate attestation protection in the companion server test, two completed policy revisions, checklist and sampling, a finding, proof review, closure failure, remediation and final closure. The read-only observer inspected the closed audit and obtained the integration count summary. The test used desktop and narrow layouts. The closure path ran at 390 pixels. Run `python -m pytest -q scripts/browser_review.py` after installing Playwright Chromium. The fixture uses Django's isolated database, synthetic evidence and the local file inspection state.
- The sandbox receiver delivered and replayed a signed version 1 report over 49 synthetic journal events. Both receipts returned the same SHA-256. The integration tests also checked a changed risk threshold, a later risk decision, an unrelated workspace, a changed aggregate, malformed input, duplicate delivery, truncated history and modified events. Evidence retention tests cover expired bytes, a stale extracted field after purge and a retained closure reference. The restore check runs before the synthetic restore can be declared ready.
- The scanner qualification ran the ClamAV engine inside a read-only container without networking. It matched the exact digest of a harmless marked text fixture and passed a different text document. This verifies real engine matching under the test database. The isolated service tests use a separate scanner definition set. Reproduce with `python scripts/scanner_qualification.py`. The fixture format follows the [ClamAV hash signature specification](https://docs.clamav.net/manual/Signatures/HashSignatures.html).
- The 25-session endurance run used the candidate service in the disposable Docker project. After 200 seconds of staged authentication and 20 seconds at capacity, the test maintained 25 virtual users for 10 minutes and ramped down over 20 seconds. k6 measured 2,898 HTTP requests, zero failed requests, and 2,873 successful checks. The median was 199.73 ms, p95 was 1.88 s, p99 was 4.25 s and the maximum was 15.46 s. The p95 target was 4 s. Database qualification ran concurrently, so this result includes contention. Run the `sessionSoak` profile on the synthetic accounts, with the default app hostname on a rebuilt stack or `SERVICE=candidate` for the isolated test service.
- The Chromium fixtures instrument first-party `static/js/app.js` with Istanbul. They enforce all 319 statements, 52 functions and 141 branch outcomes. Run `npm ci --ignore-scripts` with Node 22.19.0 before `python scripts/browser_interactions.py`. Each fixture uses isolated documents and local callback doubles. The earlier native function-entry count and Istanbul function counters have different denominators. The suite excludes the k6 driver, infrastructure and third-party scripts from its browser application metric.
- The expanded worker run used 500 inputs over 323.09 s, or 1.548 items/s. There were 499 clean files and one deliberately invalid JSON file. At the last poll zero items were queued, retrying, blocked, scanning or failed. The image result contained the expected review marker and had confidence 90. Python's producer allocation peak was 8,567,249 bytes. This is a producer measurement. It excludes the database, queue and scanner processes. The qualification was concurrent with the Python suites. Run with `SAMPLE_COUNT=500` and the documented worker fixture.
- All 13 public sitemap routes were checked in Chromium at 390 and 1,440 CSS pixels using axe-core. The 26 automated observations reported zero violation groups, duplicate ID errors or horizontal overflow. Each observation also returned incomplete checks for human review.

## Reproduction from version control

A fresh clone of local candidate `ef82f3c901f1b6b71b66a509c80e1228e65afec0` passed dependency installation, pip checks, npm installation, Ruff, Django system checks, migration checks, migrations, static file collection and demo seeding. A network-isolated container returned 200 for the health endpoint and homepage. The seed contained 14 records and 14 verified history entries. The browser walkthrough reached the dashboard, reports, workspace API schema and interactive tour. The initial role test timed out. A separate run completed.

The candidate predates the reviewed template escaping fixes. Use the checks attached to the release revision for its application results. The original scanner and load measurements apply to the local build described above.

### Reviewed application

A fresh clone of [the application merge](https://github.com/ahmershahdev/auditfletch/commit/97785417bb57103d30c13097b6e60523a83343f9) built the web image with the local Docker cache. With networking disabled at runtime, the container passed `pip check` and Django checks, migrated an empty database and seeded 14 records and 14 events. This check used the development profile.

A separate clean checkout of [the browser and workflow revision](https://github.com/ahmershahdev/auditfletch/commit/bf42accefe2afa2fd9fa6e4a3f6fe1a6e90d7e53) passed schema drift checks, migration, static collection, demo setup, instrumented browser interactions, 13 public route checks, JSON-LD serialization and the email title check. The tree stayed clean. The [application and repository checks](https://github.com/ahmershahdev/auditfletch/pull/20/checks) also passed on the reviewed CI change.

## Release sign-off

Record the exact source tree, container digests, dependencies and scanner definition version when cutting a release. The [application](app.cdx.json) and [processor](processor.cdx.json) manifests cover the locked Python dependencies. Compare the installed packages in each new image with its manifest before release. OS libraries, scanner signatures and hosted services have independent inventories. Check the released revision against repository CI and record any independent sign-off separately. See the [milestone ledger](ROADMAP.md).
