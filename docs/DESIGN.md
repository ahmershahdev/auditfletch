# User experience, visual research and discoverability

## Project design direction

Auditfletch — Governance, risk and compliance evidence workflows.

Django platform for evidence-driven internal governance, audit scheduling, policy controls and accountable review workflows with Python document processing.

Use a purpose-designed product console with clear workflow navigation, accessible tables/forms, meaningful visualization, data provenance, and explicit loading and failure state. Public pages explain the implemented product and provide navigation. Avoid unnecessary effects in dense workflows.

Roles: Control owner, policy manager, evidence contributor, auditor, reviewer, risk manager, administrator.

- Research at least three relevant Awwwards/product examples and domain workflows in M1, document inspiration and decisions, create original identity, information architecture, states, typography, spacing, tokens and accessible prototype. Use realistic assets where appropriate with licensing and attribution. Prioritize user task completion and originality.
- Build responsive light/dark/system themes, keyboard-friendly controls, appropriate touch target sizes, visible focus, color-independent status and screen reader semantics. Use motion with purpose and reduced-motion alternatives. Add Three.js/3D or Lenis-style scroll only if it meaningfully communicates product behavior and respects accessibility/device capability. Do not place ornamental motion in critical transactions/tasks.
- Design loading, empty, validation, permission denied, 404, error, offline and reconnect behavior. Cache safe shell/public content, protect private data, distinguish pending offline drafts from confirmed server mutations, reconcile versioned updates and revalidate permissions, prices, deadlines, capacity and transaction state.
- Public web surfaces use meaningful headings, stable clean slugs, breadcrumbs where appropriate, real 404 status, canonical URLs, title/description, OG metadata, sitemap/robots and JSON-LD that matches visible content. Restrict private pages with authorization and noindex. Generate public-only llms.txt/llms-full.txt from accurate documentation.
- Use public/private cache headers, fingerprinted assets, ETags, negotiated gzip/Brotli, compression of images, byte budgets, pagination/virtualized lists where needed, scoped cache keys and invalidation after writes. Native apps measure launch and resource use; web measures Core Web Vitals and slow/network-failure states. Avoid shared cache leaks.
- At release capture actual consistent viewport screenshot grids in 2x2/3x3 layout for key role workflows, alt text, polished original logo, diagrams and setup. Include UI screenshots in README and wiki alongside actual test/benchmark evidence.

## Sources

- [Awwwards performance and usability guidance](https://www.awwwards.com/mobile-excellence-guidelines.pdf)
- [Awwwards offline PWA design](https://pwa-book.awwwards.com/chapter-6)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/)
- [Core Web Vitals](https://web.dev/articles/vitals)
