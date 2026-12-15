"""Execute every verification step for real and record the evidence.

    python scripts/run_verification.py [--docker] [--skip-e2e]

Writes docs/verification/verification_results.json (raw evidence) and renders
docs/RegTech_V3_Test_Execution_Report.md from it. Nothing in the report is typed by hand:
counts, timings and outcomes come from the commands executed here. A step that cannot run
(e.g. no Docker daemon, no LibreOffice, no Node/Playwright) is recorded as BLOCKED with the reason.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shutil
import statistics
import subprocess  # nosec B404
import sys
import tempfile
import time
import xml.etree.ElementTree as ET  # nosec B405 - parses the junit XML written by our own pytest run
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "verification"
PY = sys.executable
ENV = dict(os.environ, PYTHONPATH=os.pathsep.join([str(ROOT / "src"), str(ROOT / "app")]))


def run(cmd: list[str], timeout: int = 1800, env: dict | None = None) -> dict:
    t0 = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=env or ENV, capture_output=True, text=True, timeout=timeout)  # nosec B603
        rc, out = p.returncode, (p.stdout + p.stderr)
    except FileNotFoundError as exc:
        rc, out = 127, str(exc)
    except subprocess.TimeoutExpired:
        rc, out = 124, "timeout"
    return {
        "cmd": " ".join(Path(c).name if i == 0 else c for i, c in enumerate(cmd)),
        "rc": rc,
        "seconds": round(time.perf_counter() - t0, 2),
        "tail": out.strip().splitlines()[-15:],
    }


def environment() -> dict:
    cpu = ""
    try:
        cpu = next(
            l.split(":", 1)[1].strip()
            for l in Path("/proc/cpuinfo").read_text().splitlines()
            if l.startswith("model name")
        )
    except Exception:  # noqa: BLE001
        cpu = platform.processor()
    mem = ""
    try:
        kb = int(re.search(r"MemTotal:\s+(\d+)", Path("/proc/meminfo").read_text()).group(1))
        mem = f"{kb / 1024 / 1024:.1f} GiB"
    except Exception:  # noqa: BLE001
        pass
    lo = run(["soffice", "--version"], 60)
    node = run(["node", "--version"], 30)
    pkgs = {}
    for name in ("streamlit", "fastapi", "pydantic", "pandas", "plotly", "openpyxl", "reportlab", "pytest"):
        try:
            from importlib.metadata import version

            pkgs[name] = version(name)
        except Exception:  # noqa: BLE001
            pkgs[name] = "not installed"
    return {
        "date_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "os": platform.platform(),
        "python": platform.python_version(),
        "cpu": cpu,
        "logical_cpus": os.cpu_count(),
        "memory": mem,
        "libreoffice": lo["tail"][0] if lo["rc"] == 0 and lo["tail"] else "not available",
        "node": node["tail"][0] if node["rc"] == 0 and node["tail"] else "not available",
        "packages": pkgs,
        "context": "Ephemeral Linux cloud container used for development (not a production host)",
    }


def pytest_step() -> dict:
    xml = Path(tempfile.mkdtemp()) / "junit.xml"
    r = run([PY, "-m", "pytest", "-q", f"--junitxml={xml}"], 1800)
    files: dict[str, dict] = {}
    tot = {"tests": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0}
    if xml.exists():
        for tc in ET.parse(xml).getroot().iter("testcase"):  # nosec B314 - our own file
            parts = tc.get("classname", "").split(".")
            idx = max((i for i, x in enumerate(parts) if x.startswith("test_")), default=len(parts) - 1)
            f = "/".join(parts[: idx + 1]) + ".py"
            d = files.setdefault(f, {"tests": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0, "seconds": 0.0})
            kind = "passed"
            if tc.find("failure") is not None:
                kind = "failed"
            elif tc.find("error") is not None:
                kind = "errors"
            elif tc.find("skipped") is not None:
                kind = "skipped"
            for k in (d, tot):
                k["tests"] += 1
                k[kind] += 1
            d["seconds"] = round(d["seconds"] + float(tc.get("time", 0)), 2)
    r.update({"totals": tot, "files": dict(sorted(files.items()))})
    return r


def v2_steps() -> dict:
    out = Path(tempfile.mkdtemp())
    steps = {
        "validate": run([PY, "-m", "regtech", "validate"], 300),
        "run": run([PY, "-m", "regtech", "run", "--out", str(out)], 900),
    }
    man = json.loads((out / "run_manifest.json").read_text()) if (out / "run_manifest.json").exists() else {}
    steps["manifest_kpis"] = man.get("kpis", {})
    import openpyxl

    wbp = next(out.glob("*.xlsx"), None)
    steps["workbook_sheets"] = len(openpyxl.load_workbook(wbp, read_only=True).sheetnames) if wbp else None
    steps["sql_files"] = len(list((ROOT / "sql").glob("*.sql")))
    steps["excel"] = (
        json.loads((out / "excel_verification.json").read_text()) if (out / "excel_verification.json").exists() else {}
    )
    shutil.rmtree(out, ignore_errors=True)
    return steps


def v3_build() -> dict:
    out = Path(tempfile.mkdtemp())
    r = run([PY, "-m", "regtech.v3", "build", "--out", str(out)], 1800)
    man = json.loads((out / "manifest.json").read_text()) if (out / "manifest.json").exists() else {}
    excel = (
        json.loads((out / "excel_verification.json").read_text()) if (out / "excel_verification.json").exists() else {}
    )
    sql = (
        json.loads((out / "sql_reconciliation.json").read_text()) if (out / "sql_reconciliation.json").exists() else []
    )
    r.update(
        {
            "files": len(man.get("files", {})),
            "timings_ms": man.get("timings_ms"),
            "excel": man.get("excel"),
            "excel_reconciliation": man.get("excel_reconciliation"),
            "excel_checks": {k: (excel.get(k) or {}).get("checks") for k in ("Reconciliation", "V3 Reconciliation")},
            "sql_checks": sql,
            "audit_chain": man.get("audit_chain"),
        }
    )
    shutil.rmtree(out, ignore_errors=True)
    return r


def security() -> dict:
    t0 = time.perf_counter()
    bp = subprocess.run(
        [PY, "-m", "bandit", "-q", "-r", "src", "app", "-c", "bandit.yaml", "-f", "json"],  # nosec B603
        cwd=ROOT,
        env=ENV,
        capture_output=True,
        text=True,
        timeout=600,
    )
    b = {"rc": bp.returncode, "seconds": round(time.perf_counter() - t0, 2)}
    try:
        bj = json.loads(bp.stdout)
    except ValueError:
        bj = {}
    totals = bj.get("metrics", {}).get("_totals", {})
    bandit = {
        "rc": b["rc"],
        "issues": len(bj.get("results", [])),
        "loc": totals.get("loc"),
        "nosec_reviewed": totals.get("skipped_tests"),
        "results": [
            {k: r.get(k) for k in ("filename", "test_id", "issue_severity", "line_number")}
            for r in bj.get("results", [])
        ],
    }
    pa = subprocess.run(
        [PY, "-m", "pip_audit", "-r", "requirements-lock.txt", "--progress-spinner", "off", "-f", "json"],  # nosec B603
        cwd=ROOT,
        env=ENV,
        capture_output=True,
        text=True,
        timeout=900,
    )
    try:
        pj = json.loads(pa.stdout)
        deps = pj.get("dependencies", [])
        vulns = [
            {"package": d["name"], "version": d["version"], "ids": [v["id"] for v in d.get("vulns", [])]}
            for d in deps
            if d.get("vulns")
        ]
        audit = {"rc": pa.returncode, "packages_scanned": len(deps), "vulnerable_packages": len(vulns), "vulns": vulns}
    except Exception:  # noqa: BLE001
        audit = {"rc": pa.returncode, "status": "BLOCKED", "reason": (pa.stderr or pa.stdout)[-400:]}
    ss = run([PY, "scripts/secret_scan.py"], 300)
    return {
        "bandit": bandit,
        "pip_audit": audit,
        "secret_scan": {"rc": ss["rc"], "summary": ss["tail"][-1] if ss["tail"] else ""},
    }


def performance() -> dict:
    sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app")]
    from fastapi.testclient import TestClient
    from regtech.v3 import api as api_mod
    from regtech.v3.platform import Platform
    from regtech.v3.settings import Settings

    d = Path(tempfile.mkdtemp())
    t0 = time.perf_counter()
    pf = Platform(Settings.from_env(workspace_db=d / "ws.db", evidence_dir=d / "ev"))
    pf.snapshot()
    cold = time.perf_counter() - t0
    warm = []
    for _ in range(5):  # hypothetical([]) rebuilds the dataset and re-runs the full engine (no cache)
        t = time.perf_counter()
        pf.svc.hypothetical([])
        warm.append(time.perf_counter() - t)
    t = time.perf_counter()
    pf.kpis()
    kpi = time.perf_counter() - t
    api_mod.platform = lambda: pf
    c = TestClient(api_mod.app)
    lat = {}
    for path, method, body in [
        ("/health", "get", None),
        ("/api/v1/kpis", "get", None),
        ("/api/v1/requirements?limit=50", "get", None),
        ("/api/v1/scenarios/simulate", "post", {"template": "Ransomware"}),
        ("/api/v1/dora/incidents/classify", "post", {"inputs": {"malicious_unauthorised_access": True}}),
    ]:
        xs = []
        for _ in range(20):
            t = time.perf_counter()
            resp = getattr(c, method)(path, json=body) if body else getattr(c, method)(path)
            xs.append((time.perf_counter() - t) * 1000)
            assert resp.status_code == 200, (path, resp.status_code)
        lat[f"{method.upper()} {path}"] = {
            "median_ms": round(statistics.median(xs), 1),
            "p95_ms": round(sorted(xs)[18], 1),
            "n": 20,
        }
    shutil.rmtree(d, ignore_errors=True)
    return {
        "platform_cold_start_s": round(cold, 2),
        "engine_full_recalculation_s_median": round(statistics.median(warm), 3),
        "kpis_s": round(kpi, 3),
        "api_in_process_latency": lat,
        "note": "Single run on the development container; in-process TestClient (no network). Indicative only.",
    }


def e2e(skip: bool) -> dict:
    if skip:
        return {"status": "SKIPPED", "reason": "--skip-e2e"}
    if not shutil.which("node"):
        return {"status": "BLOCKED", "reason": "Node.js/Playwright not available"}
    shots = ROOT / "docs" / "screenshots"
    shutil.rmtree(shots, ignore_errors=True)
    r = run(["bash", "tests/e2e/run_e2e.sh", str(shots)], 1800, dict(ENV, PYTHON=PY))
    res = json.loads((shots / "e2e_results.json").read_text()) if (shots / "e2e_results.json").exists() else {}
    r.update({k: res.get(k) for k in ("passed", "failed", "results", "page_load_ms", "environment")})
    r["screenshots"] = sorted(p.name for p in shots.glob("*.png"))
    return r


def docker(enabled: bool) -> dict:
    if not enabled:
        return {"status": "NOT RUN", "reason": "run with --docker"}
    if run(["docker", "info"], 60)["rc"] != 0:
        return {"status": "BLOCKED", "reason": "Docker daemon not available"}
    args = ["docker", "build", "-q", "-t", "regtech-drci-v3:3.0.0", "."]
    ca = Path("/root/.ccr/ca-bundle.crt")
    if ca.exists():  # only needed behind the development sandbox's TLS-intercepting proxy; never stored in the image
        args[2:2] = ["--secret", f"id=pipca,src={ca}"]
    base = os.environ.get("REGTECH_DOCKER_BASE", "")
    if base:  # official mirror of the same base image (e.g. AWS ECR Public) when Docker Hub rate-limits
        args[2:2] = ["--build-arg", f"BASE_IMAGE={base}"]
    b = run(args, 1800)
    if b["rc"] != 0:
        return {"status": "FAIL", "build": b, "base_image": base or "python:3.13-slim"}
    run(["docker", "rm", "-f", "rt_verify_app", "rt_verify_api"], 60)
    base_image = base or "python:3.13-slim"
    run(["docker", "run", "-d", "--name", "rt_verify_app", "-p", "18511:8501", "regtech-drci-v3:3.0.0"], 120)
    run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            "rt_verify_api",
            "-p",
            "18010:8000",
            "regtech-drci-v3:3.0.0",
            "api",
            "--host",
            "0.0.0.0",
        ],
        120,
    )
    import urllib.request

    health = {}
    for name, url in [("app", "http://127.0.0.1:18511/_stcore/health"), ("api", "http://127.0.0.1:18010/health")]:
        ok = False
        for _ in range(40):
            try:
                with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=3) as r:  # nosec B310 - local
                    ok = r.status == 200
                    health[name] = r.read(300).decode()
                    break
            except Exception:  # noqa: BLE001
                time.sleep(1)
        health[name + "_ok"] = ok
    time.sleep(25)
    hc = run(["docker", "inspect", "--format", "{{.State.Health.Status}}", "rt_verify_app"], 60)
    inb = run(
        [
            "docker",
            "exec",
            "rt_verify_app",
            "python",
            "-m",
            "regtech.v3",
            "build",
            "--out",
            "/tmp/b",
            "--no-excel-check",
        ],
        600,
    )
    user = run(["docker", "exec", "rt_verify_app", "id", "-u"], 60)
    size = run(["docker", "image", "inspect", "regtech-drci-v3:3.0.0", "--format", "{{.Size}}"], 60)
    run(["docker", "rm", "-f", "rt_verify_app", "rt_verify_api"], 60)
    return {
        "base_image": base_image,
        "status": "PASS" if health.get("app_ok") and health.get("api_ok") and inb["rc"] == 0 else "FAIL",
        "build_seconds": b["seconds"],
        "health": health,
        "docker_healthcheck": hc["tail"][-1] if hc["tail"] else "",
        "in_container_build": inb["tail"][-1] if inb["tail"] else "",
        "container_uid": user["tail"][-1] if user["tail"] else "",
        "image_mb": round(int(size["tail"][-1]) / 1e6) if size["rc"] == 0 and size["tail"] else None,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docker", action="store_true")
    ap.add_argument("--skip-e2e", action="store_true")
    ap.add_argument("--only", help="re-run one step (e.g. docker) and merge it into the existing results file")
    ap.add_argument("--reason", default="", help="why the step was re-run (recorded in the report)")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    res = {"environment": environment()}
    if a.only:
        res = json.loads((OUT / "verification_results.json").read_text(encoding="utf-8"))
        res.setdefault("reruns", []).append({"step": a.only, "date_utc": environment()["date_utc"], "reason": a.reason})
    for name, fn in [
        ("v2_baseline", v2_steps),
        ("pytest", pytest_step),
        ("v3_build", v3_build),
        ("security", security),
        ("performance", performance),
        ("e2e", lambda: e2e(a.skip_e2e)),
        ("docker", lambda: docker(a.docker)),
    ]:
        if a.only and name != a.only:
            continue
        print(f"== {name}", flush=True)
        try:
            res[name] = fn()
        except Exception as exc:  # noqa: BLE001
            res[name] = {"status": "ERROR", "reason": repr(exc)}
    (OUT / "verification_results.json").write_text(json.dumps(res, indent=2, default=str), encoding="utf-8")
    sys.path.insert(0, str(ROOT / "scripts"))
    from render_reports import render_test_report

    render_test_report(res, ROOT / "docs" / "RegTech_V3_Test_Execution_Report.md")
    print("written docs/verification/verification_results.json and docs/RegTech_V3_Test_Execution_Report.md")
    t = res["pytest"].get("totals", {})
    return 0 if t.get("failed", 1) == 0 and t.get("errors", 1) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
