"""RegTech DRCI V3 command line.

python -m regtech.v3 build [--out outputs/v3] [--no-excel-check]   generate every V3 output + manifest
python -m regtech.v3 demo                                         load the guided demo workflow into the workspace
python -m regtech.v3 reset                                        clean reset of the workspace (DB + evidence files)
python -m regtech.v3 verify-audit                                 verify the hash-chained audit log
python -m regtech.v3 app [--port 8501]                            start the Streamlit application
python -m regtech.v3 api [--port 8000]                            start the read-only REST API (OpenAPI at /docs)
python -m regtech.v3 health [--url URL]                           exit 0 if a running app/API answers its health endpoint
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .logging_setup import configure
from .platform import Platform


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m regtech.v3")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", default=None)
    b.add_argument("--no-excel-check", action="store_true")
    sub.add_parser("demo")
    sub.add_parser("reset")
    sub.add_parser("verify-audit")
    ap_app = sub.add_parser("app")
    ap_app.add_argument("--port", type=int, default=8501)
    ap_app.add_argument("--address", default="127.0.0.1")
    ap_api = sub.add_parser("api")
    ap_api.add_argument("--port", type=int, default=8000)
    ap_api.add_argument("--host", default="127.0.0.1")
    ap_h = sub.add_parser("health")
    ap_h.add_argument("--url", default="http://127.0.0.1:8501/_stcore/health")
    a = ap.parse_args(argv)
    if a.cmd == "health":
        import urllib.request

        if not a.url.startswith(("http://", "https://")):
            print("unhealthy: only http(s) health URLs are accepted")
            return 2
        try:
            # security review (B310): scheme restricted to http(s) above
            with urllib.request.urlopen(a.url, timeout=5) as r:  # nosec B310
                print(r.status, r.read(200).decode("utf-8", "replace"))
                return 0 if r.status == 200 else 1
        except Exception as exc:  # noqa: BLE001
            print(f"unhealthy: {exc}")
            return 1
    if a.cmd in ("app", "api"):
        import os

        # security review (B404): used only to launch streamlit/uvicorn with a fixed argv
        import subprocess  # nosec B404

        root = Path(__file__).resolve().parents[3]
        env = dict(
            os.environ,
            PYTHONPATH=os.pathsep.join([str(root / "src"), str(root / "app"), os.environ.get("PYTHONPATH", "")]),
        )
        if a.cmd == "app":
            cmd = [
                sys.executable,
                "-m",
                "streamlit",
                "run",
                str(root / "app" / "streamlit_app.py"),
                "--server.port",
                str(a.port),
                "--server.address",
                a.address,
            ]
        else:
            cmd = [sys.executable, "-m", "uvicorn", "regtech.v3.api:app", "--host", a.host, "--port", str(a.port)]
        # security review (B603): fixed argv, no shell, no user-controlled program
        return subprocess.call(cmd, cwd=root, env=env)  # nosec B603
    pf = Platform()
    configure(pf.svc.settings.log_level, pf.svc.settings.log_json)
    if a.cmd == "build":
        from .reports import generate_all

        out = Path(a.out) if a.out else pf.root / "outputs" / "v3"
        m = generate_all(pf, out, verify_excel=not a.no_excel_check)
        print(
            json.dumps(
                {
                    k: m[k]
                    for k in (
                        "assessment_date",
                        "excel",
                        "excel_reconciliation",
                        "sql_reconciliation_pass",
                        "timings_ms",
                    )
                },
                indent=2,
            )
        )
        print(f"{len(m['files'])} files written to {out}")
        ok = m["sql_reconciliation_pass"] and m["excel"]["status"] in ("pass", "skipped")
        return 0 if ok else 1
    if a.cmd == "demo":
        from .demo import seed_demo

        for line in seed_demo(pf.svc):
            print(line)
        return 0
    if a.cmd == "reset":
        pf.svc.reset_workspace("CLI")
        print("workspace reset")
        return 0
    if a.cmd == "verify-audit":
        r = pf.svc.ws.verify_audit_chain()
        print(json.dumps(r, indent=2))
        return 0 if r["ok"] else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
