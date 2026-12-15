# PROGRESS

Recovery rule: resume from the last commit on `main` (`git log --oneline`). Every phase ends with a commit.

| # | Phase | Status | Evidence |
|---|---|---|---|
| 0 | Baseline reproduction | DONE | 95/95 tests passed; `regtech run` OK; SQL reconciliation 9/9; LibreOffice recalc ALL CHECKS PASS; counts confirmed (113 req, 47 ctl, 20 risks, 29 sheets, 11 SQL, 34 actions/13 P1, 28 RFI, 5 policies). V2 preserved as git tag `v2.0.0-baseline`. |
| 1 | Regulatory verification | DONE | 9 OJ documents retrieved from the Publications Office Cellar; 65/65 anchored quotes found (71/71 after 6 supplementary AI Act anchors in phase 3) (`scripts/regulatory_verification_v3.py`); register now 93 verified official / 0 pending / 0 secondary / 18 licensed (ISO) / 2 internal. |
| 2 | Service layer | DONE | Workspace (SQLite, migrations, hash-chained audit), evidence store (validation, SHA-256), pydantic inputs, engine-backed recalculation; empty workspace reproduces V2 KPIs exactly; RA-008 vertical workflow verified (all blocks fire). |
| 3 | Domain modules | DONE | DORA (RTS 2024/1772 classification, RTS 2025/301 deadlines, RTO/RPO, testing, contracts, exit, concentration, illustrative RoI), scenario simulator (reconciles to engine for all 8 templates), vendor comparison (knock-out + critical floor before ranking), AI Act screening (5 systems, 1 high-risk), 18 executive KPIs with drill-down. |
| 4 | Streamlit app | DONE | 13 pages; Playwright smoke test: 0 exceptions on every page (cold load 3.3–4.4 s, headless Chromium, this container). |
| 6a | Report generation | DONE | `python -m regtech.v3 build`: 84 files; workbook 52 sheets, LibreOffice recalc 0 errors, V2 + V3 reconciliation ALL CHECKS PASS; SQL (11 V2 + 4 V3 queries) reconciles with Python. |
| 5 | API, tests, security, Docker/CI | DONE | FastAPI read-only API + calculators (OpenAPI, error envelope); pytest 243 passed (95 V2 + 148 V3), also passing in a clean venv from `requirements-lock.txt`; browser E2E 27/27 checks with 17 real screenshots; bandit 0 open issues (9 reviewed exceptions), pip-audit 0 known vulnerabilities, secret scan 0 findings; Docker image built and run (health: healthy; in-container build 84 files); CI workflow written (not run on GitHub: no push authorised). Fixed bugs found by E2E: demo could not load after a reset; simulator labelled unchanged inputs as hypothetical. |
| 6b | Docs, career package, release zips | DONE | Final verification run 2026-12-15: V2 validate/run PASS (SQL 9/9, Excel ALL CHECKS PASS); pytest 243 passed / 0 failed / 0 skipped / 0 errors; V3 build 84 files, Excel + SQL reconciliation PASS; E2E 27/27, 17 screenshots; bandit 0 open; pip-audit 0 vulnerable; secret scan 0 findings; Docker PASS (re-run via the ECR Public mirror of python:3.13-slim after Docker Hub HTTP 429). Deliverable PDFs in `docs/deliverables/`; `scripts/build_release.py release` builds `release/` (10 deliverables, 2 zips, SHA256SUMS). |

## Continuation instructions
1. `git log --oneline` — resume after the last commit.
2. venv: `/home/user/work/venv` (streamlit, fastapi, plotly, pandas, pydantic, reportlab, pip-audit, bandit installed).
3. Run app: `PYTHONPATH=src:app python -m regtech.v3 app`; build outputs: `PYTHONPATH=src:app python -m regtech.v3 build`.
4. Tests: `python -m pytest -q`; browser E2E: `PYTHON=/home/user/work/venv/bin/python tests/e2e/run_e2e.sh docs/screenshots`.
5. Docker daemon is not running by default in this container: start `dockerd &`, build with
   `docker build --secret id=pipca,src=/root/.ccr/ca-bundle.crt -t regtech-drci-v3:3.0.0 .` (the secret is only needed behind this sandbox's TLS proxy).
6. Release: `python scripts/build_release.py docs` (PDFs, commit them), then `python scripts/build_release.py release` on a clean tree.
7. Verification: `python scripts/run_verification.py --docker`; a single step can be re-run with `--only <step> --reason "…"` (recorded in the report).
8. Not done (outside this environment's authority): GitHub Actions run, hosting, Microsoft Excel, licensed ISO review.
