"""End-to-end CLI run: outputs exist, open, and are reproducible."""

import json

from openpyxl import load_workbook

from regtech.cli import main
from regtech.reporting import sha256


def _run(root, out):
    assert main(["--root", str(root), "run", "--out", str(out), "--skip-excel-check"]) == 0


def test_end_to_end_outputs_are_reproducible(root, tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    _run(root, a)
    _run(root, b)

    deterministic = sorted(
        p.relative_to(a)
        for p in a.rglob("*")
        if p.suffix in {".csv", ".json", ".html", ".md"} and p.name != "run_manifest.json"
    )
    assert len(deterministic) >= 40
    for rel in deterministic:
        assert sha256(a / rel) == sha256(b / rel), rel

    wb = load_workbook(a / "RegTech_DRCI_Assessment.xlsx")
    for sheet in (
        "Reconciliation",
        "Controls WP",
        "Requirements WP",
        "Risk WP",
        "Remediation Tracker",
        "RFP Evaluation",
        "Heat Maps",
    ):
        assert sheet in wb.sheetnames

    manifest = json.loads((a / "run_manifest.json").read_text())
    assert manifest["inputs"] and all(len(h) == 64 for h in manifest["inputs"].values())
    assert manifest["kpis"]["validation_errors"] == 0

    html = (a / "RegTech_DRCI_Report.html").read_text()
    assert "Synthetic data" in html and "FICTIONAL" in html and "no assurance claimed" in html
    assert "<script src=" not in html and "<link " not in html  # self-contained


def test_validate_command(root, capsys):
    assert main(["--root", str(root), "validate"]) == 0
    assert "0 errors" in capsys.readouterr().out
