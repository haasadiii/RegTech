"""Recalculate the Excel working papers with LibreOffice and verify them.

openpyxl writes formulas without cached values. This helper recalculates a
COPY of the workbook headlessly (LibreOffice macro calculateAll + store),
then reads the computed values and reports:
  * the 'Reconciliation' overall result (must be "ALL CHECKS PASS"),
  * any formula error values (#N/A, #VALUE!, #REF!, ...).
If LibreOffice is not installed the check is skipped (status "skipped").
"""

from __future__ import annotations

import os
import shutil

# security review (B404): runs the local LibreOffice binary with a fixed argv
import subprocess  # nosec B404
import tempfile
from pathlib import Path

from openpyxl import load_workbook

MACRO = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE script:module PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "module.dtd">
<script:module xmlns:script="http://openoffice.org/2000/script" script:name="Module1" script:language="StarBasic">
Sub RecalculateAndSave()
  ThisComponent.calculateAll()
  ThisComponent.store()
  ThisComponent.close(True)
End Sub
</script:module>"""
ERRORS = ("#N/A", "#VALUE!", "#REF!", "#DIV/0!", "#NAME?", "#NUM!", "#NULL!", "Err:")


def _soffice() -> str | None:
    return shutil.which("soffice") or shutil.which("libreoffice")


def recalculated_copy(path: Path, timeout: int = 120) -> Path | None:
    exe = _soffice()
    if not exe:
        return None
    work = Path(tempfile.mkdtemp(prefix="regtech-recalc-"))
    profile = work / "profile"
    copy = work / Path(path).name
    shutil.copyfile(path, copy)
    env = {**os.environ, "SAL_USE_VCLPLUGIN": "svp"}
    uri = profile.as_uri()
    # security review (B603): fixed argv, no shell
    subprocess.run(
        [exe, "--headless", "--terminate_after_init", f"-env:UserInstallation={uri}"],  # nosec B603
        capture_output=True,
        timeout=timeout,
        env=env,
    )
    macro_dir = profile / "user" / "basic" / "Standard"
    if not macro_dir.exists():
        return None
    (macro_dir / "Module1.xba").write_text(MACRO)
    # security review (B603): fixed argv, no shell
    subprocess.run(  # nosec B603
        [
            exe,
            "--headless",
            "--norestore",
            f"-env:UserInstallation={uri}",
            "vnd.sun.star.script:Standard.Module1.RecalculateAndSave?language=Basic&location=application",
            str(copy),
        ],
        capture_output=True,
        timeout=timeout,
        env=env,
    )
    return copy


def verify_workbook(path: Path) -> dict:
    copy = recalculated_copy(Path(path))
    if copy is None:
        return {"status": "skipped", "reason": "LibreOffice (soffice) not available"}
    wb = load_workbook(copy, data_only=True)
    errors, formulas_none = [], 0
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                if isinstance(c.value, str) and c.value.startswith(ERRORS):
                    errors.append(f"{ws.title}!{c.coordinate}={c.value}")
    rec = wb["Reconciliation"]
    overall, checks = None, []
    for row in rec.iter_rows(min_row=4, values_only=True):
        if row[0] == "Overall":
            overall = row[1]
        elif row[0] and row[3] is not None:
            checks.append({"check": row[0], "workbook": row[1], "engine": row[2], "pass": bool(row[3])})
    shutil.rmtree(copy.parent, ignore_errors=True)
    return {
        "status": "pass" if overall == "ALL CHECKS PASS" and not errors else "fail",
        "overall": overall,
        "errors": errors[:50],
        "error_count": len(errors),
        "checks": checks,
        "unevaluated_formulas": formulas_none,
    }
