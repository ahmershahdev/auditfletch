import json

from django.conf import settings
from django.http import Http404
from django.shortcuts import render
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_safe


PAGES = {
    "platform": {
        "title": "Governance, risk and compliance platform",
        "category": "Platform",
        "intro": "Bring controls, policies, risks, evidence and audit decisions into an accountable workspace. Give each requirement a clear owner and a reliable history.",
        "sections": [
            ("Define your program", "Set control requirements, framework references, departments and ownership. Versioned policies document the expectations your team follows."),
            ("Collect and verify evidence", "Create evidence requests linked to controls, validate text-based artifacts and review their integrity using stored SHA-256 digests."),
            ("Manage exceptions and findings", "Capture risks and findings, assign corrective work and track due dates through review and closure."),
            ("See the full picture", "Use reports and automated completeness checks to identify active controls missing accepted evidence, overdue work and unresolved high-exposure risks."),
        ],
        "related": ["controls", "risks", "evidence", "audits", "reporting"],
    },
    "controls": {
        "title": "Controls and policy management",
        "category": "Governance",
        "intro": "Make requirements clear, assign accountability and document the decisions that turn policies into operational controls.",
        "sections": [
            ("Structure your control register", "Create requirements with a title, reference, framework, department, owner and due date. Search and filter your register to locate the work that matters."),
            ("Maintain policy history", "Update policy descriptions and metadata with version checks. Activity snapshots preserve the actor and record version behind each change."),
            ("Review with purpose", "Move controls from draft to active, review and approved. Accountable reviewers make decisions within their roles, with administrative access for workspace operators."),
            ("Connect requirements to proof", "Link evidence requests and risks to the relevant control. Completeness reports identify active or approved controls without accepted evidence."),
        ],
        "related": ["evidence", "risks", "reporting"],
    },
    "risks": {
        "title": "Risk register and risk management",
        "category": "Risk management",
        "intro": "Understand exposure, prioritize mitigation and track the people responsible for each decision.",
        "sections": [
            ("Capture and assess", "Record a risk with scope, description, severity and ownership. Score likelihood and impact from one to five to produce a consistent exposure score."),
            ("Connect risk to a control", "Link risks to mitigating controls so the relationship between exposure and requirements remains visible."),
            ("From assessment to action", "Move risks through assessment, mitigation or acceptance. Assign remediation work and deadlines to address identified exposure."),
            ("Prioritize unresolved exposure", "Completeness checks identify open risks with a score of fifteen or higher and highlight overdue work for follow-up."),
        ],
        "related": ["controls", "audits", "reporting"],
    },
    "evidence": {
        "title": "Audit evidence collection and review",
        "category": "Evidence management",
        "intro": "Connect supporting material to the right requirement and keep the path from collection to review visible.",
        "sections": [
            ("Request with context", "Create an evidence request linked to a control. Provide the scope, accountable owner and deadline so contributors understand the requirement."),
            ("Collect structured evidence", "Attach UTF-8 text, CSV or JSON artifacts up to 1 MB. The workspace validates files, extracts searchable text and detects duplicate attachments on the same request."),
            ("Verify integrity", "Each original artifact has a SHA-256 digest. The application checks the digest before acceptance and authenticated download."),
            ("Record an accountable decision", "Review submitted evidence and record acceptance or rejection. A request requires accepted evidence before it moves to acceptance or closure."),
        ],
        "related": ["controls", "audits", "security"],
    },
    "audits": {
        "title": "Audit and remediation workflows",
        "category": "Audit operations",
        "intro": "Follow an audit from planning to a recorded conclusion, with findings and corrective work connected to their source.",
        "sections": [
            ("Plan and assign", "Capture audit scope, framework, department, owner and due date. Move the audit through planning, fieldwork and review."),
            ("Document observations", "Create findings linked to the audit with clear descriptions, severity and accountable owners. Track review and approval decisions."),
            ("Resolve corrective work", "Link remediation to findings or risks and progress work through implementation and review. Open corrective work blocks finding closure."),
            ("Close with confidence", "An audit closes once linked findings are resolved. Versioned, signed activity history supports a traceable record of the decisions taken."),
        ],
        "related": ["evidence", "risks", "reporting"],
    },
    "reporting": {
        "title": "Audit reporting and control coverage",
        "category": "Reporting",
        "intro": "See your program's current state, identify gaps and share structured evidence of the work your team has completed.",
        "sections": [
            ("Read the operational dashboard", "Review approved control coverage, open risks, pending evidence decisions and overdue items in one overview."),
            ("Check completeness", "Identify active or approved controls lacking accepted evidence, incomplete overdue records and open high-exposure risks."),
            ("Export structured reports", "Export scoped CSV records or, with appropriate authorization, a signed JSON activity history with version and chain verification."),
            ("Integrate with your workflows", "The authenticated read API provides JSON record projections and paginated access through an OpenAPI description."),
        ],
        "related": ["platform", "security", "guide"],
    },
    "security": {
        "title": "Workspace security and data protection",
        "category": "Trust center",
        "intro": "Auditfletch handles governance records with scoped access, integrity verification and carefully controlled account workflows.",
        "sections": [
            ("Identity and access", "Organizations have isolated workspaces. Administrators manage roles and invitations, member access changes invalidate prior sessions, and optional authenticator MFA supports single-use recovery codes."),
            ("Protect account actions", "Email verification and password recovery use one-time codes with a ten-minute lifetime. Rate limits and honeypot fields protect account forms, and configured Google reCAPTCHA provides an additional challenge."),
            ("Protect data boundaries", "Django CSRF tokens, nonce-based content security policy, parameterized ORM queries, scoped authorization and secure production cookies protect authenticated operations."),
            ("Maintain integrity", "Artifact hashes are checked before acceptance and download. Signed activity snapshots and signature chaining support modification and gap detection inside the recorded history."),
            ("Report a vulnerability", "Use the repository's private security reporting channel. Include a minimal reproduction and the affected feature, while keeping real account data and credentials private."),
        ],
        "related": ["privacy", "terms", "faq"],
    },
    "about": {
        "title": "About Auditfletch",
        "category": "Company",
        "intro": "Auditfletch was created around a simple principle: governance work is easier to trust when requirements, evidence and decisions stay connected.",
        "sections": [
            ("Our focus", "We build a focused workspace for teams evaluating operational requirements, tracking exposure and reviewing evidence. Clear ownership and traceable decisions drive the product."),
            ("Our design approach", "A carefully structured interface puts the most actionable information first. Accessible forms, responsive layouts and deliberate visual hierarchy make everyday work easier to navigate."),
            ("Our engineering approach", "The application uses a transparent data model, scoped access, versioned records and tested workflow invariants. Local and containerized environments support reproducible evaluation."),
            ("Our product direction", "We continue to develop the evidence-processing and governance capabilities in the project's roadmap, with careful attention to security, privacy and usability."),
        ],
        "related": ["platform", "security", "faq"],
    },
    "faq": {
        "title": "Frequently asked questions",
        "category": "Resources",
        "intro": "Find answers about workspace access, evidence, reviews and reporting.",
        "sections": [
            ("What does Auditfletch do?", "It brings controls, policies, risks, evidence requests, audits, findings and remediation into an organization-scoped workspace."),
            ("Who can create a workspace?", "Create an account as an organization administrator, then invite appropriate control owners, policy managers, contributors, auditors, risk managers and reviewers."),
            ("What file types are supported?", "Validated UTF-8 text, CSV and JSON artifacts up to 1 MB are supported by the current evidence workflow."),
            ("Can I invite colleagues?", "Administrators can generate time-limited private invitations and assign each colleague a role. They can manage or revoke access from Team."),
            ("Can I export data?", "Reports can export organization-scoped CSV records. Administrators, auditors and reviewers can also export signed activity history."),
            ("How are password resets verified?", "A random code sent to your registered email expires in ten minutes and is usable once. Authenticator MFA remains required for accounts that enable it."),
            ("Does the product certify our organization?", "Auditfletch supports internal governance tracking and evidence review. Certification and regulatory assessments are performed by the appropriate independent assessors."),
        ],
        "related": ["guide", "security", "privacy"],
    },
    "terms": {
        "title": "Terms of service",
        "category": "Legal",
        "intro": "These terms describe the conditions for using the Auditfletch workspace and its governance features.",
        "sections": [
            ("Account and workspace use", "Provide accurate account information, protect access credentials and use the workspace only for purposes you are authorized to perform. Workspace administrators manage colleague access and responsibilities."),
            ("Acceptable use", "Use the service lawfully and respect the rights of others. Avoid unauthorized access, abusive traffic, malicious uploads and attempts to circumvent access or security controls."),
            ("Your records and evidence", "You remain responsible for the records you submit, including permissions to upload supporting material. Review findings and exports before using them in organizational decisions."),
            ("Service scope", "Auditfletch provides governance tracking and review tools. Organizations are responsible for evaluating their own requirements, obtaining appropriate professional advice and arranging independent certification when needed."),
            ("Availability and changes", "Features may evolve as the service develops. Maintain copies of important records and use available export functions. Access may be restricted where necessary to protect workspace security or address abuse."),
            ("Questions and concerns", "Contact your workspace administrator for organization-specific access matters. Product and security concerns can be raised with the project maintainer through the repository's appropriate channels."),
        ],
        "related": ["privacy", "security", "faq"],
    },
    "privacy": {
        "title": "Privacy policy",
        "category": "Legal",
        "intro": "This notice explains the information handled by the Auditfletch application and how it is used to operate your workspace.",
        "sections": [
            ("Information we handle", "Account email addresses, organization names, assigned roles, workspace records, evidence artifacts and their metadata, review decisions and session information are processed to provide the service."),
            ("How the application uses information", "Information supports authentication, workspace operations, access control, evidence verification, record history, reporting and account security. Transactional email sends verification and recovery codes when email delivery is configured."),
            ("Service providers", "Configured deployments may use Resend to deliver transactional email and Google reCAPTCHA to assess account-form abuse. These services receive the information necessary for their respective functions."),
            ("Access and security", "Workspace records are scoped to the organization. Authorized members can read organization records and approved roles can make changes. Signed history, authentication, permissions and protected transport support integrity and security."),
            ("Retention and exports", "Workspace information is retained in the organization's records and backups according to its deployment and retention arrangements. Authorized users can export records and signed history."),
            ("Your requests and choices", "Manage account security in your workspace and contact your workspace administrator for access, correction or account-related requests. Contact the project maintainer privately for service-level privacy or security concerns."),
            ("Cookies and browser storage", "The application uses session and CSRF cookies for authentication and request protection. Local browser storage remembers your theme preference. Configured reCAPTCHA may use additional browser technologies for abuse protection."),
        ],
        "related": ["terms", "security", "faq"],
    },
}


def public_paths():
    return ["/", "/guide/", *[f"/{slug}/" for slug in PAGES]]


@require_safe
def page(request, slug):
    if slug not in PAGES:
        raise Http404
    content = PAGES[slug]
    path = f"/{slug}/"
    url = settings.SITE_URL + path
    graph = [
        {"@type": "WebPage", "name": content["title"], "url": url, "description": content["intro"]},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": settings.SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": content["title"], "item": url},
        ]},
    ]
    if slug == "faq":
        graph.append({"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": question, "acceptedAnswer": {"@type": "Answer", "text": answer}}
            for question, answer in content["sections"]
        ]})
    related = [
        (f"/{key}/", PAGES[key]["title"]) if key in PAGES else ("/guide/", "Workspace guide")
        for key in content["related"]
    ]
    # Escape HTML delimiters before embedding JSON in the script element.
    schema = json.dumps({"@context": "https://schema.org", "@graph": graph}).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return render(request, "public_page.html", {
        "public_page": True, "canonical_path": path, "page": content, "slug": slug,
        "related": related, "schema_json": mark_safe(schema),
    })
