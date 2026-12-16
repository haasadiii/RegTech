# Redesign requirements and acceptance criteria

Product owner: Hamid Asadi · Phase 1 · 16 December 2026

Each requirement traces back to evidence in [PRODUCT_RESEARCH.md](PRODUCT_RESEARCH.md). The source IDs work like this:
- **F**: industry findings.
- **C**: category complaints.
- **N**: new findings from the research.
- **G**: the product owner's guardrails in [BRIEF.md](BRIEF.md).

Each requirement also carries a measurable acceptance criterion and a test method. The test method is either automated (pytest / Streamlit AppTest / Playwright) or human (a separate usability session, see R-16).

**Status values:** Planned · Implemented · Tested · Deferred · Out of scope. Statuses below were last updated at the end of phase 2 (16 December 2026). A requirement becomes **Tested** only when its acceptance test passes and the result is linked here. Nothing is marked as resolved without that evidence.

**Evidence status words used throughout.** The redesign reuses the engine's existing vocabulary and invents no new scores:
- **Control states:** Effective, Partially effective, Ineffective, Not tested, Insufficient evidence.
- **Operating basis:** Demonstrated, Not tested.
- **Evidence item status:** Available, Outdated, Missing.
- **Evidence sufficiency:** Sufficient, Insufficient — outdated, Insufficient — missing.
- **Requirement conclusions:** Met, Partially met, Not met, Unable to conclude, Not applicable.
- **Gates:** six gates are defined in `config/methodology.yaml`; three fire on the current data (CRITICAL_CONTROL, EVIDENCE_CAP, NO_ASSURANCE).
- **Residual-risk bases:** demonstrated, prudent, asserted.

## Requirements

| ID | Source | Requirement | Acceptance criterion | Test | Phase | Status |
|---|---|---|---|---|---|---|
| R-01 | C7, F1, G | **Evidence within two clicks.** Aggregate figures lead to their records, and records show their evidence. | From each of the 18 dashboard KPIs, the filtered supporting records open in ≤ 2 clicks. Each record shows its evidence items directly (ID, type, date, status, validity, location; SHA-256 and reviewer where the item was uploaded in V3) with no further navigation. | Playwright: counts clicks for all 18 KPIs; asserts the evidence block on the opened record. | 2 | **Tested for 13 of 18 KPIs.** All 18 open their records in one click; evidence appears with the second click on the five record pages (W9 in [E2E](../screenshots/e2e_results.json)). DORA, third-party and AI pages: phase 3 |
| R-02 | C12, F1 | **Explain every conclusion.** A record shows why it has its status, in plain language, from the engine's own trace. | The record panel lists the decision trace that the engine already produces (for example, CTL-IAM-03 shows the CRITICAL_CONTROL gate and the three requirements it sets to "not met"). Every number shown equals the engine output. | pytest: the panel's view-model is compared field by field with the engine result for 5 sample records. Playwright: the text is visible for CTL-IAM-03. | 2 | **Tested.** `tests/v3/test_workqueue.py` (record values equal the engine for 5 controls, a requirement and a risk); W0 in [E2E](../screenshots/e2e_results.json) |
| R-03 | G, C12 | **Confidence comes only from existing evidence states.** No invented percentages or scores. | The confidence label shown with a priority is a documented mapping from the status words above (see decision D-06). The mapping table is in the code and the docs, every input combination is covered, and no confidence label contains a number that the engine did not produce. | pytest: an exhaustive mapping test; a check that the label set contains no "%" values. | 2 | **Tested.** `tests/v3/test_workqueue.py`: every engine state and every gate is mapped; no label contains a number |
| R-04 | C6 | **Owner and next step on every work item.** | Every row in every "My work" queue shows an owner, a due date (or "no due date") and one next action. Items without an owner are labelled "Unassigned" and counted at the top of the queue. | Playwright + AppTest: no queue row lacks the owner field; the unassigned count equals a data query. | 2 | **Tested.** `tests/v3/test_workqueue.py`; W0 in [E2E](../screenshots/e2e_results.json). Incidents have no owner in the synthetic register and show as Unassigned |
| R-05 | C9, C2, C11 | **One "My work" home per role.** Five demo roles (Risk Analyst, Compliance Officer, Executive Management, Control Owner, Internal Auditor) are views over the same engine. | Each role home combines items from the relevant modules (for example, the Compliance Officer queue includes controls, evidence and remediation items). At 1440×900, no more than 7 work items appear above the fold. The Internal Auditor home renders no buttons that change data. Roles remain a labelled demo feature, not authentication. | Playwright: item count above the fold for each role. AppTest: no mutating widgets in the auditor view. Text check for the demo-role notice. | 2 | **Tested.** W10 in [E2E](../screenshots/e2e_results.json) (3–5 items above the fold); `tests/v3/test_redesign_app.py` (all perspectives render; auditor home has no mutating buttons) |
| R-06 | N1, F7, C5 | **Prioritise, don't flood.** | Queues are ordered by one documented rule (key-control failure, then regulatory deadline, then due date, then severity). The Executive view shows at most 5 priorities, and each one links to its records. Related items are grouped under one parent (for example, one failed control and its three requirements form one item). | pytest: deterministic ordering on fixed data. Playwright: ≤ 5 priorities in the executive view. | 2 | **Tested.** `tests/v3/test_workqueue.py`; W0 in [E2E](../screenshots/e2e_results.json) (5 priorities) |
| R-07 | C8, F5 | **Freshness is always visible.** | Every page shows the assessment date and workspace revision. Every evidence item shows its age and validity window. Outdated and missing items are marked with a word as well as a colour. | Playwright: date present on all 13+ pages. AppTest: age/validity on the evidence block. | 2 | **Tested.** `tests/v3/test_redesign_app.py` checks the assessment date on all 14 pages; evidence age and validity in the record panel |
| R-08 | C2, C3 | **Orientation in one minute.** | Each page opens with one sentence saying what it is for. A perspective switcher on every page states that perspectives are demo only (decision D-04 chose this over a first-visit picker). A guided five-minute path exists (see the five-minute test below). | Playwright: purpose line on each page. Human test: R-16. | 2 | **Implemented.** Purpose line on every page (tested); perspective switcher on every page, labelled as a demo (D-04 replaced the first-visit picker). Human check: R-16 |
| R-09 | C1, F4 | **Fewer clicks for common tasks.** | For the six tasks below, the click count after the redesign is lower than or equal to the baseline measured on the checkpoint branch, and none needs more than 4 clicks from the role home. | Playwright: the same scripted tasks run on the checkpoint branch and on the redesign. | 2–3 | Planned |
| R-10 | C1 | **Keyboard-friendly search and navigation.** | Global search can be focused with a keyboard shortcut where Streamlit supports one. Results are grouped by record type and open the record directly. Main navigation and the record panel can be used with the keyboard alone. | Playwright: a keyboard-only path from search to a record. Manual keyboard check. | 3 | Planned |
| R-11 | C4, C10 | **Export what you see.** | Every filtered table can be downloaded as CSV and Excel. The file names the filters applied and the assessment date, and its row count equals the table on screen. | Playwright: download, then compare row counts. | 3 | Planned |
| R-12 | C10, F6 | **Import synthetic records safely.** | Evidence metadata (and, if time allows, vendors) can be imported from CSV with validation. Rejected rows are listed with reasons, and every import is written to the audit trail. | pytest: valid, invalid and malicious CSV fixtures. | 3 | Planned (may be deferred) |
| R-13 | C4 | **Custom report builder.** | Not built. Flexible reporting is met through R-11 plus the existing Excel, HTML and PDF reports. A report builder would add breadth, which is the most frequent complaint about large GRC suites (C2, C3). | — | — | Out of scope |
| R-14 | C3 | **Transparent configuration.** | Methodology parameters stay in versioned YAML. A read-only "Methodology" view shows the active parameters and where each one is used. An admin editing interface is not built. | AppTest: the view renders the values from `config/methodology.yaml`. | 3 | Planned |
| R-15 | G | **Accessibility checks (automated).** | No serious or critical axe-core violations on the main pages. Visible keyboard focus. Text contrast ≥ 4.5:1. Status is never shown by colour alone. Passing these checks is **not** a claim of WCAG 2.2 AA compliance. | Playwright + axe-core, plus a manual keyboard pass. | 3 | Planned |
| R-16 | G | **Human usability check, kept separate from automated tests.** | 3–5 people who did not build the app (for example, fellow students) each try the five-minute test. Record task success, time and comments. Results are reported as observations from a small sample, not as proof. | Human session run by Hamid (protocol to be provided in Phase 3). | 3 | Planned (needs Hamid) |
| R-17 | G | **Tests never touch demonstration records.** | All tests that change data run against a temporary synthetic workspace. A checksum of the demo data and the default workspace is identical before and after the full test suite. | pytest: before and after checksums. | 2 | **Tested.** `tests/v3/test_redesign_app.py` runs the full demo workflow and proves the data, configuration and default workspace are byte-identical; E2E runs on a temporary workspace |
| R-18 | G | **Preview before release.** | The redesign is reviewed on a separate preview app built from a branch. The live app keeps running from `main`, unchanged, until the product owner approves the merge. | Manual: preview URL recorded in DECISIONS.md, approval recorded before merge. | 2 | **Approved and released without a preview app.** The owner reviewed the screenshots and merged PR #5 on 16 Dec 2026; the live app was checked after release (renders, CI green). The preview step stays the rule for phase 3 |
| R-19 | N2, F2 | **AI governance with proof.** | Each AI system shows the screening steps taken, the evidence behind each step, the owner and the date of the last review. Hypothetical or missing evidence is labelled as such. | AppTest: all 5 AI systems show the evidence block. | 3 | Planned |

## Common tasks for R-09

The baseline is measured on branch `checkpoint/pre-redesign-2026-12-16` at the start of Phase 2. Each task starts from the app's landing page with an empty workspace.

1. Find why CTL-IAM-03 is failing and which requirements it affects.
2. Open the evidence behind the "Evidence expired / ≤ 90 days" KPI.
3. See who owns remediation action RA-008 and what blocks its closure.
4. Review a draft control test (as a reviewer).
5. Check the concentration and contract status of vendor TP-01.
6. Export the filtered control list to Excel.

## The five-minute test

**Scenario.** A hiring manager in financial services opens the live link with no instructions. Within five minutes they should be able to answer five questions:

1. Which are the top three risks, and why?
2. Who owns each one?
3. What happens next for each?
4. How is one conclusion proven, that is, what evidence supports it?
5. Is this real data? (Answer: no, it is synthetic, and the app says so.)

**Automated part.** A Playwright script follows the shortest path to each answer and records the clicks and elapsed time. It passes if all five answers are reachable within 12 clicks in total. This proves that the path exists, not that a person will find it.

**Human part.** The same five questions are part of R-16.
