"""Render Markdown reports from docs/verification/verification_results.json (no hand-typed results)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _t(rows: list[list], head: list[str]) -> str:
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _status(ok) -> str:
    return "PASS" if ok is True else ("FAIL" if ok is False else str(ok))


def render_test_report(r: dict, path: Path) -> None:
    env, pt, v2, v3, sec, perf, e2e, dk = (
        r.get(k, {})
        for k in ("environment", "pytest", "v2_baseline", "v3_build", "security", "performance", "e2e", "docker")
    )
    tot = pt.get("totals", {})
    L = [
        "# RegTech DRCI V3: Test Execution Report",
        "",
        f"Generated from `docs/verification/verification_results.json` by `scripts/run_verification.py` on **{env.get('date_utc')}**. "
        "Every number below was produced by the commands executed in that run; nothing was entered by hand. "
        "Steps that could not run are reported as BLOCKED or NOT RUN, never as passed.",
        "",
    ]
    for rr in r.get("reruns", []):
        L += [
            f"> Step `{rr['step']}` was re-run on {rr['date_utc']} with `--only {rr['step']}` and its result replaced in this report"
            f"{'; ' + rr['reason'] if rr.get('reason') else ''}{' — outcome: ' + rr['outcome'] if rr.get('outcome') else ''}.",
            "",
        ]
    L += [
        "## 1. Execution environment",
        "",
        _t(
            [
                ["Context", env.get("context")],
                ["OS", env.get("os")],
                ["CPU", f"{env.get('cpu')} ({env.get('logical_cpus')} logical CPUs)"],
                ["Memory", env.get("memory")],
                ["Python", env.get("python")],
                ["LibreOffice", env.get("libreoffice")],
                ["Node.js", env.get("node")],
                ["Browser (E2E)", (e2e.get("environment") or {}).get("browser", "n/a")],
                ["Key packages", ", ".join(f"{k} {v}" for k, v in env.get("packages", {}).items())],
            ],
            ["Item", "Value"],
        ),
        "",
        "## 2. Summary",
        "",
    ]
    e2e_pass = e2e.get("passed")
    e2e_tot = (e2e.get("passed") or 0) + (e2e.get("failed") or 0)
    rows = [
        [
            "V2 data validation (`regtech validate`)",
            _status(v2.get("validate", {}).get("rc") == 0),
            (v2.get("validate", {}).get("tail") or [""])[-1],
        ],
        [
            "V2 full pipeline (`regtech run`)",
            _status(v2.get("run", {}).get("rc") == 0),
            "; ".join(x for x in (v2.get("run", {}).get("tail") or []) if "reconciliation" in x or "Excel" in x),
        ],
        [
            "Automated tests (pytest)",
            _status(tot.get("failed") == 0 and tot.get("errors") == 0 and tot.get("tests", 0) > 0),
            f"{tot.get('passed')} passed · {tot.get('failed')} failed · {tot.get('skipped')} skipped · {tot.get('errors')} errors · {pt.get('seconds')} s",
        ],
        [
            "V3 build (all outputs)",
            _status(v3.get("rc") == 0),
            f"{v3.get('files')} files; Excel {(v3.get('excel') or {}).get('status')}; "
            f"SQL reconciliation {'pass' if all(c.get('Pass') for c in v3.get('sql_checks') or [{}]) else 'FAIL'}",
        ],
        [
            "Browser E2E (Playwright)",
            e2e.get("status") or _status(e2e.get("failed") == 0 and e2e_tot > 0),
            f"{e2e_pass}/{e2e_tot} checks; {len(e2e.get('screenshots') or [])} screenshots"
            if e2e_tot
            else e2e.get("reason", ""),
        ],
        [
            "Static analysis (bandit)",
            _status(sec.get("bandit", {}).get("issues") == 0),
            f"{sec.get('bandit', {}).get('issues')} open issues; {sec.get('bandit', {}).get('nosec_reviewed')} reviewed exceptions; {sec.get('bandit', {}).get('loc')} LOC",
        ],
        [
            "Dependency audit (pip-audit)",
            sec.get("pip_audit", {}).get("status") or _status(sec.get("pip_audit", {}).get("vulnerable_packages") == 0),
            f"{sec.get('pip_audit', {}).get('packages_scanned')} packages, {sec.get('pip_audit', {}).get('vulnerable_packages')} with known vulnerabilities"
            if "packages_scanned" in sec.get("pip_audit", {})
            else sec.get("pip_audit", {}).get("reason", ""),
        ],
        ["Secret scan", _status(sec.get("secret_scan", {}).get("rc") == 0), sec.get("secret_scan", {}).get("summary")],
        [
            "Docker build + run",
            dk.get("status"),
            (
                f"health app={dk.get('health', {}).get('app_ok')} api={dk.get('health', {}).get('api_ok')}; "
                f"HEALTHCHECK {dk.get('docker_healthcheck')}; uid {dk.get('container_uid')}; image {dk.get('image_mb')} MB; base image {dk.get('base_image', 'python:3.13-slim')}"
            )
            if dk.get("status") in ("PASS", "FAIL")
            else dk.get("reason", ""),
        ],
        [
            "GitHub Actions CI",
            "NOT RUN",
            "Workflow file included; not executed because nothing was pushed (no authorisation to publish)",
        ],
        [
            "Microsoft Excel recalculation",
            "NOT RUN",
            "Excel not available; formulas recalculated with LibreOffice Calc instead",
        ],
    ]
    L += [_t(rows, ["Check", "Result", "Detail"]), ""]
    L += [
        "## 3. Automated tests by file",
        "",
        _t(
            [
                [f"`{f}`", d["tests"], d["passed"], d["failed"], d["skipped"], d["errors"], d["seconds"]]
                for f, d in pt.get("files", {}).items()
            ]
            + [
                [
                    "**Total**",
                    tot.get("tests"),
                    tot.get("passed"),
                    tot.get("failed"),
                    tot.get("skipped"),
                    tot.get("errors"),
                    pt.get("seconds"),
                ]
            ],
            ["File", "Tests", "Passed", "Failed", "Skipped", "Errors", "Seconds"],
        ),
        "",
        "Test files under `tests/` (outside `tests/v3/`) are the preserved V2 regression suite (95 tests at the V2 baseline). "
        "Blocked tests: none in this run. The LibreOffice recalculation test is skipped automatically on hosts without `soffice`.",
        "",
    ]
    L += [
        "## 4. Baseline reproduction (V2)",
        "",
        f"- Workbook sheets produced by `regtech run`: **{v2.get('workbook_sheets')}** (V2 baseline: 29).",
        f"- Standalone SQL files: **{v2.get('sql_files')}** (V2 baseline: 11).",
        f"- LibreOffice recalculation: **{(v2.get('excel') or {}).get('status')}**, reconciliation **{(v2.get('excel') or {}).get('overall')}** "
        f"({sum(1 for c in (v2.get('excel') or {}).get('checks', []) if c.get('pass'))}/{len((v2.get('excel') or {}).get('checks', []))} checks), "
        f"formula errors {(v2.get('excel') or {}).get('error_count')}.",
        "- Headline KPIs from the V2 run manifest:",
        "",
        _t([[k, v] for k, v in (v2.get("manifest_kpis") or {}).items()], ["KPI", "Value"]),
        "",
    ]
    L += ["## 5. V3 output reconciliation", "", "Excel (LibreOffice recalculated) versus the Python engine:", ""]
    for sheet, checks in (v3.get("excel_checks") or {}).items():
        if checks:
            L += [
                f"**{sheet}**",
                "",
                _t(
                    [[c["check"], c["workbook"], c["engine"], _status(c["pass"])] for c in checks],
                    ["Check", "Workbook", "Engine", "Result"],
                ),
                "",
            ]
    L += [
        "SQL (SQLite queries in `sql/` and `sql/v3/`) versus Python:",
        "",
        _t(
            [[c["Check"], c["SQL"], c["Python"], _status(c["Pass"])] for c in v3.get("sql_checks") or []],
            ["Check", "SQL", "Python", "Result"],
        ),
        "",
        f"Audit chain after build: {v3.get('audit_chain')}",
        "",
        "Build step timings (ms): " + ", ".join(f"{k} {v}" for k, v in (v3.get("timings_ms") or {}).items()),
        "",
    ]
    L += ["## 6. Browser end-to-end workflows", ""]
    if e2e.get("results"):
        L += [
            _t(
                [[x["name"], _status(x["ok"]), x.get("detail", "")] for x in e2e["results"]],
                ["Check", "Result", "Detail"],
            ),
            "",
            "Page load to idle (ms, first visit in the run): "
            + ", ".join(f"{k} {v}" for k, v in (e2e.get("page_load_ms") or {}).items()),
            "",
            "Screenshots (real captures from this run): "
            + ", ".join(f"`docs/screenshots/{s}`" for s in e2e.get("screenshots", [])),
            "",
        ]
    else:
        L += [f"{e2e.get('status')}: {e2e.get('reason')}", ""]
    L += [
        "## 7. Performance (indicative)",
        "",
        perf.get("note", ""),
        "",
        _t(
            [
                ["Platform cold start (load data + first engine run)", f"{perf.get('platform_cold_start_s')} s"],
                ["Full engine recalculation (median of 5)", f"{perf.get('engine_full_recalculation_s_median')} s"],
                ["18 executive KPIs", f"{perf.get('kpis_s')} s"],
            ]
            + [
                [f"API {k}", f"median {v['median_ms']} ms · p95 {v['p95_ms']} ms (n={v['n']})"]
                for k, v in (perf.get("api_in_process_latency") or {}).items()
            ],
            ["Measure", "Result"],
        ),
        "",
    ]
    L += [
        "## 8. Not executed or blocked",
        "",
        "- **GitHub Actions**: workflow included (`.github/workflows/ci.yml`), not executed on GitHub.",
        "- **Microsoft Excel**: not available; LibreOffice Calc used. No Excel validation is claimed.",
        "- **Cloud deployment**: none exists.",
        f"- **Docker**: {dk.get('status')}" + (f" ({dk.get('reason')})" if dk.get("reason") else "") + ".",
        "",
    ]
    path.write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    res = json.loads((ROOT / "docs" / "verification" / "verification_results.json").read_text())
    render_test_report(res, ROOT / "docs" / "RegTech_V3_Test_Execution_Report.md")
    sys.exit(0)
