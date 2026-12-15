"""Optional: render docs/case_study.md and docs/executive_report.md to PDF.

Needs `pip install markdown playwright` and a Chromium/Chrome browser.
Usage: python scripts/render_docs.py [--chrome /usr/bin/google-chrome]
"""

import argparse
from pathlib import Path

import markdown
from playwright.sync_api import sync_playwright

CSS = """
@page { size: A4; margin: 13mm 14mm; }
body { font-family: Arial, Helvetica, sans-serif; font-size: 9.6pt; line-height: 1.38; color: #191919; }
h1 { font-size: 15pt; margin: 0 0 4pt; } h2 { font-size: 11pt; margin: 9pt 0 3pt; color: #1F2A44; }
p, li { margin: 2pt 0; } ul, ol { margin: 2pt 0 2pt 16pt; padding: 0; }
blockquote { margin: 4pt 0; padding: 4pt 8pt; border-left: 3pt solid #fbb315; background: #f9f9f9; }
table { border-collapse: collapse; width: 100%; font-size: 8.6pt; margin: 4pt 0; }
th, td { border-bottom: 0.5pt solid #ccc; padding: 2pt 4pt; text-align: left; vertical-align: top; }
th { background: #1F2A44; color: #fff; } code { font-size: 8.6pt; }
"""


def render(md_path: Path, pdf_path: Path, chrome: str | None) -> int:
    html = markdown.markdown(md_path.read_text(encoding="utf-8"), extensions=["tables"])
    doc = f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{html}</body></html>"
    with sync_playwright() as p:
        kw = {"executable_path": chrome, "args": ["--no-sandbox"]} if chrome else {}
        b = p.chromium.launch(**kw)
        page = b.new_page()
        page.set_content(doc)
        page.pdf(path=str(pdf_path), format="A4", print_background=True, prefer_css_page_size=True)
        b.close()
    from pypdf import PdfReader  # noqa: PLC0415

    return len(PdfReader(str(pdf_path)).pages)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome", default=None)
    a = ap.parse_args()
    root = Path(__file__).resolve().parents[1]
    for name in ("case_study", "executive_report"):
        n = render(root / "docs" / f"{name}.md", root / "docs" / f"{name}.pdf", a.chrome)
        print(f"{name}.pdf: {n} page(s)")
