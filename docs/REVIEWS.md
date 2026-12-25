# Local acceptance reviews

The project owner [accepted the supervised local demo](#lh-08-local-handoff) at `b4d14b2`.
Seven role-specific decisions remain open. The [roadmap](ROADMAP.md) defines the scope. The [qualification log](QUALIFICATION.md)
holds measured results. A test run can support several decisions. People record their own approvals below.

## Local evidence register

| Record | Evidence already available | Waiting for |
|---|---|---|
| [AR-01](#ar-01-account-and-worker-controls) | Account verification, role and worker tests | Independent reviewer and operator decision |
| [PR-02](#pr-02-policy-owner-and-reviewer) | Two synthetic approval cycles and 24 export comparisons | Representative policy manager and reviewer |
| [EV-03](#ev-03-evidence-processing) | 500 queue entries and five-format extraction checks | Authorized definition set and operator review |
| [AC-04](#ac-04-archive-custody) | Restored journal and artifact verification | Independent custody and retention receipt |
| [RC-05](#rc-05-receiving-team-and-restore) | Signed local receipt, replay and separate database restore | Receiver's confirmation and recovery policy |
| [AX-06](#ax-06-accessibility-and-device-review) | Six browser configurations with keyboard, errors and recovery | Manual assistive technology and physical device observations |
| [OP-07](#op-07-operations-and-independent-review) | Local inventory and restore checks | Independent dependency, image and operational assessment |
| [LH-08](#lh-08-local-handoff) | Owner accepted the supervised local demo at `b4d14b2` | Seven delegated reviews remain with their owners |

The repository copy lives at `docs/REVIEWS.md`. Each ID links to its record below.
Store restricted evidence with its custodian and put the approved receipt identifier in
the decision entry. The [wiki copy](https://github.com/ahmershahdev/auditfletch/wiki/Reviews) is read-only by convention.

## Technical decisions

Codex assessed the local Compose demonstration on 26 December 2026 (UTC+05:00).
The baseline was `5c854e7`. The [acceptance retest](QUALIFICATION.md#acceptance-retest)
identifies the changes and measurements made against that baseline.
These decisions describe the scope supported by the tests. The [owner decision](#lh-08-local-handoff) records the authorized scope.

## Local working copies

For an offline review, save a copy of the applicable section and decision form under
`runtime/review-records/<record-id>/`. Use one file per role and revision. For example,
`PR-02/manager-<commit>.md` and `PR-02/reviewer-<commit>.md` keep the two decisions
separate. The runtime directory is ignored by Git. Use the [current run](QUALIFICATION.md#current-workspace-checks)
to identify the tested revision. Transfer signed decisions to the designated custodian
and reference the receipt in the register before clearing a pending item.

## Where to record a decision

1. Use synthetic data in a fresh local workspace. Record the tested commit with
   `git rev-parse HEAD`. Use the same build for the review and retest.
2. Record the result under the matching ID below. A reviewer can submit a
   documentation pull request against this file, using the [decision form](#decision-form).
   Keep each earlier decision and append a new entry if a result changes.
3. Keep sensitive evidence in the reviewer's restricted archive. Only include a
   non-sensitive reference or receipt identifier in the repository. Keep names,
   addresses, passwords, codes, original uploads and private findings out of Git.
4. The workspace owner checks the reviewer role, revision, evidence and outcome
   before changing the roadmap. The wiki mirrors the reviewed register.

Use **Pending**, **Accepted**, **Changes requested** or **Blocked**. Acceptance
requires a named role, a verifiable decision dated by its author, and evidence
for every applicable check. An author cannot sign their own independent review.

## AR-01 Account and worker controls

**Reviewer decision pending.** M2. An independent application reviewer and worker operator own this review.

**Accept for a supervised demo.** The role exercise covered eight roles across nine sections.
During the processor outage all four files waited for retry.
After restart and dispatch of the due retries, three passed and the malformed JSON was rejected.
The duplicate-delivery test also held the first inspection open and observed one signed outcome.
The operator still needs to witness the outage and confirm the account flows with the independent reviewer.

- Reconcile the [roles](ARCHITECTURE.md) with a seeded administrator, owner,
  contributor, reviewer and observer. Check the sign-in, session change,
  invitation and appeal workflows using synthetic accounts.
- Verify that a submitted document remains pending until inspection finishes.
  Record the visible state when the inspection service is unavailable and on recovery.
- Compare the observed record history and account activity with the expected
  decisions. Record the environment, reviewer roles and any unresolved differences.

Local evidence includes the [role exercise](../scripts/review_qualification.py),
the [identity tests](../governance/test_verification.py) and the
[workflow tests](../governance/tests.py). The browser provider tests simulate
email and challenge responses.

## PR-02 Policy owner and reviewer

**Reviewer decision pending.** M3. A policy manager and a different reviewer each record a decision.

**Accept the synthetic workflow.** A manager could submit a policy but could not approve it.
A separate fixture account approved each version, and repeating the attestation left one entry per version.
The deadline advanced by 30 days.
I would demonstrate both cycles.
A policy manager and reviewer still need to judge the wording, deadlines and division of responsibilities in their own workflow.

Follow [Approve and schedule](WORKFLOWS.md#approve-and-schedule). Create a policy
with a 30-day review period. Request review, approve with the second account,
attest twice, reopen and repeat. Compare the signed snapshots, due dates and actors.
Confirm that a duplicate submission leaves one attestation per approved version.
Record any label, handoff or deadline that was unclear.

The [synthetic role exercise](../scripts/review_qualification.py) passed both
cycles. These accounts are fixtures. The two participant decisions are pending.

## EV-03 Evidence processing

**Reviewer decision pending.** M4. The scanner operator and evidence reviewer own this review.

**Limit use to fixtures.** The 500-file batch produced 499 clean results and one expected format error.
All 18 extra extraction and digest checks passed after the queue drained.
The earlier timeout matters when a second batch arrives behind a full queue.
I would keep the lab on synthetic files until the operator identifies the approved definition source and the reviewer checks representative layouts.

Record the candidate image IDs and definition version, source, age and update
decision. Follow the [extended corpus](QUALIFICATION.md#extended-document-checks)
with the authorized definitions and representative synthetic samples. Compare
file counts, extracted text, reviewer outcomes and digests. Log format errors,
queued items and timeouts separately. Record any language or layout limitations.

The isolated run used a local definition snapshot. The [worker extension](../scripts/inspection_qualification.py)
checks 18 extra samples across all five supported formats.

## AC-04 Archive custody

**Reviewer decision pending.** M5. A custodian outside the application administrator's control owns this record.

**Hold custody acceptance.** The restore matched 1,235 events and 569 artifact digests.
One operator controlled both copies.
I cannot establish that a separate custodian retained the same checkpoint.
The custodian needs to retrieve it independently, compare the range and issue a dated receipt with the retention period.

Record the journal range, checkpoint identifier, source revision and archive
receipt ID. Retrieve the checkpoint from separate storage, confirm the retention
period and compare the retained checkpoint with the history in a restored
synthetic workspace. Record the custodian's decision and next retention date.

The [local recovery drill](QUALIFICATION.md#current-workspace-checks) verified 1,235 events
and 569 artifacts. One operator controlled both databases.

## RC-05 Receiving team and restore

**Reviewer decision pending.** M6. The receiving team and recovery operator each record an outcome.

**Accept the local restore drill.** In the smaller retest, 53 records, 64 events and three artifacts matched after a 5.4-second recovery drill.
The same signed receipt verified on both copies.
The trial had no purged files.
The earlier 630-record drill took 18 seconds.
I would repeat the drill with the receiving team before using that time as a recovery commitment.
They need to confirm the totals and retention outcome under their own policy.

Use the [local receipt and restore procedure](OPERATIONS.md) with a synthetic
organization. Compare delivered totals with the receiver's observation.
Confirm duplicate delivery handling. Restore a backup under the receiver's
retention policy, run the verification command before reopening access and
record recovery time, retention outcome and any discrepancies.

The local operator replayed a schema 2 receipt with identical totals and
verified the original and restored copies of 630 records. The recipient's
backup policy and receipt confirmation are pending.

## AX-06 Accessibility and device review

**Reviewer decision pending.** M8 and M9. A keyboard and assistive technology reviewer owns this review.

**Accept the keyboard retest only.** At 320 CSS pixels, activating the skip link left keyboard focus outside the main landmark.
The corrected target receives focus.
The search field exposes its help text, and Escape returns focus from a suggestion.
The browser engine checks cover reflow and keyboard recovery.
A physical device and a screen reader are still needed to evaluate announcements and touch interaction.

On each supported physical device, record OS, browser, assistive technology,
input method, zoom and theme. Review the [workspace checklist](WORKFLOWS.md#final-local-review)
with keyboard and screen reader. Include skipped navigation, an invalid form,
search progress, no matches, a stale decision and reconnect. Check the announced
status, focus location, reading order, text wrapping, zoom, reduced motion and
task completion. Include a retest for each observed problem.

Six [browser configurations](QUALIFICATION.md#browser-and-role-checks) passed
keyboard and recovery checks. The widths simulate desktop and phone layouts.

## OP-07 Operations and independent review

**Reviewer decision pending.** M8. An independent reviewer and the service operator own this record.

**Request changes.** The clean build matched both package inventories, and the restore check preserved the journal and file digests.
Two of seven sign-in bursts exceeded four seconds at p95. The last three in that series passed.
The [busy-host run](QUALIFICATION.md#handoff-recheck) missed the same target.
I would retain the current admission policy and repeat the workload in an isolated window with measured host utilization before promising a response time.
The independent reviewer still owns the operational assessment.

Compare the [operating procedure](OPERATIONS.md), [engineering notes](SECURITY-ENGINEERING.md)
and [build inventory](ARCHITECTURE.md) with the proposed candidate. Keep dependency,
repository and container review decisions with the responsible reviewer. In the
public register, record scope, tool versions, date, outcome and references to
restricted evidence. Record any remediation, regression results and the recovery decision.

## LH-08 Local handoff

**Accepted for a supervised local demonstration.** The project owner accepted
[`b4d14b2`](https://github.com/ahmershahdev/auditfletch/commit/b4d14b2c4eae524c02aee19c45abed7c7a70e21a) on 26 December 2026 (UTC+05:00) during the handoff review.
This decision supersedes the earlier technical hold for the supervised walkthrough.
It covers loopback access with synthetic records, without a release tag or hosted deployment.

The owner deferred the seven remaining decisions to the roles listed above.
The [handoff recheck](QUALIFICATION.md#handoff-recheck) records the accompanying tests.
The role and restore exercises support a guided demonstration. Three of eight
shared sign-in bursts exceeded the four-second target, including the latest run. Allow time between group
sign-ins and follow the displayed retry instructions.

Before broader use, attach dated decisions for the tested revision to the matching entries above.
No calendar deadline was set. The owner will review a new candidate or change of scope separately.

## Decision form

Copy this block under the applicable record. Add one entry per reviewer and
revision. Keep the Git review link as the attribution if the reviewer uses a
public account.

```text
Record ID and reviewer role
Reviewed commit and environment
Review date and timezone
Evidence reference and observations
Decision and rationale
Outstanding action, owner and due date
Retest reference and date
```
