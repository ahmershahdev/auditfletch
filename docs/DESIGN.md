# Product design and discoverability

Auditfletch uses an original identity with a folded letter A and verification stroke. Glacier-blue gradients, arctic glass, deep navy and ice-blue surfaces create the visual identity. Self-hosted Manrope and Inter provide premium typography. The homepage maps controls, evidence and audit review onto an original alpine panorama. Each waypoint is a standard link. The image has two locally served WebP sizes, with a smaller crop for narrow screens. The editorial headings pair the sans serif with an italic serif. The navy footer groups product, resources and legal links. A separate floating link appears after scrolling, supports keyboard navigation and honors reduced motion.

The product console prioritizes navigable workflows, record status, owners, due dates and actionable reports. It uses a consistent responsive grid, visible keyboard focus, touch-friendly controls, form errors, meaningful placeholders, status text and reduced-motion support. Tap, flick, or use the keyboard to move a sun or moon across a miniature alpine skyline. It remembers light or dark mode on this device. With reduced motion enabled, the palette changes immediately. The custom selection color, unselectable main headings and thin scrollbar are shared across the interface.

## Recovery and keyboard checks

When a request limit is reached, the page shows the wait in minutes and a keyboard-accessible route back. The records API keeps its JSON error envelope. Both responses provide a `Retry-After` header in seconds. If two people change a record, the second submission opens a conflict page with a link to the current version.

Focus scrolling finishes before a list opens. [Mobile keyboard state](screenshots/mobile-keyboard-workflow.png) shows the highlighted option and its trigger. Press Home, End or the arrow keys to navigate, Enter to confirm or Escape to leave the value unchanged.

## Dropdowns

Opening a navigation panel or single-choice list lowers a small climber on a rope. The illustration ignores pointer input. Reduced-motion settings remove the entrance animation. Arrow keys, Home, End and typed prefixes move the highlight. Enter and Space confirm, and Escape cancels. The underlying select still supplies the form value, validation and reset behavior. Browsers without popover support retain their native controls.

## Research

- [Godly](https://godly.website/) and [Godly design-system analysis](https://opendesign.cc/en/?open=godly) informed restrained editorial composition, neutral whitespace and clear typography.
- [Awwwards Mobile Excellence guidance](https://www.awwwards.com/mobile-excellence-guidelines.pdf) informed legible controls, clear CTAs, responsive layouts and compact delivery.
- [Vanta dashboard design case study](https://daysun-wbs.webflow.io/project/vanta) informed modular governance workflows and straightforward status visibility.
- [Cyera AI Guardian, 2026 website award case](https://www.cssdesignawards.com/sites/cyera-ai-guardian/50227/) informed a distinct conceptual security visual; the Auditfletch illustration was generated specifically for the control/evidence relationship.
- [Tenity's visual concept](https://dgrees.studio/works/tenity/) informed the crystal-glass material direction and differentiated product narratives.

## Public discovery

The thirteen public pages, including the homepage, product pages, workflow guide, trust center, FAQ, about, terms and privacy, have canonical metadata, descriptive page titles, Open Graph and social previews, site/application/organization JSON-LD, breadcrumbs and breadcrumb structured data. The sitemap lists only those public pages. The public LLM files describe implemented capabilities. Account and workspace routes use authenticated access and contain noindex directives.

Private responses bypass shared caching. Static assets use manifest fingerprints, compressed serving and immutable caching. Discovery resources use content-derived ETags. This supports performance while keeping record reads fresh after changes.

The design uses semantic HTML with CSS and a compact script for theme and mobile navigation. Browser verification and screenshot references are recorded in [verification](VERIFICATION.md).

## Workspace interactions

| Product pattern | Observation | Application in this workspace |
|---|---|---|
| [Vanta audit requests](https://help.vanta.com/en/articles/12293647-conducting-an-audit) | An auditor works against specific requests with their own details. | Start the upload from a linked request. Keep attachments grouped by that request and retain the same reference through review. |
| [Drata policy renewals](https://help.drata.com/en/articles/13551591-manage-policy-renewals) | A renewal date separates a saved policy from the next occasion to review it. | Capture cadence in days, show the resulting deadline and record attestation against the exact approved version. |
| [Secureframe risk management](https://support.secureframe.com/en/articles/15111220-risk-management-module) | Teams compare exposure using likelihood and impact. | Expose both factors, show the product, and let administrators set the reporting threshold for the workspace. |

The original panel, field and left navigation styles continue through the administration and review pages. In the first desktop rendering, the grid compressed the labels for two independent review options into a vertical column of letters. The rules now use a full-width row with the checkbox beside its label. Browser checks exercise the keyboard and verify space for the label. On narrow reports, long headings wrap and counters keep their digits together. The integration preview stays inside the signed-in workspace.

The local screenshots in [Workflows](WORKFLOWS.md#rendered-examples) use synthetic demo records. They show these specific screens and states. Validate keyboard navigation, zoom, theme switching, network loss and screen-reader announcements against the signed-in flows during release review.

## Search previews

The public page title identifies the topic and product. Each page pairs a visible heading with a description specific to its workflow. The landing page highlights governance, risk and compliance, and the controls, risks, evidence and audit pages target their own tasks. Recheck canonical links, Open Graph metadata and JSON-LD against the sitemap after editing the public catalog. Search engines may select different title links and snippets. See Google's [title link guidance](https://developers.google.com/search/docs/appearance/title-link) and [snippet guidance](https://developers.google.com/search/docs/appearance/snippet).
