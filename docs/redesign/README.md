# DRCI redesign

Product owner: **Hamid Asadi**. The redesign is governed by [BRIEF.md](BRIEF.md).

## Status

| Phase | Content | Status |
|---|---|---|
| 1. Research and decisions | Checkpoint, before screenshots, research, requirements, two visual concepts, decision points | **Done.** Decisions D-01 to D-06 taken by the owner on 16 Dec 2026. |
| 2. Core experience | Role homes, record panel, executive view (R-01 to R-08, R-17, R-18) | **Done on branch `redesign/preview`.** Waiting for the owner's review on the preview app. R-01 is complete for 13 of 18 KPIs, and R-09 moves to phase 3. |
| 3. Breadth and QA | Search, export/import, remaining pages, accessibility, human check, final status (R-10 to R-16, R-19) | Not started |

No application code changed in Phase 1. The live app is untouched.

## Documents

| File | What it is |
|---|---|
| [BRIEF.md](BRIEF.md) | The approved brief and the owner's guardrails |
| [PRODUCT_PRINCIPLES.md](PRODUCT_PRINCIPLES.md) | The owner's product principles (draft for approval) |
| [PRODUCT_RESEARCH.md](PRODUCT_RESEARCH.md) | Five industry surveys, twelve category complaints checked against evidence, reference products |
| [REQUIREMENTS.md](REQUIREMENTS.md) | 19 requirements traced to the evidence, with acceptance criteria, tests and status; the five-minute test |
| [DECISIONS.md](DECISIONS.md) | Product decisions for the owner (with recommendations) and the implementation decision log |
| [ARCHITECTURE_DECISION.md](ARCHITECTURE_DECISION.md) | Streamlit capabilities and limits against the requirements, and the option to migrate |
| [concepts/](concepts/) | Concept A (Workbench) and concept B (Assurance brief), as HTML and PNG |
| [before/](before/) | Screenshots of every page before the redesign |

**Checkpoint:** branch `checkpoint/pre-redesign-2026-12-16` keeps `main` exactly as it was before the redesign started.
