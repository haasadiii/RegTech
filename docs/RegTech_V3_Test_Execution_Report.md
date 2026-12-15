# RegTech DRCI V3: Test Execution Report

Generated from `docs/verification/verification_results.json` by `scripts/run_verification.py` on **2026-12-15T10:54:47+00:00**. Every number below was produced by the commands executed in that run; nothing was entered by hand. Steps that could not run are reported as BLOCKED or NOT RUN, never as passed.

> Step `docker` was re-run on 2026-12-15T10:57:37+00:00 with `--only docker` and its result replaced in this report; the first attempt in the full run failed before building: Docker Hub answered HTTP 429 Too Many Requests for the python:3.13-slim manifest — outcome: FAIL (Docker Hub HTTP 429 again).

> Step `docker` was re-run on 2026-12-15T10:58:02+00:00 with `--only docker` and its result replaced in this report; both Docker Hub attempts failed before building (HTTP 429 Too Many Requests for python:3.13-slim); this run uses the same official image from the AWS ECR Public mirror.

## 1. Execution environment

| Item | Value |
|---|---|
| Context | Ephemeral Linux cloud container used for development (not a production host) |
| OS | Linux-6.18.44-fc-v1782-x86_64-with-glibc2.39 |
| CPU | Intel(R) Xeon(R) Processor @ 2.10GHz (4 logical CPUs) |
| Memory | 15.7 GiB |
| Python | 3.13.18 |
| LibreOffice | LibreOffice 24.2.7.2 420(Build:2) |
| Node.js | v22.23.5 |
| Browser (E2E) | Chromium 158.0.8127.88 (Playwright, headless) |
| Key packages | streamlit 1.68.0, fastapi 0.168.1, pydantic 2.14.4, pandas 3.1.2, plotly 7.2.0, openpyxl 3.1.5, reportlab 5.1.3, pytest 9.2.0 |

## 2. Summary

| Check | Result | Detail |
|---|---|---|
| V2 data validation (`regtech validate`) | PASS | 113 requirements, 47 controls, 58 evidence items, 20 risks checked: 0 errors, 0 warnings. |
| V2 full pipeline (`regtech run`) | PASS | SQL reconciliation: 9/9 PASS; Excel working papers: pass (ALL CHECKS PASS, formula errors: 0) |
| Automated tests (pytest) | PASS | 243 passed · 0 failed · 0 skipped · 0 errors · 44.56 s |
| V3 build (all outputs) | PASS | 84 files; Excel pass; SQL reconciliation pass |
| Browser E2E (Playwright) | PASS | 27/27 checks; 17 screenshots |
| Static analysis (bandit) | PASS | 0 open issues; 11 reviewed exceptions; 9180 LOC |
| Dependency audit (pip-audit) | PASS | 45 packages, 0 with known vulnerabilities |
| Secret scan | PASS | secret scan: 169 files scanned, 0 finding(s) |
| Docker build + run | PASS | health app=True api=True; HEALTHCHECK healthy; uid 10001; image 932 MB; base image public.ecr.aws/docker/library/python:3.13-slim |
| GitHub Actions CI | NOT RUN | Workflow file included; not executed because nothing was pushed (no authorisation to publish) |
| Microsoft Excel recalculation | NOT RUN | Excel not available; formulas recalculated with LibreOffice Calc instead |

## 3. Automated tests by file

| File | Tests | Passed | Failed | Skipped | Errors | Seconds |
|---|---|---|---|---|---|---|
| `tests/test_controls_and_mapping.py` | 14 | 14 | 0 | 0 | 0 | 0.62 |
| `tests/test_data_integrity.py` | 11 | 11 | 0 | 0 | 0 | 0.01 |
| `tests/test_reproducibility.py` | 2 | 2 | 0 | 0 | 0 | 3.64 |
| `tests/test_risk_engine.py` | 19 | 19 | 0 | 0 | 0 | 0.36 |
| `tests/test_v2_gates.py` | 23 | 23 | 0 | 0 | 0 | 1.38 |
| `tests/test_v2_modules.py` | 19 | 19 | 0 | 0 | 0 | 3.88 |
| `tests/test_v2_risk_sensitivity.py` | 7 | 7 | 0 | 0 | 0 | 0.12 |
| `tests/v3/test_v3_app.py` | 18 | 18 | 0 | 0 | 0 | 9.95 |
| `tests/v3/test_v3_baseline_and_service.py` | 17 | 17 | 0 | 0 | 0 | 5.39 |
| `tests/v3/test_v3_evidence_and_audit.py` | 33 | 33 | 0 | 0 | 0 | 1.68 |
| `tests/v3/test_v3_reports_api.py` | 20 | 20 | 0 | 0 | 0 | 9.06 |
| `tests/v3/test_v3_workflows.py` | 60 | 60 | 0 | 0 | 0 | 6.4 |
| **Total** | 243 | 243 | 0 | 0 | 0 | 44.56 |

Test files under `tests/` (outside `tests/v3/`) are the preserved V2 regression suite (95 tests at the V2 baseline). Blocked tests: none in this run. The LibreOffice recalculation test is skipped automatically on hosts without `soffice`.

## 4. Baseline reproduction (V2)

- Workbook sheets produced by `regtech run`: **29** (V2 baseline: 29).
- Standalone SQL files: **11** (V2 baseline: 11).
- LibreOffice recalculation: **pass**, reconciliation **ALL CHECKS PASS** (15/15 checks), formula errors 0.
- Headline KPIs from the V2 run manifest:

| KPI | Value |
|---|---|
| requirements_total | 113 |
| requirements_applicable | 111 |
| requirements_met | 44 |
| requirements_partial | 36 |
| requirements_not_met | 23 |
| requirements_unable | 8 |
| requirements_gate_limited | 26 |
| legal_met_pct | 38.2 |
| dora_met_pct | 40.0 |
| controls_total | 47 |
| controls_key | 15 |
| controls_key_failed | 3 |
| controls_effective | 27 |
| controls_not_demonstrated | 12 |
| controls_untested | 12 |
| controls_evidence_insufficient | 14 |
| controls_mean_maturity | 3.13 |
| risks_total | 20 |
| residual_basis | demonstrated |
| risks_inherent_by_rating | {'Critical': 4, 'High': 10, 'Moderate': 6} |
| risks_residual_by_rating | {'Moderate': 16, 'Low': 4} |
| risks_within_appetite | 10 |
| risks_outside_tolerance | 0 |
| risks_above_appetite | 10 |
| risks_above_appetite_if_asserted | 7 |
| risks_breach_due_to_untested | 3 |
| avg_inherent | 11.25 |
| avg_residual | 5.62 |
| avg_residual_asserted | 5.2 |
| remediation_actions | 34 |
| remediation_p1 | 13 |
| remediation_open | 34 |
| gaps_without_action | 0 |
| third_parties_tier1 | 4 |
| third_parties_high_concern | 2 |
| references_verified_official | 93 |
| references_pending | 0 |
| interpretations_unresolved | 6 |
| gaps_total | 118 |
| gaps_high | 32 |
| overlap_pairs | 223 |
| validation_errors | 0 |
| validation_warnings | 0 |

## 5. V3 output reconciliation

Excel (LibreOffice recalculated) versus the Python engine:

**Reconciliation**

| Check | Workbook | Engine | Result |
|---|---|---|---|
| Requirements in working paper | 113 | 113 | PASS |
| Met (Compliant/Aligned) | 44 | 44 | PASS |
| Partially met | 36 | 36 | PASS |
| Not met | 23 | 23 | PASS |
| Unable to conclude | 8 | 8 | PASS |
| Requirement rows matching engine | 113 | 113 | PASS |
| Control rows matching engine | 47 | 47 | PASS |
| Evidence rows matching engine | 58 | 58 | PASS |
| Risk rows matching engine | 20 | 20 | PASS |
| Key controls failed | 3 | 3 | PASS |
| Risks above appetite | 10 | 10 | PASS |
| Met conclusions with insufficient evidence (must be 0) | 0 | 0 | PASS |
| Met conclusions with a failed key control (must be 0) | 0 | 0 | PASS |
| Gaps not covered by a remediation action (must be 0) | 0 | 0 | PASS |
| RFP weights total | 1 | 1 | PASS |

**V3 Reconciliation**

| Check | Workbook | Engine | Result |
|---|---|---|---|
| Controls in V3 state 'Effective' | 23 | 23 | PASS |
| Key controls failed | 3 | 3 | PASS |
| Controls not tested | 12 | 12 | PASS |
| Major incidents (RTS 2024/1772 rule re-applied in-sheet) | 3 | 3 | PASS |
| AI systems classified high-risk | 1 | 1 | PASS |
| CIFs whose last exercise breached RTO or RPO | 2 | 2 | PASS |
| Largest CIF share of one provider (%) | 100 | 100 | PASS |
| Weighted score B1 (0-5) | 3.6 | 3.6 | PASS |
| Weighted score B2 (0-5) | 3.7 | 3.7 | PASS |
| Weighted score B3 (0-5) | 3.5 | 3.5 | PASS |
| Qualified bidders | 2 | 2 | PASS |

SQL (SQLite queries in `sql/` and `sql/v3/`) versus Python:

| Check | SQL | Python | Result |
|---|---|---|---|
| V2 reconciliation query (10_reconciliation_checks): all rows pass | True | True | PASS |
| Key controls failed | 3 | 3 | PASS |
| Controls in V3 state 'Effective' | 23 | 23 | PASS |
| Major incidents | 3 | 3 | PASS |
| AI systems high-risk | 1 | 1 | PASS |
| Qualified bidders | 2 | 2 | PASS |
| Evidence used and expired at assessment date | 13 | 13 | PASS |
| Requirements met (V2 table) | 44 | 44 | PASS |
| Risks above appetite (V2 table) | 10 | 10 | PASS |
| SQL files executed: V2 11 + V3 4 | 15 | 15 | PASS |

Audit chain after build: {'ok': True, 'events': 0, 'first_broken_seq': None, 'reason': '', 'head': '0000000000000000000000000000000000000000000000000000000000000000'}

Build step timings (ms): workbook 2152, excel_recalc 3134, database 222, sql 193, html 240, v2_html 5, report_pack 260, exec_pdf 247, csv 13

## 6. Browser end-to-end workflows

| Check | Result | Detail |
|---|---|---|
| W1 overview renders without exceptions | PASS |  |
| W1 overview states synthetic data and independence | PASS |  |
| W1 overview shows the guided demo | PASS |  |
| W1 architecture diagram renders | PASS |  |
| W2 dashboard renders without exceptions | PASS |  |
| W2 every KPI tile offers a drill-down | PASS | 18 drill-down buttons |
| W2 drill-down navigates to the underlying records | PASS | /regulatory |
| W3 simulator labels results HYPOTHETICAL | PASS |  |
| W3 simulator compares inherent / demonstrated / prudent / asserted | PASS |  |
| W3 simulator disclaims calibrated probabilities | PASS |  |
| W4 mismatched file content is rejected | PASS |  |
| W4 synthetic sample registers as Pending review | PASS |  |
| W5 audit chain verifies before demo | PASS |  |
| W5 demo workflow loads through the service rules | PASS |  |
| W5 audit chain still intact after the workflow | PASS |  |
| W5 remediation tracker shows exactly one closed action (RA-008) | PASS | 1 of 40 actions |
| W5 what-if view is labelled hypothetical | PASS |  |
| W6 control workspace offers the five explicit V3 states | PASS | Select all, Effective, Partially effective, Ineffective, Not tested, Insufficient evidence |
| W6 state filter narrows the control list | PASS | 11 of 47 controls |
| W7 dora renders with its key disclosure | PASS |  |
| W7 third_parties renders with its key disclosure | PASS |  |
| W7 ai renders with its key disclosure | PASS |  |
| W7 regulatory renders with its key disclosure | PASS |  |
| W7 reports renders with its key disclosure | PASS |  |
| W8 dark theme applies | PASS | rgb(17, 20, 24) |
| W8 narrow viewport renders | PASS |  |
| No uncaught browser errors | PASS |  |

Page load to idle (ms, first visit in the run): overview 2205, dashboard 2760, risk 2315, evidence 2172, audit 2307, remediation 2402, controls 2015, dora 2825, third_parties 2584, ai 2110, regulatory 2069, reports 2771

Screenshots (real captures from this run): `docs/screenshots/00_architecture.png`, `docs/screenshots/01_overview.png`, `docs/screenshots/02_dashboard.png`, `docs/screenshots/03_drilldown_regulatory.png`, `docs/screenshots/04_scenario_simulator.png`, `docs/screenshots/05_evidence_rejection.png`, `docs/screenshots/06_audit_trail.png`, `docs/screenshots/07_remediation.png`, `docs/screenshots/08_whatif.png`, `docs/screenshots/09_controls.png`, `docs/screenshots/10_dora.png`, `docs/screenshots/11_third_parties.png`, `docs/screenshots/12_ai_governance.png`, `docs/screenshots/13_regulatory.png`, `docs/screenshots/14_reports.png`, `docs/screenshots/15_dashboard_dark.png`, `docs/screenshots/16_overview_mobile.png`

## 7. Performance (indicative)

Single run on the development container; in-process TestClient (no network). Indicative only.

| Measure | Result |
|---|---|
| Platform cold start (load data + first engine run) | 0.48 s |
| Full engine recalculation (median of 5) | 0.111 s |
| 18 executive KPIs | 0.053 s |
| API GET /health | median 7.0 ms · p95 9.2 ms (n=20) |
| API GET /api/v1/kpis | median 64.4 ms · p95 71.0 ms (n=20) |
| API GET /api/v1/requirements?limit=50 | median 5.5 ms · p95 6.8 ms (n=20) |
| API POST /api/v1/scenarios/simulate | median 5.8 ms · p95 6.6 ms (n=20) |
| API POST /api/v1/dora/incidents/classify | median 4.9 ms · p95 6.8 ms (n=20) |

## 8. Not executed or blocked

- **GitHub Actions**: workflow included (`.github/workflows/ci.yml`), not executed on GitHub.
- **Microsoft Excel**: not available; LibreOffice Calc used. No Excel validation is claimed.
- **Cloud deployment**: none exists.
- **Docker**: PASS.
