# Decision log

Product owner: Hamid Asadi

There are two kinds of decision in this log:
- **Product decisions.** These are material choices about product, visual identity, architecture, methodology and release. Each one is presented with options, trade-offs and a recommendation, and **only the product owner decides**. The owner's choice and reason are written in below.
- **Implementation decisions.** These are minor and reversible. They were made during the work and are recorded so they can be reviewed.

## Product decisions

All six were decided by the product owner on 16 December 2026.

### D-01: Visual concept

Both concepts show the same screen (the Compliance Officer's work) with the same real synthetic records from the engine, so that only the design differs.

| | Concept A: Workbench | Concept B: Assurance brief |
|---|---|---|
| Image | [concept_a_workbench.png](concepts/concept_a_workbench.png) | [concept_b_brief.png](concepts/concept_b_brief.png) |
| Idea | An operator's inbox. A dense list on the left, the full record on the right. | A memo that opens with a one-sentence statement of the position, then ranked priorities. |
| Signature element | The record pane: why it is failing, what it affects, the evidence, the calculation and the next action, all on one screen. | The **evidence chain**: requirement → control → test → evidence → action, each link with its own status. The weak link is visible at a glance (for example, CTL-TPR-05 fails because it was never tested and its evidence is missing). |
| Identity | An evolution of today's navy rail and IBM Plex Sans. | A new direction: no sidebar, top navigation, Geist, and a Luxembourg-blue accent. |
| Best for | Practitioners (Risk Analyst, Control Owner, Compliance Officer) working through many items. | First impressions and the executive view. A hiring manager understands it in seconds. |
| Streamlit fit | Very good. List plus a right-side `st.dialog` sheet. | Good. The chain is static HTML generated from engine data; top navigation is supported (`st.navigation(position="top")`). |
| Risk | Can look like "another admin tool" if it is not executed carefully. | More visual work; the top navigation collapses sections into menus. |

**Recommendation:** **B** as the product identity and for the home ("Today") and executive views. The record content model from A (why, affects, evidence, calculation, next action) is needed in both concepts anyway, and would appear in B's right-side record sheet. B has the more distinctive and memorable idea, and it is the one that best shows "proof" in five minutes.

Owner's choice: **recommendation accepted** (16 Dec 2026). Reason, in the owner's words (translated from Persian): "I want every part of it to be excellent; the recommended options are approved."

### D-02: Typeface

| Option | Notes |
|---|---|
| IBM Plex Sans (today) | Designed for IBM's interfaces. Has tabular figures and suits finance. Already self-hosted. |
| Geist | Vercel's open-source face: modern and compact. Pairs with concept B. |

Both are under the SIL Open Font License and are self-hosted (no calls to external font services). Inter was not considered because it is the default face of many generated dashboards.

**Recommendation:** follow D-01: Plex with A, Geist with B.

Owner's choice: **recommendation accepted** (16 Dec 2026). Reason, in the owner's words (translated from Persian): "I want every part of it to be excellent; the recommended options are approved."

### D-03: Architecture

Keep Streamlit, or move to React/Next.js on the existing FastAPI. The full assessment is in [ARCHITECTURE_DECISION.md](ARCHITECTURE_DECISION.md).

**Recommendation:** keep Streamlit. No requirement is blocked; the two partial limits (no permanent split pane, no full command palette) are documented.

Owner's choice: **recommendation accepted** (16 Dec 2026). Reason, in the owner's words (translated from Persian): "I want every part of it to be excellent; the recommended options are approved."

### D-04: Landing view and default role

| Option | Trade-off |
|---|---|
| a. Executive "Today" brief by default, role switcher visible | Fastest for a visitor who has five minutes; practitioner views are one click away. |
| b. Role picker on first visit | Explains the five roles but adds a step before any content. |
| c. Compliance Officer by default | Shows the deepest workflow first, but is harder for a non-specialist. |

**Recommendation:** a.

Owner's choice: **recommendation accepted** (16 Dec 2026). Reason, in the owner's words (translated from Persian): "I want every part of it to be excellent; the recommended options are approved."

### D-05: Preview before release (guardrail: production stays unchanged)

| Option | Trade-off |
|---|---|
| a. A second Streamlit Community Cloud app built from branch `redesign/preview` | A real, shareable preview link. The owner creates it once (New app → choose the branch), in about three minutes. |
| b. Screenshots and a local run only | No setup, but nobody can click through it. |

**Recommendation:** a. The live app keeps running from `main` and does not change until the owner merges.

**Outcome (16 Dec 2026):** the owner reviewed the phase 2 screenshots and merged PR #5 directly, without creating the preview app. Merging was the owner's release approval. The live app was checked after release: it renders and CI passed.

Owner's choice: **recommendation accepted** (16 Dec 2026). Reason, in the owner's words (translated from Persian): "I want every part of it to be excellent; the recommended options are approved."

### D-06: Wording of evidence confidence (methodology)

The guardrail allows only labels derived from existing states, with no new numbers. The proposal maps the engine's own states one to one, and the engine's exact term stays visible in the record panel:

| Engine state | Proposed plain label |
|---|---|
| Control tested (operating basis "Demonstrated") and evidence "Sufficient" | Demonstrated: tested, evidence current |
| Control tested, evidence "Insufficient — outdated" or "Insufficient — missing" | Evidence gap: tested, but evidence is out of date or missing |
| Operating basis "Not tested" | Not demonstrated: not tested in its validity window |
| Requirement gate NO_ASSURANCE | Cannot conclude: no mapped control has been demonstrated |
| Requirement gate EVIDENCE_CAP | Capped by evidence: required evidence is outdated or missing, so at most Partially met |
| Requirement gate CRITICAL_CONTROL | Overridden: a failed key control sets this to Not met |

| Option | Trade-off |
|---|---|
| a. Plain labels as above, with the engine term in the detail (recommended) | Readable for executives and hiring managers; auditors still see the precise term. |
| b. Engine terms only | No translation risk, but more jargon. |

Owner's choice: **recommendation accepted** (16 Dec 2026). Reason, in the owner's words (translated from Persian): "I want every part of it to be excellent; the recommended options are approved."

## Implementation decisions (made during Phase 1, reversible)

| ID | Date | Decision | Why |
|---|---|---|---|
| I-01 | 2026-12-16 | The working checkpoint is the branch `checkpoint/pre-redesign-2026-12-16` (= `main` at d4eaf02). The tag exists locally only. | This session's network proxy refused pushing a tag. A branch preserves the same commit, and the owner can create a tag or release from it on GitHub. |
| I-02 | 2026-12-16 | All redesign documents live in `docs/redesign/`. | Keeps the redesign record in one place, separate from the V3 release documents. |
| I-03 | 2026-12-16 | Gartner content (Peer Insights, research) was not used. | It needs a sign-in, and Gartner restricts the use of its content as input to generative AI. See PRODUCT_RESEARCH.md §1. |
| I-04 | 2026-12-16 | The concepts are static HTML mockups filled with real synthetic engine output, rendered to PNG. | The owner can judge the design on true content. These are design documents, not application code. |
| I-05 | 2026-12-16 | The Geist font files (OFL) are stored only under `docs/redesign/concepts/fonts`. | Concept B needs them to render. They move into `app/static` only if D-02 selects Geist. |
| I-06 | 2026-12-16 | Before screenshots of all 13 pages (light, plus dark and mobile for two pages) are stored in `docs/redesign/before/`. | They are the baseline for the after comparison and for the R-09 click counts. |
| I-07 | 2026-12-16 | The role queues, ordering rule, confidence mapping and record views live in `src/regtech/v3/workqueue.py`, a pure-Python module with no Streamlit code. | It can be unit-tested against the engine (37 tests) and reused by the API later. It reads engine output only; the engine is unchanged. |
| I-08 | 2026-12-16 | The sidebar was replaced by a context bar above every page: perspective, search, a Settings menu (global filters and demo identity) and the assessment date. | Concept B has top navigation and no sidebar. The demo identity keeps its label "demonstration feature, not a security boundary". |
| I-09 | 2026-12-16 | "Perspective" (what the Today page shows) is kept separate from the demo workflow role (which forms are enabled). | Changing the view must never change what a user is allowed to do; neither is a login. |
| I-10 | 2026-12-16 | The record panel is a right-side `st.dialog`. List pages also show an inline "Evidence behind this record" block when a row is selected. | The panel is one click from any list. The inline block puts evidence within two clicks of every KPI without hiding the existing workflow forms under a modal. |
| I-11 | 2026-12-16 | Open DORA major incidents rank as "regulatory deadlines" using the deadlines the app already computes (RTS (EU) 2025/301). A past deadline is shown as "computed deadlines passed", never as "late". | The tool does not track submissions, so it cannot know whether a report is late. |
| I-12 | 2026-12-16 | IBM Plex Sans was removed from the app (D-02 chose Geist); its files now live only with concept A in `docs/redesign/concepts/fonts`. The logo was rebuilt in Geist (`scripts/build_logo.py`). | No unused font files ship with the app; concept A still renders. |
