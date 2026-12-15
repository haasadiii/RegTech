# Architecture and design decisions (V3)

## 1. Component view

```mermaid
flowchart LR
  subgraph Inputs
    Y[YAML datasets<br/>regulatory · controls · evidence<br/>risks · TPRM · V3 registers]
    M[config/methodology.yaml<br/>all scoring parameters]
  end
  subgraph Persistence
    W[(Workspace SQLite<br/>migrations · hash-chained audit)]
    E[[Evidence store<br/>SHA-256 · versions]]
  end
  S[V3 service layer<br/>pydantic validation · workflow rules · SoD]
  G[V2 assessment engine<br/>gates · risk · remediation · TPRM<br/>logic unchanged]
  D[Domain modules<br/>DORA · scenarios · vendors · AI Act · KPIs]
  UI[Streamlit UI<br/>13 pages]
  API[FastAPI<br/>read-only + calculators]
  O[Outputs<br/>Excel · SQLite + SQL · HTML · PDF · CSV]
  Y --> S
  W <--> S
  E <--> S
  S -->|deep-copied dataset + approved overrides| G
  M --> G
  G --> D
  S --> D
  D --> UI
  D --> API
  G --> O
  D --> O
```

The same diagram is rendered live on the application's Overview page (Graphviz), and a screenshot of it is in `docs/screenshots/00_architecture.png`.

## 2. Request flow: an approved control test changes a conclusion

1. An **Assessor** submits a test through `controls.py`. The input is validated as a `ControlTestInput` (pydantic: dates, ranges, sample ≤ population, exceptions ≤ sample, text cleaning). It is stored as a **Draft** and an audit event is chained.
2. A **Reviewer** with a different name approves it (`review_control_test`). The audit chain gets a new link.
3. `AssessmentService.snapshot()` sees a new workspace revision. It deep-copies the V2 dataset and applies **only approved** tests and **only accepted** evidence. It then calls the unchanged `engine.assess_dataset()`.
4. The engine runs its ordered gates (DESIGN_GAP → CRITICAL_CONTROL → NO_ASSURANCE → caps). These gates feed requirement conclusions, residual risk and remediation actions.
5. Domain modules and KPIs read that result. Every page and export shows the same snapshot, which is cached by revision.

Draft tests can be *previewed* through a labelled toggle. They never reach the headline results.

## 3. Module map

| Layer | Module | Responsibility |
|---|---|---|
| Engine (V2) | `src/regtech/{loaders,controls,mapping,risk,remediation,tprm,engine}.py` | Business logic. V3 does not fork it. |
| Configuration | `src/regtech/v3/settings.py` | Environment variables (`REGTECH_*`), bounded values, secure defaults (offline, JSON logs) |
| Logging | `logging_setup.py` | Structured JSON log lines |
| Validation | `schemas.py` | Typed inputs: closed vocabularies, date bounds, text cleaning, synthetic-confirmation flag |
| Persistence | `workspace.py` | SQLite workspace, numbered migrations, allow-listed generic reads, hash-chained audit log |
| Files | `evidence_store.py` | Upload validation, content-addressed storage, path containment, integrity verification |
| Service | `service.py` | Overrides → engine → results; control-test, evidence, risk, appetite and remediation workflows; clean reset |
| Domain | `dora.py`, `scenarios.py`, `vendors.py`, `ai_governance.py`, `platform.py` | DORA workspace, simulator, vendor comparison, AI Act screening, KPIs and drill-down |
| Output | `reports.py` | Workbook (+ LibreOffice recalculation check), SQLite + SQL reconciliation, interactive HTML, PDF and Markdown reports, manifest with SHA-256 |
| Interfaces | `app/` (Streamlit), `api.py` (FastAPI), `__main__.py` (CLI) | Presentation only; no business rules |

## 4. Architectural decisions

| # | Decision | Alternatives considered | Reason |
|---|---|---|---|
| AD-1 | **Keep the V2 engine as the single source of business logic** and wrap it | Rewrite as an ORM/web app | The V2 gates and formulas are already tested (95 tests) and reconciled with Excel and SQL. A rewrite would duplicate logic and risk silent divergence. |
| AD-2 | **Overrides on a deep copy**, not mutation of the YAML data | Write user inputs back into YAML | The assessment of record stays reproducible. An empty workspace reproduces the V2 KPIs exactly (tested), and a reset is one file deletion. |
| AD-3 | **SQLite** for the workspace | PostgreSQL | One user or one demo session, zero operations, a single portable file, the standard library driver. Concurrency needs are minimal; WAL mode is enabled. |
| AD-4 | **Streamlit** UI | React + API | Python-only, reuses the engine in-process, and fast to iterate. The trade-off is limited control over the DOM (tables are canvas-drawn, so E2E tests use the page's own filters and counts). |
| AD-5 | **FastAPI read-only API** | No API; full CRUD API | It is useful for integration (KPIs, register queries, stateless calculators) and gives a tested OpenAPI contract. Write operations were left out because there is no authentication, and adding them would create a false sense of security. |
| AD-6 | **Hash-chained audit log** | Plain log table | Tamper evidence at negligible cost. Limits are documented: there is no external anchoring. |
| AD-7 | **Hypothetical results never persist** | Store what-if runs | Keeps observed and hypothetical results apart, as the brief requires. Tests assert that the workspace revision does not change. |
| AD-8 | **Roles as a labelled demonstration** | Implement login | Real authentication needs identity management and secret handling that a public portfolio demo should not pretend to have. SoD rules still apply to the names entered. |
| AD-9 | **Offline by default** | Live regulatory feeds | Reproducibility and a safe public demo. Regulatory verification is a separate, documented script whose cached sources are recorded with hashes. |
| AD-10 | **LibreOffice headless** for formula recalculation | openpyxl values only | openpyxl does not calculate. LibreOffice is the available engine; Excel is not claimed. |

## 5. Data and trust boundaries

- **Inputs from users** (forms, uploads, API bodies) cross a trust boundary. They are validated by pydantic models and `validate_upload`, and are never interpolated into SQL. Values are bound with `?`, and generic reads use allow-listed tables plus a strict clause regex.
- **Outputs** escape user text for Markdown/HTML (`ui.esc`, `html.escape`). JSON embedded in HTML is `</`-safe. CSV cells starting with `= + - @` are neutralised.
- See `docs/threat_model.md` for the STRIDE analysis.
