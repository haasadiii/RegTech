# RegTech DRCI V3: Digital Risk & Compliance Intelligence

[![CI](https://github.com/haasadiii/RegTech/actions/workflows/ci.yml/badge.svg)](https://github.com/haasadiii/RegTech/actions/workflows/ci.yml)
[![Live app](https://img.shields.io/badge/live%20app-Streamlit-ff4b4b)](https://regtech-rgsfprpkryaxwvwgpazcbg.streamlit.app/)
[![Live dashboard](https://img.shields.io/badge/live%20demo-dashboard-0b4f8a)](https://haasadiii.github.io/RegTech/)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776ab)
![Tests](https://img.shields.io/badge/tests-243%20passing-success)
[![License: MIT](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)

**Evidence-gated GRC platform for a (fictional) Luxembourg fund manager: DORA · GDPR · EU AI Act · CSSF · NIST CSF 2.0 · ISO/IEC 27001**

**Author:** Hamid Asadi, University of Luxembourg (Digital Transformation, FinTech, Technology Risk, Digital Security and Compliance)

> **Independent, AI-assisted portfolio project.** It is not affiliated with, or endorsed by, any consulting firm, supervisor or standards body. All organisational data (Ardenne Crest Fund Management S.A., its systems, people, tests, evidence, incidents, vendors and AI systems) is **synthetic**. It is not a certified GRC product, not an audit engagement and not legal advice. See [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

**[▶ Use the live application](https://regtech-rgsfprpkryaxwvwgpazcbg.streamlit.app/)**. This is the full interactive platform, with every page and workflow, running on Streamlit Community Cloud. Each visitor gets a private, throw-away workspace. If the app has been idle, click "get this app back up" and wait about 30 seconds.

**[▶ Open the static dashboard](https://haasadiii.github.io/RegTech/)** to see the assessment of record instantly, with nothing to install.

![Today: the executive brief](docs/screenshots/17_today_executive.png)

## In 90 seconds
- **The problem.** Compliance dashboards average scores, so an expired evidence item, an untested control or a failed key control disappears into a "mostly green" number.
- **The answer.** Conclusions are formed by **ordered gates**:
  - a design gap, a failed key control or no assurance decides first;
  - averages come last and can only be capped.
- **Control states.** Controls have five explicit states. A policy document can never make a control "Effective"; only a current test plus sufficient evidence can.
- **Interactive workflows.** Record a synthetic control test, then have it independently reviewed and watch conclusions, risks and KPIs recalculate. Remediation closes only with accepted evidence, an independent retest and a separate approver. Every change goes into a **hash-chained audit log**.
- **Domain modules:**
  - DORA incident classification (RTS 2024/1772) and deadlines (RTS 2025/301);
  - RTO/RPO, concentration and exit analysis;
  - a scenario simulator (labelled hypothetical);
  - vendor comparison with disqualification rules;
  - EU AI Act screening with documented reasoning.

## Try it (5 minutes)

```bash
pip install -r requirements-lock.txt
PYTHONPATH=src:app python -m regtech.v3 app          # http://localhost:8501
```

For Windows PowerShell, after installing dependencies:

```powershell
$env:PYTHONPATH = "src;app"
python -m regtech.v3 app
```

or with Docker:

```bash
docker build -t regtech-drci-v3:3.0.0 .
docker run --rm -p 8501:8501 regtech-drci-v3:3.0.0
```

Then start on **Today**, which opens as Executive Management:
1. **Today** → click a priority to open its record: why it fails, the evidence, the calculation and the next action.
2. Switch *Viewing as* to **Compliance Officer** for the full work queue.
3. **Dashboard** → click *View records* on any KPI.
4. **Assurance → Risks & scenarios** → *Scenario simulator* → Ransomware.
5. **Act → Audit trail** → *Settings* → role *Administrator* → *Load demo workflow*.
6. **Act → Remediation** → RA-008 closed through the full workflow.

The guided demo and the project background are under **More → About this project**.

## Screenshots (real captures of the running application)

| | |
|---|---|
| ![Today](docs/screenshots/17_today_executive.png) Today: executive brief with evidence chains | ![Record](docs/screenshots/18_record_panel.png) Record panel: why, evidence, calculation, next action |
| ![Queue](docs/screenshots/19_today_compliance.png) Today: Compliance Officer work queue | ![Simulator](docs/screenshots/04_scenario_simulator.png) Scenario simulator (hypothetical) |
| ![Controls](docs/screenshots/09_controls.png) Control workspace | ![Remediation](docs/screenshots/07_remediation.png) Remediation (RA-008 closed) |
| ![DORA](docs/screenshots/10_dora.png) DORA resilience | ![Dark](docs/screenshots/15_dashboard_dark.png) Dark theme |

More are in [`docs/screenshots/`](docs/screenshots/), produced by the browser E2E run (`tests/e2e/`).

## Results at the assessment of record (synthetic, 14 Dec 2026)

| Indicator | Value |
|---|---|
| Legal & supervisory requirements met (after evidence gates) | 38.2 % |
| Requirements unable to conclude / gate-limited | 8 / 26 |
| Key controls failed | 3 of 15 |
| Controls Effective (tested + sufficient evidence) | 23 of 47 |
| Risks above appetite (demonstrated basis) | 10 of 20 (7 if assertions were proven) |
| Remediation actions (P1) | 34 (13) |
| References verified on official sources | 93 of 113 (18 ISO not verified: licence; 2 internal) |

## Architecture

```mermaid
flowchart LR
  Y[YAML datasets + methodology.yaml] --> S[V3 service layer<br/>validation · workflows · SoD]
  W[(SQLite workspace<br/>hash-chained audit)] <--> S
  E[[Evidence store<br/>SHA-256]] <--> S
  S -->|approved overrides on a copy| G[V2 engine<br/>gates · risk · remediation · TPRM]
  G --> D[Domain modules<br/>DORA · scenarios · vendors · AI Act · KPIs]
  D --> UI[Streamlit app]
  D --> API[FastAPI read-only]
  G --> O[Excel · SQL · HTML · PDF]
```

Details and decision records are in [docs/architecture.md](docs/architecture.md).

## Commands

| Command | Purpose |
|---|---|
| `python -m regtech.v3 app` / `api` | Start the application / the read-only API (OpenAPI) |
| `python -m regtech.v3 build` | Generate the workbook, SQLite + SQL reconciliation, HTML, PDF and reports, with a SHA-256 manifest |
| `python -m regtech.v3 demo` / `reset` / `verify-audit` | Guided demo data / clean reset / audit-chain verification |
| `python -m pytest -q` | Test suite (V2 regression + V3) |
| `tests/e2e/run_e2e.sh` | Browser end-to-end workflows and screenshots |
| `python scripts/run_verification.py --docker` | Run every check and regenerate the Test Execution Report |
| `python -m regtech run` | Original V2 pipeline (preserved) |

Installation, Docker, CI, hosting options and reset are covered in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Documentation

| Document | Content |
|---|---|
| [Test Execution Report](docs/RegTech_V3_Test_Execution_Report.md) | Passed, failed, skipped and blocked results; reconciliations; E2E; performance; environment |
| [Security Assessment](docs/RegTech_V3_Security_Assessment.md) · [Threat model](docs/threat_model.md) | Checks performed, findings, open limitations |
| [V2 vs V3 comparison](docs/RegTech_V2_vs_V3_Comparison.md) | What changed, what was preserved |
| [Portfolio case study (PDF)](docs/deliverables/RegTech_V3_Portfolio_Case_Study.pdf) · [Executive report (PDF)](docs/deliverables/RegTech_V3_Executive_Report.pdf) | Project scope, methodology and synthetic results |
| [Offline dashboard (HTML)](docs/sample/RegTech_V3_Interactive_Dashboard.html) · [Assessment (XLSX)](docs/sample/RegTech_V3_Assessment.xlsx) | Download and open locally; synthetic demonstration outputs |
| [Methodology (V2)](docs/methodology.md) · [Regulatory sources](docs/regulatory_sources.md) | Gates, scores, formulas; verification approach |
| [CHANGELOG](CHANGELOG.md) · [KNOWN_LIMITATIONS](KNOWN_LIMITATIONS.md) · [Implementation plan and progress](docs/history/) | Project records |

## Repository layout

```
app/                 Streamlit UI (presentation only)
src/regtech/         V2 engine (business logic, unchanged) + verification overlay
src/regtech/v3/      settings · schemas · workspace · evidence_store · service · dora · scenarios ·
                     vendors · ai_governance · platform · reports · api · CLI
config/              methodology.yaml (all scoring parameters)
data/                regulatory registers; synthetic entity data; data/synthetic/v3 (incidents, AI, resilience, samples)
sql/ , sql/v3/       11 + 4 standalone SQLite queries
tests/ , tests/v3/   V2 regression suite + V3 suites; tests/e2e browser workflows
docs/                architecture, threat model, reports, guides, screenshots, deliverables (PDF)
scripts/             regulatory verification, verification runner, release builder, secret scan
```

## Regulatory basis

DORA (Reg. (EU) 2022/2554) and its RTS/ITS · GDPR (Reg. (EU) 2016/679) · EU AI Act (Reg. (EU) 2024/1689, as amended by Reg. (EU) 2026/1744) · CSSF circulars · NIST CSF 2.0 · ISO/IEC 27001:2022 (clause numbers and the author's labels only; no ISO text is reproduced). Verification details, with URLs, document identifiers and dates, are in the Regulatory intelligence page and in `data/regulatory/`.

## Licence

The code is MIT licensed. Regulatory texts belong to their publishers. All data is synthetic. AI assistance was used in development under the author’s direction.
