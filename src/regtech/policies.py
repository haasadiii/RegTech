"""Generate policy documents and awareness materials from templates (V2).

Templates live in templates/policies/*.md and use $placeholders. Values come
from the entity profile, the methodology (risk appetite) and the control
library, so the documents stay consistent with the assessment. Every document
carries a SYNTHETIC / NOT APPROVED banner.
"""

from __future__ import annotations

from pathlib import Path
from string import Template

from . import __version__
from .controls import ControlAssessment
from .models import Dataset

DOCS = {
    "information_security_policy": {
        "doc_id": "ACFM-POL-ISP",
        "owner": "CISO",
        "approver": "Board of Directors",
        "review": "Annual and after major ICT incidents (DORA Art. 6(5))",
        "controls": lambda c: (
            c.domain in ("Governance", "Information security", "Asset management", "Risk management", "Cloud security")
        ),
    },
    "access_control_policy": {
        "doc_id": "ACFM-POL-ACP",
        "owner": "CISO",
        "approver": "CRO (Conducting Officer — Risk)",
        "review": "Annual",
        "controls": lambda c: c.domain == "Identity & access",
    },
    "incident_response_procedure": {
        "doc_id": "ACFM-PRC-IRP",
        "owner": "CISO",
        "approver": "CRO (Conducting Officer — Risk)",
        "review": "Annual and after each major incident or exercise",
        "controls": lambda c: c.domain in ("Incident management", "Detection") or c.id in ("CTL-PRV-05", "CTL-BCM-04"),
    },
    "ai_governance_policy": {
        "doc_id": "ACFM-POL-AIG",
        "owner": "Head of Data & AI",
        "approver": "Board of Directors",
        "review": "Annual and on AI Act guidance or amendments",
        "controls": lambda c: c.domain == "AI governance" or c.id in ("CTL-PRV-02", "CTL-PRV-03", "CTL-TPR-02"),
    },
    "security_awareness_programme": {
        "doc_id": "ACFM-PRG-AWR",
        "owner": "CISO (with DPO and Head of Data & AI)",
        "approver": "CRO (Conducting Officer — Risk)",
        "review": "Annual",
        "controls": lambda c: c.domain == "Awareness" or c.id in ("CTL-AI-02", "CTL-GOV-02"),
    },
}


def _appetite_table(ds: Dataset) -> str:
    lines = ["| Risk category | Appetite level | Max residual (appetite) | Tolerance |", "|---|---|---|---|"]
    for cat, a in ds.methodology["risk_appetite"]["categories"].items():
        lines.append(f"| {cat} | {a['level']} | {a['appetite']} | {a['tolerance']} |")
    return "\n".join(lines)


def _control_table(ds: Dataset, cas: dict[str, ControlAssessment], predicate) -> str:
    lines = [
        "| Control | Description | Owner | Frequency | Key | FY2026 assessed effectiveness (synthetic) |",
        "|---|---|---|---|---|---|",
    ]
    for cid, ca in cas.items():
        c = ca.control
        if predicate(c):
            lines.append(
                f"| {cid} | {c.name} | {c.owner} | {c.frequency} | {'Yes' if c.key_control else 'No'} | {ca.assessed_effectiveness} |"
            )
    return "\n".join(lines)


def render_policies(ds: Dataset, cas: dict[str, ControlAssessment], root: Path, outdir: Path) -> list[Path]:
    tdir = Path(root) / "templates" / "policies"
    header_t = Template((tdir / "_header.md").read_text(encoding="utf-8"))
    ent = ds.company["entity"]
    patch_sla = "14"
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, meta in DOCS.items():
        values = {
            "entity": ent["legal_name"],
            "short": ent["short_name"],
            "as_of": ds.as_of.isoformat(),
            "version": __version__,
            "doc_id": meta["doc_id"],
            "owner": meta["owner"],
            "approver": meta["approver"],
            "review": meta["review"],
        }
        header = header_t.substitute(values)
        body = Template((tdir / f"{name}.md").read_text(encoding="utf-8")).safe_substitute(
            header=header,
            patch_sla=patch_sla,
            appetite_table=_appetite_table(ds),
            control_table=_control_table(ds, cas, meta["controls"]),
            **values,
        )
        if "$" in body.replace("$short", ""):
            leftovers = [w for w in body.split() if w.startswith("$")]
            if leftovers:
                raise ValueError(f"Unrendered placeholders in {name}: {leftovers[:5]}")
        p = outdir / f"{name}.md"
        p.write_text(body, encoding="utf-8")
        paths.append(p)
    return paths
