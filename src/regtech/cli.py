"""Command-line interface (V2).

regtech run            full pipeline -> outputs/ (CSV, JSON, Excel, HTML, SQLite, SQL results,
                       policies, executive report, V1 vs V2 comparison, manifest)
regtech validate       data-integrity checks only
regtech summary        console summary
regtech requirements   [--framework DORA] [--status not_met|partial|met|unable|na]
regtech risk R-07      one risk with its calculation trace
regtech sql            (re)build the SQLite DB and run sql/*.sql
regtech verify-excel   recalculate the workbook with LibreOffice and reconcile
regtech remediation    list remediation actions
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import PROJECT_NAME, __version__
from .engine import ValidationFailed, run_assessment
from .html_report import write_html
from .loaders import load_dataset
from .reporting import write_csvs, write_excel, write_json, write_manifest
from .validation import has_errors, validate


def _default_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "config" / "methodology.yaml").exists():
            return parent
    return Path.cwd()


def cmd_validate(args) -> int:
    ds = load_dataset(args.root, args.config)
    issues = validate(ds)
    for i in issues:
        print(f"[{i.level}] {i.code}: {i.message}")
    n_err = sum(i.level == "ERROR" for i in issues)
    print(
        f"{len(ds.requirements)} requirements, {len(ds.controls)} controls, {len(ds.evidence)} evidence items, "
        f"{len(ds.risks)} risks checked: {n_err} errors, {len(issues) - n_err} warnings."
    )
    return 1 if has_errors(issues) else 0


def _print_summary(res) -> None:
    k = res.kpis()
    print(
        f"\n{PROJECT_NAME} v{__version__} — {res.dataset.company['entity']['legal_name']} — as of {res.dataset.as_of}"
    )
    print("SYNTHETIC DATA — no legal compliance, audit assurance or real control testing is claimed.")
    print("-" * 100)
    print(
        f"Requirements: {k['requirements_total']} ({k['requirements_applicable']} applicable) | met {k['requirements_met']} | "
        f"partial {k['requirements_partial']} | not met {k['requirements_not_met']} | unable {k['requirements_unable']} | "
        f"gate-limited {k['requirements_gate_limited']}"
    )
    print(
        f"Controls: {k['controls_effective']}/{k['controls_total']} effective | key failed {k['controls_key_failed']}/{k['controls_key']} | "
        f"not demonstrated {k['controls_not_demonstrated']} | evidence insufficient {k['controls_evidence_insufficient']}"
    )
    print(
        f"Risks ({k['residual_basis']} basis): above appetite {k['risks_above_appetite']} "
        f"(if assertions proven: {k['risks_above_appetite_if_asserted']}) | outside tolerance {k['risks_outside_tolerance']}"
    )
    print(
        f"Remediation: {k['remediation_actions']} actions (P1 {k['remediation_p1']}), gaps without action {k['gaps_without_action']}"
    )
    print("-" * 100)
    print(f"{'Framework':<10}{'Req':>5}{'Met':>6}{'Part':>6}{'Not':>6}{'Unable':>8}{'N/A':>6}{'Gated':>7}")
    for f in res.framework_summary:
        print(
            f"{f['Framework']:<10}{f['Requirements']:>5}{f['Met']:>6}{f['Partial']:>6}{f['Not met']:>6}"
            f"{f['Unable to conclude']:>8}{f['Not applicable']:>6}{f['Gate-limited']:>7}"
        )
    print("-" * 100)
    print(f"{'Risk':<6}{'Category':<22}{'Inh':>5}{'Res(D)':>8}{'Res(A)':>8}  Appetite status")
    for ra in res.risks:
        print(
            f"{ra.risk.id:<6}{ra.risk.category:<22}{ra.inherent_score:>5}{ra.residual_score:>8}"
            f"{ra.residual_by_basis['asserted']:>8}  {ra.appetite_status}"
        )


def cmd_run(args) -> int:
    from .comparison import comparison_markdown
    from .database import build_database, run_sql_files
    from .exec_report import executive_report
    from .excel_check import verify_workbook
    from .policies import render_policies

    try:
        res = run_assessment(args.root, args.config)
    except ValidationFailed as exc:
        for i in exc.issues:
            print(f"[{i.level}] {i.code}: {i.message}", file=sys.stderr)
        return 1
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    root = Path(args.root)
    files = write_csvs(res, out / "csv")
    files.append(write_json(res, out / "regtech_assessment.json"))
    xlsx = write_excel(res, out / "RegTech_DRCI_Assessment.xlsx")
    files.append(xlsx)
    files.append(write_html(res, out / "RegTech_DRCI_Report.html"))
    db = build_database(res, out / "regtech_drci.db")
    files.append(db)
    sql_results = run_sql_files(db, root / "sql", out / "sql_results")
    files += sorted((out / "sql_results").glob("*.csv"))
    files += render_policies(res.dataset, res.controls, root, out / "policies")
    (out / "executive_report.md").write_text(executive_report(res), encoding="utf-8")
    (out / "V1_vs_V2_comparison.md").write_text(comparison_markdown(res), encoding="utf-8")
    files += [out / "executive_report.md", out / "V1_vs_V2_comparison.md"]

    extra = {}
    recon = {r["check_name"]: r["result"] for r in sql_results.get("10_reconciliation_checks", [])}
    extra["sql_reconciliation"] = recon
    if not args.skip_excel_check:
        check = verify_workbook(xlsx)
        (out / "excel_verification.json").write_text(json.dumps(check, indent=2), encoding="utf-8")
        files.append(out / "excel_verification.json")
        extra["excel_verification"] = {k: check.get(k) for k in ("status", "overall", "error_count")}
    manifest = write_manifest(res, out, files, root, extra)
    _print_summary(res)
    print("-" * 100)
    print(f"SQL reconciliation: {sum(v == 'PASS' for v in recon.values())}/{len(recon)} PASS")
    if "excel_verification" in extra:
        ev = extra["excel_verification"]
        print(f"Excel working papers: {ev['status']} ({ev.get('overall')}, formula errors: {ev.get('error_count')})")
    print(f"\nWrote {len(files)} files + {manifest.name} to {out.resolve()}")
    failed = [k for k, v in recon.items() if v != "PASS"]
    return 1 if failed or extra.get("excel_verification", {}).get("status") == "fail" else 0


def cmd_summary(args) -> int:
    _print_summary(run_assessment(args.root, args.config))
    return 0


def cmd_requirements(args) -> int:
    res = run_assessment(args.root, args.config)
    for ra in res.requirements:
        if args.framework and ra.req.framework != args.framework:
            continue
        if args.status and ra.status_class != args.status:
            continue
        score = "  n/a" if ra.compliance_score is None else f"{ra.compliance_score:5.2f}"
        print(
            f"{ra.req.id:<16}{ra.req.framework:<10}{ra.req.ref:<30.30}{score}  {ra.compliance_status:<20} "
            f"{','.join(ra.gates):<26} {ra.req.title}"
        )
    return 0


def cmd_risk(args) -> int:
    res = run_assessment(args.root, args.config)
    for ra in res.risks:
        if ra.risk.id == args.risk_id:
            for k, v in ra.as_row().items():
                print(f"{k:<46}{v}")
            return 0
    print(f"Unknown risk {args.risk_id}", file=sys.stderr)
    return 1


def cmd_sql(args) -> int:
    from .database import build_database, run_sql_files

    res = run_assessment(args.root, args.config)
    out = Path(args.out)
    db = build_database(res, out / "regtech_drci.db")
    for name, rows in run_sql_files(db, Path(args.root) / "sql", out / "sql_results").items():
        print(f"\n== {name} ({len(rows)} rows)")
        for r in rows[:12]:
            print("  " + " | ".join(str(v) for v in r.values()))
    return 0


def cmd_verify_excel(args) -> int:
    from .excel_check import verify_workbook

    path = Path(args.workbook)
    r = verify_workbook(path)
    print(json.dumps({k: v for k, v in r.items() if k != "checks"}, indent=2))
    for c in r.get("checks", []):
        print(f"  {'PASS' if c['pass'] else 'FAIL'}  {c['check']}: workbook={c['workbook']} engine={c['engine']}")
    return 0 if r["status"] in ("pass", "skipped") else 1


def cmd_remediation(args) -> int:
    res = run_assessment(args.root, args.config)
    for a in res.actions:
        print(f"{a.id} {a.priority} {a.control_id:<11} due {a.due} {a.status:<10} {a.owner:<36} {a.priority_reason}")
    print(
        f"\n{len(res.actions)} actions; gaps covered {res.remediation_reconciliation['covered']}/{res.remediation_reconciliation['gaps']}"
    )
    return 0


def main(argv=None) -> int:
    root = _default_root()
    p = argparse.ArgumentParser(prog="regtech", description=PROJECT_NAME)
    p.add_argument("--root", type=Path, default=root, help="project root (default: auto-detected)")
    p.add_argument("--config", type=Path, default=None, help="methodology YAML (default: config/methodology.yaml)")
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="validate, assess and write all outputs")
    r.add_argument("--out", default=str(root / "outputs"))
    r.add_argument("--skip-excel-check", action="store_true", help="do not recalculate the workbook with LibreOffice")
    r.set_defaults(func=cmd_run)
    sub.add_parser("validate", help="run data-integrity checks only").set_defaults(func=cmd_validate)
    sub.add_parser("summary", help="print the assessment summary").set_defaults(func=cmd_summary)
    q = sub.add_parser("requirements", help="list requirement conclusions")
    q.add_argument("--framework")
    q.add_argument("--status", choices=["met", "partial", "not_met", "unable", "na"])
    q.set_defaults(func=cmd_requirements)
    k = sub.add_parser("risk", help="show the full assessment of one risk")
    k.add_argument("risk_id")
    k.set_defaults(func=cmd_risk)
    s = sub.add_parser("sql", help="build the SQLite database and run sql/*.sql")
    s.add_argument("--out", default=str(root / "outputs"))
    s.set_defaults(func=cmd_sql)
    v = sub.add_parser("verify-excel", help="recalculate and reconcile the Excel working papers")
    v.add_argument("workbook", nargs="?", default=str(root / "outputs" / "RegTech_DRCI_Assessment.xlsx"))
    v.set_defaults(func=cmd_verify_excel)
    sub.add_parser("remediation", help="list remediation actions").set_defaults(func=cmd_remediation)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
