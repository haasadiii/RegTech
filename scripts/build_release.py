"""Build the V3 deliverables and release archives.

    python scripts/build_release.py docs      # (1) PDFs into docs/deliverables/  -> commit them
    python scripts/build_release.py release   # (2) outputs + release/ folder + zips + SHA256SUMS (from the committed HEAD)

`release` requires a clean git working tree so that the GitHub archive equals the commit.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess  # nosec B404
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "app")]
DELIV = ROOT / "docs" / "deliverables"
REL = ROOT / "release"
SHOTS = ROOT / "docs" / "screenshots"


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout  # nosec B603,B607


def _crop(src: Path, box_frac: tuple[float, float, float, float], dst: Path, width: int = 1600) -> Path:
    from PIL import Image
    im = Image.open(src)
    w, h = im.size
    l, t, r, b = box_frac
    im = im.crop((int(l * w), int(t * h), int(r * w), int(b * h)))
    im.thumbnail((width, 10_000))
    im.save(dst, optimize=True)
    return dst


def build_docs() -> None:
    from regtech.v3.reports import markdown_to_pdf
    DELIV.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp())
    # Case study: crops of real screenshots (KPI grid + posture chart; simulator chart area)
    dash = _crop(SHOTS / "02_dashboard.png", (0.255, 0.04, 0.955, 0.322), tmp / "dashboard.png")
    sim = _crop(SHOTS / "04_scenario_simulator.png", (0.255, 0.358, 0.955, 0.555), tmp / "simulator.png")
    cs = (ROOT / "docs" / "case_study_v3.md").read_text(encoding="utf-8")
    markdown_to_pdf(cs, DELIV / "RegTech_V3_Portfolio_Case_Study.pdf", "Portfolio Case Study",
                    images=[(cs.split("![")[1].split("](")[0], dash), (cs.split("![")[2].split("](")[0], sim)],
                    img_max_frac=0.27)
    guide = ROOT / "docs" / "interview_and_learning_guide.md"
    if guide.exists():  # Optional private learning material, not part of the public tree.
        gd = guide.read_text(encoding="utf-8")
        markdown_to_pdf(gd, DELIV / "RegTech_V3_Interview_and_Learning_Guide.pdf", "Interview and Learning Guide")
    # Executive report from the current (empty-workspace) assessment of record
    from regtech.v3.platform import Platform
    from regtech.v3.reports import write_pdf_reports
    from regtech.v3.settings import Settings
    pf = Platform(Settings.from_env(workspace_db=tmp / "ws.db", evidence_dir=tmp / "ev"))
    write_pdf_reports(pf, DELIV)
    for p in sorted(DELIV.glob("*.pdf")):
        pages = subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True).stdout  # nosec B603,B607
        n = next((l.split()[-1] for l in pages.splitlines() if l.startswith("Pages:")), "?")
        print(f"{p.name}: {n} pages, {p.stat().st_size // 1024} KB")
    shutil.rmtree(tmp, ignore_errors=True)


def build_release() -> None:
    if git("status", "--porcelain").strip():
        sys.exit("working tree not clean: commit first so the GitHub archive equals HEAD")
    head = git("rev-parse", "--short", "HEAD").strip()
    shutil.rmtree(REL, ignore_errors=True)
    REL.mkdir()
    out = ROOT / "outputs" / "v3"
    shutil.rmtree(out, ignore_errors=True)
    from regtech.v3.platform import Platform
    from regtech.v3.reports import generate_all
    from regtech.v3.settings import Settings
    tmp = Path(tempfile.mkdtemp())
    pf = Platform(Settings.from_env(workspace_db=tmp / "ws.db", evidence_dir=tmp / "ev"))
    man = generate_all(pf, out, verify_excel=True)
    assert man["excel"]["status"] == "pass" and man["sql_reconciliation_pass"], man["excel"]
    # Single-file deliverables
    copies = {
        "RegTech_V3_Executive_Report.pdf": DELIV / "RegTech_V3_Executive_Report.pdf",
        "RegTech_V3_Portfolio_Case_Study.pdf": DELIV / "RegTech_V3_Portfolio_Case_Study.pdf",
        "RegTech_V3_Interactive_Dashboard.html": out / "RegTech_V3_Interactive_Dashboard.html",
        "RegTech_V3_Assessment.xlsx": out / "RegTech_V3_Assessment.xlsx",
        "RegTech_V3_Test_Execution_Report.md": ROOT / "docs" / "RegTech_V3_Test_Execution_Report.md",
        "RegTech_V2_vs_V3_Comparison.md": ROOT / "docs" / "RegTech_V2_vs_V3_Comparison.md",
        "RegTech_V3_Security_Assessment.md": ROOT / "docs" / "RegTech_V3_Security_Assessment.md",
    }
    for name, src in copies.items():
        shutil.copy2(src, REL / name)
    # GitHub release: exactly the committed tree (no var/, outputs/, release/, caches)
    gh = REL / "RegTech_V3_GitHub_Release.zip"
    subprocess.run(["git", "archive", "--format=zip", f"--prefix=regtech-drci-v3/", "-o", str(gh), "HEAD"], cwd=ROOT, check=True)  # nosec
    # Complete package: committed tree + git history (V2 baseline tag) + generated outputs (seeded analytical DB, reports)
    full = REL / "RegTech_V3_Professional_Complete.zip"
    tracked = git("ls-files").splitlines()
    with zipfile.ZipFile(full, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in tracked:
            z.write(ROOT / f, f"regtech-drci-v3/{f}")
        for p in sorted((ROOT / ".git").rglob("*")):
            if p.is_file():
                z.write(p, f"regtech-drci-v3/{p.relative_to(ROOT)}")
        for p in sorted(out.rglob("*")):
            if p.is_file():
                z.write(p, f"regtech-drci-v3/{p.relative_to(ROOT)}")
        z.writestr("regtech-drci-v3/PACKAGE_CONTENTS.txt",
                   f"RegTech DRCI V3 - complete package (commit {head}).\n"
                   "Contains: all source code, synthetic datasets, application, database schema (src/regtech/database.py, "
                   "src/regtech/v3/workspace.py), tests, configuration, documentation, screenshots and deliverable PDFs;\n"
                   "the git history (.git, incl. tag v2.0.0-baseline); and generated outputs in outputs/v3/ "
                   "(seeded analytical SQLite database regtech_drci_v3.db, workbook, HTML, PDF, CSV, SQL results, manifest.json).\n"
                   "All organisational data is synthetic. Not affiliated with any firm. Not legal or audit advice.\n")
    # Integrity: zip CRC test, manifest re-hash, checksums
    for zp in (gh, full):
        with zipfile.ZipFile(zp) as z:
            bad = z.testzip()
            assert bad is None, f"{zp.name}: corrupt member {bad}"
    for rel, meta in man["files"].items():
        assert sha256(out / rel) == meta["sha256"], rel
    sums = [f"{sha256(p)}  {p.name}" for p in sorted(REL.iterdir()) if p.is_file()]
    (REL / "SHA256SUMS.txt").write_text("\n".join(sums) + "\n", encoding="utf-8")
    info = {p.name: {"bytes": p.stat().st_size, "sha256": sha256(p)} for p in sorted(REL.iterdir()) if p.is_file()}
    (REL / "release_manifest.json").write_text(json.dumps({"commit": head, "files": info}, indent=2), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    for k, v in info.items():
        print(f"{v['bytes']:>12,}  {k}")


if __name__ == "__main__":
    {"docs": build_docs, "release": build_release}[sys.argv[1] if len(sys.argv) > 1 else "docs"]()
