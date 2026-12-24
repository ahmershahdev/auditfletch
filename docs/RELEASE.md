# Auditfletch 0.1.0-rc.1

This prerelease is for local evaluation with synthetic records. Use the [installation guide](https://github.com/ahmershahdev/auditfletch#run-the-demo) to create an isolated workspace. Review [the acceptance ledger](https://github.com/ahmershahdev/auditfletch/blob/v0.1.0-rc.1/docs/ROADMAP.md) before evaluating a production rollout.

## What to try

- Assign a control, request evidence, reject an incomplete submission and review its replacement.
- Trace a finding through remediation, closure proof, versioned decisions and the signed history.
- Follow a policy through its next review, compare exposure and export the scoped report.
- Explore the interactive walkthrough on desktop and mobile. The runner returns to the top and respects reduced motion.

## Candidate images

The web and Celery services share the app image. The processor image runs document inspection and OCR on the private inspection network. The full Compose setup also needs PostgreSQL, Redis and ClamAV.

```sh
docker pull ghcr.io/ahmershahdev/auditfletch-app:0.1.0-rc.1
docker pull ghcr.io/ahmershahdev/auditfletch-processor:0.1.0-rc.1
```

To use these builds with the checkout, add a local Compose override with the following contents and run the [inspection demo](https://github.com/ahmershahdev/auditfletch#start-the-inspection-stack) with `docker compose up -d --no-build --wait` in place of the build step.

```yaml
services:
  app:
    image: ghcr.io/ahmershahdev/auditfletch-app:0.1.0-rc.1
  worker:
    image: ghcr.io/ahmershahdev/auditfletch-app:0.1.0-rc.1
  processor:
    image: ghcr.io/ahmershahdev/auditfletch-processor:0.1.0-rc.1
```

Check both image digests against the attached manifest. The package lists describe the installed Python environments in the published images. The CycloneDX inventories in the source tree describe the locally qualified builds.

## Verification and limits

The [qualification log](https://github.com/ahmershahdev/auditfletch/blob/v0.1.0-rc.1/docs/QUALIFICATION.md) includes the two database runs, 500-file batch, browser checks and shared-IP burst failures. Independent review, manual accessibility checks and the remaining load and role cases are open. Use a fresh demo database or take a tested backup before migration. Keep the previous image digests with the corresponding database snapshot for rollback.

[Workspace guide](https://github.com/ahmershahdev/auditfletch/wiki/Workflows) · [Architecture](https://github.com/ahmershahdev/auditfletch/wiki/Architecture) · [Operations](https://github.com/ahmershahdev/auditfletch/wiki/Operations) · [Security reporting](https://github.com/ahmershahdev/auditfletch/blob/v0.1.0-rc.1/SECURITY.md)
