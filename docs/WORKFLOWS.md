# Workspace guide

Use synthetic files in a disposable development workspace. The workspace contains one organization. Members can read that organization's records. Business roles control the actions available on those records. Departments organize accountability. They do not restrict who can see sensitive evidence.

## Final local review

Start at [the demo](http://127.0.0.1:8000/). Use the private account in
`runtime/demo-account.txt` for the Django demo. The [setup guide](../README.md)
lists separate credentials for Compose. Use a fresh synthetic record for each
check so that you can identify your own changes in the history.

| Check | What to try | Expected result |
|---|---|---|
| Navigation | Open [/gudie/](http://127.0.0.1:8000/gudie/) and [/33/](http://127.0.0.1:8000/33/). Follow the guide suggestion on the first page. | Both URLs return the custom 404 page. The suggestion opens the guide. |
| Keyboard and motion | Switch themes, reload, then use Tab, Enter, arrows and Escape on a workspace dropdown. Repeat at a narrow width with reduced motion. | The theme persists. Focus stays visible and Escape cancels the pending choice. |
| Conflicting changes | Open a new control in two tabs. Advance its status in the first, then submit the old version in the second. | The second tab offers a return to the current record. History shows only one status change. |
| Reconnect | Type a title in a new form. Take the browser offline and reconnect without reloading. | The page reports the connection change and keeps the title. |
| Approval | Follow [Approve and schedule](#approve-and-schedule) with a policy manager and a separate reviewer. Approve twice, returning the policy to review between cycles. | Each approval has its own history entry. The owner can attest to each approved version. |
| Evidence | Follow [Collect and close](#collect-and-close) with closure proof required. Attempt closure before and after linking accepted evidence. | The first attempt is blocked. The successful decision appears in history and the export. |

For any failure, record the revision, role, browser, window width, steps and
observed result. Keep passwords, verification codes and private documents out
of the report. This review covers the local demo. [Release evidence](QUALIFICATION.md)
tracks separate operational and independent checks.

## Set up a review

1. As administrator, open **Workspace rules**. Enter one department path per line, such as "Operations / Finance". Each ancestor becomes a choice. Add one control framework per line. An empty list allows free text. The version number advances on publication.
2. Choose a high-risk threshold from 1 through 25. Likelihood and impact each range from 1 through 5. Multiply the scores to get exposure. A 3 by 5 case meets the default threshold of 15. Reports use the latest rule revision.
3. Optionally require a reviewer different from the owner and creator for final decisions. Assign a second reviewer before enabling this rule. Require closure proof when remediation must link to accepted evidence.
4. From **Team**, invite the control owner, contributor, auditor and reviewer. The read-only auditor can inspect the register, reports and signed exports. Attempts to change workspace records are denied. Changing a role invalidates the old session. Disabling an active non-admin member requires a reason. A suspended member can sign in to the access review form with their password and send one review request. An administrator reviews it under Team and can restore access.
5. A disabled account and a pending verification are distinct. Activation and reinstatement use separate checks. The default disposable email list is configurable with DISPOSABLE_DOMAINS. Review a false positive with the workspace operator before editing the list.

## Approve and schedule

- Assign a control or policy to an active teammate. Set **Review days** to schedule the next review on approval. The due date and signed decision apply to that version. Once approved, members can attest to the latest version. Repeated submission by one person on the same version produces one attestation.
- Edit policy text after returning an approved policy to review. The record history keeps the prior signed snapshots. Earlier attestations refer to the exact version reviewed.
- Request a temporary exception from a control, risk or finding. Record compensating measures and a future expiry. An approved exception remains in the register after expiry and appears in Reports. Document the reason when accepting a risk.

## Collect and close

1. Link a request to a control. Upload evidence to the request. Dates are optional as a pair. When supplied, both dates are inclusive. An accepted artifact outside that period cannot support request acceptance or closure.
2. In Compose, inspect the scan state on the record. A queued file stays unavailable until its digest and inspection pass. Search includes the extracted text of eligible files. A repeated digest on the same request produces a form error. Retain each distinct submission as a separate evidence record.
3. Move the artifact into review. Compare low-confidence OCR with the source file and provide a note before acceptance. A score below 85 triggers this check. The score is the mean of Tesseract word scores for a single image. A text file uses 100 for direct decoding. Neither score measures the truth of a claim. Resubmit rejected decisions through review.
4. For an audit, put a check on each line of **Checklist** and record observations under **Sample**. Mark completed items with [x] followed by a space and the check description. Fieldwork with a checklist requires completed items and observations before closure. Close linked actions before findings, then close the audit.
5. Attach accepted evidence on an action before submitting it for review when workspace rules require proof. Approval, rejection and closure decisions include actor and version. The activity export includes the signed snapshots and a per-event verification result.

## Monitor work

**Reports** includes framework totals, risk scores, coverage periods, overdue work and issue age. Administrators, reviewers, auditors and read-only auditors have workspace-wide CSV access. Other users receive their own assignments. Use report templates to export controls or open actions and findings. The sandbox returns status counts in JSON and sends no workspace data to external hosts.

Policy managers can return their own approved policies to review. Each new approval sets a review deadline and the owner can attest again to the new version.

Administrators also see current team reminders on Overview, including the owner for delegated work. These are in-app notices. When a deadline or owner changes, old reminders drop out immediately. Owners see deadline reminders on Overview. Run `python manage.py maintain_workspace` to refresh reminders manually. The worker schedules the same job hourly. Each recipient, due date, record and reminder category identifies one alert. Reapproval starts a fresh review interval.

Offline feedback preserves the current form while the tab stays open. Check the current record version before submitting again. Reopening the page discards unsaved entries.

## API

The API uses the normal authenticated browser session and organization membership. Sign in, then open [the schema](http://127.0.0.1:8000/workspace/api/v1/openapi.json). List records at /workspace/api/v1/records/ and use kind and page for filtering and pagination. Append the record UUID and a trailing slash for details. Evidence details include file metadata and inspection status. Original bytes require the separately authorized download route. An unauthenticated request returns 401. A missing membership returns 403 and a record in another organization returns 404.

## Rendered examples

| Configure approvals on desktop | Inspect reports on a narrow screen |
|---|---|
| ![Workspace rules showing department paths and review settings](screenshots/chromium-1440-settings.png) | ![Reports with control totals, review dates and template exports at 390 pixels](screenshots/chromium-390-reports.png) |
