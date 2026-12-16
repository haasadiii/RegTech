# Changelog

## Redesign, phase 2: core experience (released 2026-12-16)

Released on 16 December 2026 (PR #5). The product owner approved the release from screenshots, without a separate preview app. The engine, scoring, gates and results are unchanged.

- **New identity (decisions D-01, D-02).** Concept B "Assurance brief": top navigation, Geist (self-hosted, OFL), one Luxembourg-blue accent, hairline rules instead of boxes, and status always shown as a word plus a colour. Light and dark themes are both styled.
- **Today (D-04).** One home per demonstration perspective: Executive Management, Compliance Officer, Risk Analyst, Control Owner and Internal Auditor. The executive brief opens with a one-sentence position built from engine counts and at most five priorities. Each priority shows its evidence chain (requirement → control → test → evidence → action).
- **Record panel.** A right-side sheet for controls, requirements, risks, actions, evidence and incidents. It answers why, what evidence, who owns it and what comes next, and shows the engine's own calculation and decision trace. List pages show an inline "Evidence behind this record" block when a row is selected.
- **Evidence confidence (D-06).** Plain labels mapped one to one from the engine's states and gates, with the engine term always visible. No invented numbers.
- **Work-queue model.** `src/regtech/v3/workqueue.py`, a pure-Python module with one documented ordering rule.
- **Tests.** 243 → 303 pytest tests, including record values equal to the engine, exhaustive confidence mapping, an auditor view with no mutating buttons, and demo data byte-identical after a full workflow. The browser E2E run goes from 28 to 41 checks: one-click drill-down for all 18 KPIs, evidence within two clicks for 13 of them, at most 7 items above the fold for every perspective, and the automated five-minute path.
- **Docs.** Requirement statuses in `docs/redesign/REQUIREMENTS.md`, implementation decisions I-07 to I-12, and screenshots re-captured by the E2E run.

## Redesign, phase 1: research and decisions (2026-12-16)

Documentation only. No change to the application, the engine or any result. See `docs/redesign/`.

- **Research.** Five 2025–2026 industry surveys (CUBE, Hyperproof, Onspring, IIA Pulse, RegScale) and G2 review themes. Each source records its sample, date and publisher bias. Twelve common GRC complaints are classified as verified, partly supported or assumption.
- **Requirements.** 19 requirements traced to that evidence, each with a measurable acceptance criterion and test method, plus a scripted five-minute test.
- **Decisions.** Two visual concepts built on real synthetic engine output, an architecture assessment of Streamlit, and six product decisions for the product owner.
- **Baseline.** Screenshots of every page before the redesign, and the checkpoint branch `checkpoint/pre-redesign-2026-12-16`.

## Visual refresh of the Streamlit app (2026-12-15)

Presentation only: no change to the engine, the service layer or any number. All 243 tests pass and the browser E2E run passes 28/28 checks (one new check: the sidebar starts collapsed on a phone). The screenshots in `docs/screenshots/` were re-captured by that run. `docs/RegTech_V3_Test_Execution_Report.md` still records the earlier release run (27/27).

- **Identity.** Deep navy navigation rail with a RegTech DRCI logo, IBM Plex Sans self-hosted from `app/static/fonts` (SIL Open Font License, no calls to external font services), muted borders and a tighter type scale. Light and dark themes are both styled.
- **Navigation.** Material icons instead of emoji, every page visible (no "View more"), and the sidebar starts collapsed on phones.
- **Executive dashboard.** A one-line status summary (action needed / watch / info / on track), then the 18 KPI tiles in an equal-height grid grouped by domain. Each tile shows its status as a word and a colour, never colour alone; *View records* replaces *Records →*. Two columns on phones.
- **Pages.** Compact page headers with no empty band above the title, an overview with a clear title, framework tags and a calm disclaimer note, equal-height guided-demo cards with specific actions, filter toggles that no longer truncate, chart titles that no longer overlap legends, status colours for vendor concern, and an architecture diagram that follows the light / dark theme.

## Repository maintenance (2026-12-15)

No change to the engine, the application or any result. All 243 tests pass. The V2 pipeline outputs (46 files) and the V3 build (85 files) were compared before and after: they are identical apart from the generation timestamp, which differs between any two runs.

- **Live dashboard.** The offline V3 dashboard is deployed to GitHub Pages by `.github/workflows/pages.yml`.
- **Streamlit Community Cloud ready.** `app/streamlit_app.py` adds `src/` to the import path itself, so `streamlit run app/streamlit_app.py` works without `PYTHONPATH`. This was tested in a clean process. The deployment steps are in `docs/DEPLOYMENT.md`.
- **Code formatted with ruff** (line length 120). An AST comparison of all files confirmed no logic change, and 21 unused imports were removed. CI now checks linting and formatting.
- **README** has CI, demo and test badges and a link to the live dashboard. The implementation plan, progress log and V1/V2 notes moved to `docs/history/`.

## 3.0.0 — 2026-12-15 (V3 Professional)

The V2 engine is preserved unchanged as the single source of business logic (git tag `v2.0.0-baseline`). V3 adds an interactive application and service layer around it.

### Added
- **Interactive Streamlit application** with 13 pages: overview and guided demo, executive dashboard (18 KPIs with drill-down), regulatory intelligence, control assessment, evidence register, ICT risk and scenarios, DORA resilience, third-party risk, AI governance, remediation, reports and downloads, audit trail and administration, global search. It has light and dark themes and global filters.
- **Service layer** (`src/regtech/v3/`): typed pydantic inputs, SQLite workspace with migrations, hash-chained audit log, safe evidence store (SHA-256, versions, upload validation), and engine-backed recalculation from reviewer-approved inputs only.
- **Five explicit control states** (Effective, Partially effective, Ineffective, Not tested, Insufficient evidence) with full decision traces. Tests follow a draft → independent review workflow.
- **Evidence register**: metadata, classification, validity and expiry monitoring, control and requirement mappings, review with segregation of duties, versions, integrity verification and bundled synthetic samples.
- **Scenario simulator** with 8 templates. It compares inherent, demonstrated, prudent, asserted, hypothetical post-treatment and best-case results, and every hypothetical result is labelled.
- **DORA workspace**:
  - major-incident classification (RTS (EU) 2024/1772) and reporting deadlines (RTS (EU) 2025/301), with an incident workflow;
  - RTO/RPO monitoring, testing register, contracts, exit strategies, concentration and the dependency map;
  - an illustrative Register of Information export.
- **Third-party workspace**: vendor profiles, multi-bidder comparison with knock-out and critical-floor disqualification applied before ranking, and downloadable vendor reports.
- **AI governance**: inventory of 5 fictional systems and a rule-based AI Act screening with documented steps (as amended by Reg. (EU) 2026/1744). Also covers obligations with application dates, literacy, AI incidents and change history.
- **Remediation workspace**: enforced transitions, closure only with accepted evidence plus an independent retest plus a different approver, board progress and a labelled what-if view.
- **Read-only FastAPI** (OpenAPI) with stateless calculators and a consistent error envelope.
- **Reports**:
  - V3 workbook (the original 29 V2 sheets plus a V3 Read Me, 21 V3 sheets and a V3 Reconciliation sheet; LibreOffice-recalculated);
  - SQLite database with 4 additional SQL queries reconciled with Python;
  - standalone interactive HTML; executive PDF; 9 Markdown reports; vendor reports; manifest with SHA-256.
- **Regulatory verification**: 71 anchored quotations checked against Official Journal texts retrieved from the Publications Office. The register now shows 93 references verified on official sources, 0 pending, 0 secondary-only, 18 ISO (licence required, not verified) and 2 internal. Also added: a source register, a regulatory change register (CHG-01…06) and verification dates.
- **Tests**: 95 → 243 automated tests (95 preserved V2 regression tests), plus 27 browser E2E checks (Playwright) with real screenshots.
- **Security**: threat model, security assessment, bandit (reviewed exceptions only), pip-audit, a repository secret scanner, upload hardening, XSS and CSV-injection guards, and security headers on the API.
- **Packaging**: pinned requirements plus a lockfile, Dockerfile (non-root, health check, per-session demo workspaces), GitHub Actions workflow, Makefile, `.env.example`, and the CLI `python -m regtech.v3 app|api|build|demo|reset|verify-audit|health`.
- **Documentation**: architecture and decisions, KNOWN_LIMITATIONS, test execution report, V2 vs V3 comparison, case study, and the interview and learning guide.

### Fixed during V3
- DORA-09-4C wording ("physical or logical") and CSSF labels (e.g. Circular 26/915), corrected after reading the official texts.
- The guided demo could not be loaded after a clean reset, because the reset's own audit event made the workspace look non-empty (found by browser E2E).
- The scenario simulator labelled unchanged default inputs as "hypothetical" (found by browser E2E).

### Unchanged
- Gate logic, residual-risk formula, appetite bands, remediation transitions and all V2 parameters in `config/methodology.yaml`. An empty V3 workspace reproduces the V2 headline KPIs exactly (tested).

## 2.0.0 — 2026-12-15

### Fixed (independent review findings)
- Compliance conclusions no longer average away outdated or missing evidence. DORA-09-4D and GDPR-32 (V1: Compliant) are now Partially compliant (EVIDENCE_CAP); ISO-A.8.24 (V1: Aligned) is now Unable to conclude (NO_ASSURANCE).

### Changed
- Requirement conclusions are formed by ordered gates: DESIGN_GAP → CRITICAL_CONTROL → NO_ASSURANCE → score baseline → EVIDENCE/TESTING/DEFICIENCY caps. New conclusion: "Unable to conclude".
- Controls carry four separate dimensions: maturity (0-5), operating basis, assessed effectiveness and evidence sufficiency, plus demonstrated, prudent and asserted scores. 15 key controls are designated.
- Headline residual risk uses the demonstrated basis (untested = 0). Prudent (V1) and asserted residuals are reported as sensitivities.
- Gap register adds control-exception gaps and links every gap to controls.

### Added
- Sensitivity analysis (credit sweep) and testing priorities for untested controls.
- Remediation tracker with an enforced workflow (independent retest, closure evidence, approval); shipped with no progress claimed.
- Third-party tiering and assurance, technology due diligence, RFI question bank, RFP evaluation matrix (synthetic bidders).
- Generated policies: information security, access control, incident response, AI governance, awareness programme.
- SQLite database and 11 standalone SQL queries, incl. reconciliation checks.
- Formula-driven Excel working papers with a reconciliation sheet; LibreOffice recalculation check.
- Reference-verification register (per requirement) and legal-interpretation register.
- V1 re-implementation and V1 vs V2 comparison, verified against the published V1 outputs.
- Executive report, two-page case study, demo script, interview guide, CI workflow.
- Tests: 46 → 95.

## 1.0.0 — 2026-12-14
- Initial release: regulatory requirements database (113), mapping engine, ICT risk engine, Excel/HTML/CSV/JSON outputs, 46 tests.
