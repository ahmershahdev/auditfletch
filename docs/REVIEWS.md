# Local acceptance reviews

Use these records to decide whether the local demonstration is ready for handoff.
The [roadmap](ROADMAP.md) defines the scope. The [qualification log](QUALIFICATION.md)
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
| [LH-08](#lh-08-local-handoff) | Local clone, build and [qualification results](QUALIFICATION.md) | Owner's final local decision |

The repository copy lives at `docs/REVIEWS.md`. Each ID links to its record below.
Store restricted evidence with its custodian and put the approved receipt identifier in
the decision entry. The [wiki copy](https://github.com/ahmershahdev/auditfletch/wiki/Reviews) is read-only by convention.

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

**Pending.** M2. An independent application reviewer and worker operator own this review.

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

**Pending.** M3. A policy manager and a different reviewer each record a decision.

Follow [Approve and schedule](WORKFLOWS.md#approve-and-schedule). Create a policy
with a 30-day review period. Request review, approve with the second account,
attest twice, reopen and repeat. Compare the signed snapshots, due dates and actors.
Confirm that a duplicate submission leaves one attestation per approved version.
Record any label, handoff or deadline that was unclear.

The [synthetic role exercise](../scripts/review_qualification.py) passed both
cycles. These accounts are fixtures. The two participant decisions are pending.

## EV-03 Evidence processing

**Pending.** M4. The scanner operator and evidence reviewer own this review.

Record the candidate image IDs and definition version, source, age and update
decision. Follow the [extended corpus](QUALIFICATION.md#extended-document-checks)
with the authorized definitions and representative synthetic samples. Compare
file counts, extracted text, reviewer outcomes and digests. Log format errors,
queued items and timeouts separately. Record any language or layout limitations.

The isolated run used a local definition snapshot. The [worker extension](../scripts/inspection_qualification.py)
checks 18 extra samples across all five supported formats.

## AC-04 Archive custody

**Pending.** M5. A custodian outside the application administrator's control owns this record.

Record the journal range, checkpoint identifier, source revision and archive
receipt ID. Retrieve the checkpoint from separate storage, confirm the retention
period and compare the retained checkpoint with the history in a restored
synthetic workspace. Record the custodian's decision and next retention date.

The [local recovery drill](QUALIFICATION.md#current-workspace-checks) verified 1,235 events
and 569 artifacts. One operator controlled both databases.

## RC-05 Receiving team and restore

**Pending.** M6. The receiving team and recovery operator each record an outcome.

Use the [local receipt and restore procedure](OPERATIONS.md) with a synthetic
organization. Compare delivered totals with the receiver's observation.
Confirm duplicate delivery handling. Restore a backup under the receiver's
retention policy, run the verification command before reopening access and
record recovery time, retention outcome and any discrepancies.

The local operator replayed a schema 2 receipt with identical totals and
verified the original and restored copies of 630 records. The recipient's
backup policy and receipt confirmation are pending.

## AX-06 Accessibility and device review

**Pending.** M8 and M9. A keyboard and assistive technology reviewer owns this review.

On each supported physical device, record OS, browser, assistive technology,
input method, zoom and theme. Review the [workspace checklist](WORKFLOWS.md#final-local-review)
with keyboard and screen reader. Include skipped navigation, an invalid form,
search progress, no matches, a stale decision and reconnect. Check the announced
status, focus location, reading order, text wrapping, zoom, reduced motion and
task completion. Include a retest for each observed problem.

Six [browser configurations](QUALIFICATION.md#browser-and-role-checks) passed
keyboard and recovery checks. The widths simulate desktop and phone layouts.

## OP-07 Operations and independent review

**Pending.** M8. An independent reviewer and the service operator own this record.

Compare the [operating procedure](OPERATIONS.md), [engineering notes](SECURITY-ENGINEERING.md)
and [build inventory](ARCHITECTURE.md) with the proposed candidate. Keep dependency,
repository and container review decisions with the responsible reviewer. In the
public register, record scope, tool versions, date, outcome and references to
restricted evidence. Record any remediation, regression results and the recovery decision.

## LH-08 Local handoff

**Pending.** M10. The project owner makes the local acceptance decision.

Confirm the tested commit, CI checks, migration and seed, local stack, restored
data counts and [performance results](QUALIFICATION.md). Review every outstanding
item above, document any deferrals and keep local acceptance separate from stable
release approval. The authorized handoff is reviewed main with local access only.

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
