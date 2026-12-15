"""Load YAML inputs into domain objects.

Loading is strict about structure (missing keys raise) but leaves semantic
checks (references, enumerations) to :mod:`regtech.validation`, so that a run
can report *all* data-quality problems at once.
"""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional

import yaml

from .models import (
    IMPACT_KEYS,
    Control,
    Dataset,
    Evidence,
    Framework,
    Requirement,
    Risk,
    RiskControlLink,
)


def _read_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _to_date(value: Any) -> Optional[date]:
    if value in (None, "", "null"):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    return date.fromisoformat(str(value))


def load_requirements(req_dir: Path) -> list[Requirement]:
    reqs: list[Requirement] = []
    for path in sorted(req_dir.glob("*.yaml")):
        doc = _read_yaml(path)
        fw = doc["framework"]
        default_url = doc["default_source_url"]
        for r in doc["requirements"]:
            app = r.get("applicability") or {"status": "Applicable", "condition": "Voluntarily adopted by the entity."}
            reqs.append(
                Requirement(
                    id=str(r["id"]),
                    framework=fw,
                    ref=str(r["ref"]),
                    title=r["title"],
                    summary=" ".join(str(r["summary"]).split()),
                    source_url=r.get("source_url", default_url),
                    applicability_status=app["status"],
                    applicability_condition=app.get("condition", ""),
                    applicability_rationale=app.get("rationale", ""),
                    themes=list(r.get("themes", [])),
                    objective=r.get("objective", ""),
                    controls=list(r.get("controls", [])),
                    risks=list(r.get("risks", [])),
                    evidence_required=r.get("evidence", ""),
                    owner=r.get("owner"),
                    frequency=r.get("frequency"),
                    level2=list(r.get("level2", [])),
                    source_file=path.name,
                )
            )
    return reqs


def load_controls(path: Path) -> dict[str, Control]:
    doc = _read_yaml(path)
    out: dict[str, Control] = {}
    for c in doc["controls"]:
        ctrl = Control(
            id=c["id"],
            name=c["name"],
            description=c["description"],
            domain=c["domain"],
            type=c["type"],
            automation=c["automation"],
            frequency=c["frequency"],
            owner=c["owner"],
            implementation_status=c["implementation_status"],
            design_effectiveness=c["design_effectiveness"],
            operating_effectiveness=c["operating_effectiveness"],
            last_test_date=_to_date(c.get("last_test_date")),
            test_procedure=c.get("test_procedure", ""),
            test_result_note=c.get("test_result_note", ""),
            key_control=bool(c.get("key_control", False)),
        )
        if ctrl.id in out:
            # keep the first; validation reports the duplicate
            out[f"{ctrl.id}#dup{len(out)}"] = ctrl
        else:
            out[ctrl.id] = ctrl
    return out


def load_evidence(path: Path) -> list[Evidence]:
    doc = _read_yaml(path)
    cols = doc["columns"]
    out = []
    for row in doc["evidence"]:
        rec = dict(zip(cols, row))
        out.append(
            Evidence(
                id=rec["id"],
                control_id=rec["control_id"],
                title=rec["title"],
                evidence_type=rec["evidence_type"],
                date=_to_date(rec["date"]),
                location=rec["location"],
            )
        )
    return out


def load_risks(path: Path) -> list[Risk]:
    doc = _read_yaml(path)
    out = []
    for r in doc["risks"]:
        impact = {IMPACT_KEYS[k]: int(v) for k, v in r["impact"].items()}
        out.append(
            Risk(
                id=r["id"],
                title=r["title"],
                category=r["category"],
                cause=r["cause"],
                event=r["event"],
                consequence=r["consequence"],
                assets=list(r.get("assets", [])),
                third_parties=list(r.get("third_parties", [])),
                owner=r["owner"],
                likelihood=int(r["likelihood"]),
                likelihood_rationale=r.get("likelihood_rationale", ""),
                impact=impact,
                controls=[
                    RiskControlLink(
                        c["id"],
                        c["relevance"],
                        None if c.get("score_override") is None else float(c["score_override"]),
                        c.get("context_note", ""),
                    )
                    for c in r["controls"]
                ],
            )
        )
    return out


def load_dataset(root: Path, config_path: Optional[Path] = None) -> Dataset:
    """Load all inputs relative to the project ``root``."""
    root = Path(root)
    config_path = Path(config_path) if config_path else root / "config" / "methodology.yaml"
    reg_dir = root / "data" / "regulatory"
    syn_dir = root / "data" / "synthetic"

    methodology = _read_yaml(config_path)
    fw_doc = _read_yaml(reg_dir / "frameworks.yaml")
    frameworks = {
        key: Framework(
            key=key,
            title=v["title"],
            category=v["category"],
            url=v["url"],
            status_on_verification=" ".join(str(v.get("status_on_verification", "")).split()),
            scope_note=" ".join(str(v.get("scope_note", "")).split()),
            raw=v,
        )
        for key, v in fw_doc["frameworks"].items()
    }

    company = _read_yaml(syn_dir / "company_profile.yaml")
    assets = _read_yaml(syn_dir / "ict_assets.yaml")["assets"]
    tps = _read_yaml(syn_dir / "third_parties.yaml")["third_parties"]

    input_files = sorted(
        [str(config_path)]
        + [str(p) for p in reg_dir.rglob("*.yaml")]
        + [str(p) for p in syn_dir.glob("*.yaml")]
    )

    order = {k: i for i, k in enumerate(frameworks)}
    requirements = sorted(
        load_requirements(reg_dir / "requirements"), key=lambda r: order.get(r.framework, len(order))
    )  # stable: file order kept within a framework

    return Dataset(
        methodology=methodology,
        frameworks=frameworks,
        framework_meta=fw_doc,
        requirements=requirements,
        controls=load_controls(syn_dir / "controls.yaml"),
        evidence=load_evidence(syn_dir / "evidence.yaml"),
        risks=load_risks(syn_dir / "risk_scenarios.yaml"),
        assets=assets,
        third_parties=tps,
        company=company,
        input_files=input_files,
    )
