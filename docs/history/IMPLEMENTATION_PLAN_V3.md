# RegTech V3 Professional: Implementation Plan

Author: Hamid Asadi (University of Luxembourg). Independent, AI-assisted portfolio project. Not affiliated with any consulting firm.

## Guiding decisions
1. **Do not rebuild.** The V2 engine (`src/regtech/{controls,mapping,risk,remediation,tprm}.py`) stays the single source of business logic. V3 adds layers around it.
2. **Overrides, not forks.** User inputs (control tests, evidence, risk reassessments, appetite) are stored in a SQLite *workspace* and applied to a deep copy of the V2 dataset before `engine.assess_dataset()` runs. Results are always the engine's own output.
3. **Evidence-gated conclusions are preserved.** Only reviewer-approved test results and accepted evidence feed the engine; drafts can be previewed as clearly labelled what-ifs.
4. **Hypothetical ≠ observed.** Scenario simulation and remediation what-ifs run on throw-away copies and are labelled as hypothetical in every view and export.
5. **Streamlit** for the UI (Python-only, reuses the engine in-process); **FastAPI** for a small, tested analytical API (OpenAPI docs) because the service layer makes it cheap and it enables integration tests.
6. **Roles are a demonstration feature, not a security boundary.** No authentication is implemented, and the UI and docs say so.

## Architecture
```
config/ data/ (V2 synthetic + V3 synthetic registers)        <- inputs (YAML)
src/regtech/            V2 engine (unchanged logic) + verification overlay
src/regtech/v3/
  settings.py           environment configuration (pydantic)
  logging_setup.py      structured JSON logging
  schemas.py            typed request/record models (pydantic) + validation
  workspace.py          SQLite workspace, migrations, hash-chained audit log
  evidence_store.py     safe file storage: allow-list, magic bytes, size, path traversal, SHA-256, versions
  service.py            AssessmentService: overrides -> engine -> results; workflows
  scenarios.py          scenario simulator (8 templates) on engine formulas
  dora.py               incident classification (RTS 2024/1772), deadlines (RTS 2025/301), RTO/RPO, RoI export
  vendors.py            vendor assessment with knock-out gates
  ai_governance.py      AI inventory + documented classification reasoning
  platform.py           facade for UI/API: executive KPIs with drill-down keys, framework posture
  demo.py               guided demonstration (replays workflows through the service rules)
  __main__.py           CLI: build, demo, reset, verify-audit, app, api, health
  reports.py            PDF/Markdown/Excel/HTML report generation
  api.py                FastAPI app
app/                    Streamlit UI (multi-page)
tests/                  V2 suite (95) + V3 suites
```

## Phases and priorities
| Phase | Scope | Priority | Status |
|---|---|---|---|
| 0 | Preserve V2 (git tag `v2.0.0-baseline`), reproduce tests/pipeline/Excel/SQL | P0 | Done |
| 1 | Regulatory verification against official texts | P0 | Done |
| 2 | Workspace, audit trail, evidence store, service layer | P0 | Done |
| 3 | Streamlit app: dashboard, regulatory, controls, evidence, remediation | P0/P1 | Done |
| 4 | Risk simulator, DORA, TPRM, AI governance | P1 | Done |
| 5 | Tests (unit, workflow, security, API, browser E2E) | P0 | Done |
| 6 | Reports, workbook, HTML, PDFs | P0 | Done |
| 7 | FastAPI, Docker, CI | P2 | Done (CI workflow written, not yet run on GitHub) |
| 8 | Documentation, career and learning package, release | P0 | Done |

Status at release 3.0.0: all phases are implemented and verified locally (see `docs/RegTech_V3_Test_Execution_Report.md`). Not done: the GitHub Actions workflow has not run on GitHub, and nothing is hosted (see `KNOWN_LIMITATIONS.md`).
