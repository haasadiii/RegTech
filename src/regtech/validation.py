"""Data-integrity and governance checks.

An assessment is only as good as its inputs. These checks run before every
assessment; any ERROR stops the run, WARNINGs are reported in the outputs.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from urllib.parse import urlparse

from .models import Dataset

VALID_APPLICABILITY = {"Applicable", "Conditional", "Not applicable"}
VALID_RELEVANCE = {"primary", "supporting"}


@dataclass(frozen=True)
class Issue:
    level: str   # ERROR | WARNING
    code: str
    message: str

    def as_dict(self) -> dict:
        return {"level": self.level, "code": self.code, "message": self.message}


def _dupes(ids):
    return [i for i, n in Counter(ids).items() if n > 1]


def validate(ds: Dataset) -> list[Issue]:
    issues: list[Issue] = []
    err = lambda code, msg: issues.append(Issue("ERROR", code, msg))  # noqa: E731
    warn = lambda code, msg: issues.append(Issue("WARNING", code, msg))  # noqa: E731

    m = ds.methodology
    ce = m["control_effectiveness"]
    appetite = m["risk_appetite"]["categories"]
    official = set(ds.framework_meta["official_domains"])
    categories = set(ds.framework_meta["source_categories"])

    # ---------------------------------------------------------- uniqueness
    for label, ids in [
        ("requirement", [r.id for r in ds.requirements]),
        ("evidence", [e.id for e in ds.evidence]),
        ("risk", [r.id for r in ds.risks]),
        ("asset", [a["id"] for a in ds.assets]),
        ("third party", [t["id"] for t in ds.third_parties]),
    ]:
        for d in _dupes(ids):
            err("DUPLICATE_ID", f"Duplicate {label} id: {d}")
    for k in ds.controls:
        if "#dup" in k:
            err("DUPLICATE_ID", f"Duplicate control id: {k.split('#')[0]}")

    asset_ids = {a["id"] for a in ds.assets}
    tp_ids = {t["id"] for t in ds.third_parties}
    risk_ids = {r.id for r in ds.risks}

    # ---------------------------------------------------------- frameworks
    for fw in ds.frameworks.values():
        if fw.category not in categories:
            err("BAD_CATEGORY", f"Framework {fw.key} has unknown category {fw.category}")

    # ---------------------------------------------------------- requirements
    for r in ds.requirements:
        fw = ds.frameworks.get(r.framework)
        if fw is None:
            err("UNKNOWN_FRAMEWORK", f"{r.id}: framework {r.framework} not in frameworks.yaml")
            continue
        url = urlparse(r.source_url)
        if fw.category == "internal_policy":
            if url.scheme != "internal":
                err("BAD_SOURCE_URL", f"{r.id}: internal policies must use the internal:// scheme")
        elif url.scheme != "https" or url.netloc not in official:
            err("UNOFFICIAL_SOURCE", f"{r.id}: source URL {r.source_url} is not on an official domain")
        if r.applicability_status not in VALID_APPLICABILITY:
            err("BAD_APPLICABILITY", f"{r.id}: applicability '{r.applicability_status}' invalid")
        if r.applicability_status in ("Not applicable", "Conditional") and not r.applicability_rationale:
            err("MISSING_RATIONALE", f"{r.id}: '{r.applicability_status}' needs a documented rationale")
        if r.applicability_status != "Not applicable" and not r.controls:
            warn("UNMAPPED_REQUIREMENT", f"{r.id}: applicable requirement has no mapped control")
        for c in r.controls:
            if c not in ds.controls:
                err("UNKNOWN_CONTROL", f"{r.id}: control {c} does not exist")
        for rk in r.risks:
            if rk not in risk_ids:
                err("UNKNOWN_RISK", f"{r.id}: risk {rk} does not exist")
        if not r.summary or not r.evidence_required:
            err("INCOMPLETE_REQUIREMENT", f"{r.id}: summary and required evidence are mandatory")
        # Copyright guard for ISO: only author-written topic labels allowed.
        if r.framework == "ISO27001":
            if not r.title.startswith("Topic:") or not r.summary.startswith("Author's summary"):
                err("ISO_TEXT_GUARD", f"{r.id}: ISO entries must use author topic labels/summaries only")

    # ---------------------------------------------------------- controls
    for c in ds.controls.values():
        if c.implementation_status not in ce["implementation_factor"]:
            err("BAD_ENUM", f"{c.id}: implementation_status '{c.implementation_status}'")
        if c.design_effectiveness not in ce["design_factor"]:
            err("BAD_ENUM", f"{c.id}: design_effectiveness '{c.design_effectiveness}'")
        if c.operating_effectiveness not in ce["operating_factor"]:
            err("BAD_ENUM", f"{c.id}: operating_effectiveness '{c.operating_effectiveness}'")
        if c.type not in m["control_type_effect"]:
            err("BAD_ENUM", f"{c.id}: type '{c.type}'")
        if c.frequency not in m["compliance"]["frequency_validity_months"]:
            err("BAD_ENUM", f"{c.id}: frequency '{c.frequency}'")
        if c.operating_effectiveness != "Not tested" and c.last_test_date is None:
            err("TEST_DATE_MISSING", f"{c.id}: tested control needs last_test_date")
        if c.last_test_date and c.last_test_date > ds.as_of:
            err("FUTURE_DATE", f"{c.id}: test date after assessment date")

    used = {c for r in ds.requirements for c in r.controls} | {
        l.control_id for rk in ds.risks for l in rk.controls
    }
    for cid in ds.controls:
        if "#dup" not in cid and cid not in used:
            warn("ORPHAN_CONTROL", f"{cid}: not mapped to any requirement or risk")

    # ---------------------------------------------------------- evidence
    for e in ds.evidence:
        if e.control_id not in ds.controls:
            err("UNKNOWN_CONTROL", f"{e.id}: control {e.control_id} does not exist")
        if e.date and e.date > ds.as_of:
            err("FUTURE_DATE", f"{e.id}: evidence dated after assessment date")
    with_ev = {e.control_id for e in ds.evidence}
    for cid in ds.controls:
        if "#dup" not in cid and cid not in with_ev:
            warn("NO_EVIDENCE", f"{cid}: no evidence item registered")

    # ---------------------------------------------------------- risks
    for r in ds.risks:
        if r.category not in appetite:
            err("NO_APPETITE", f"{r.id}: category '{r.category}' has no risk-appetite entry")
        if not 1 <= r.likelihood <= 5:
            err("OUT_OF_RANGE", f"{r.id}: likelihood {r.likelihood}")
        missing_dims = set(m["impact_dimensions"]) - set(r.impact)
        if missing_dims:
            err("MISSING_IMPACT", f"{r.id}: impact dimensions missing {sorted(missing_dims)}")
        for dim, v in r.impact.items():
            if not 1 <= v <= 5:
                err("OUT_OF_RANGE", f"{r.id}: impact {dim}={v}")
        if not r.controls:
            warn("NO_CONTROLS", f"{r.id}: no controls mapped; residual = inherent")
        for link in r.controls:
            if link.control_id not in ds.controls:
                err("UNKNOWN_CONTROL", f"{r.id}: control {link.control_id} does not exist")
            if link.relevance not in VALID_RELEVANCE:
                err("BAD_ENUM", f"{r.id}: relevance '{link.relevance}'")
        for a in r.assets:
            if a not in asset_ids:
                err("UNKNOWN_ASSET", f"{r.id}: asset {a} does not exist")
        for t in r.third_parties:
            if t not in tp_ids:
                err("UNKNOWN_THIRD_PARTY", f"{r.id}: third party {t} does not exist")

    # ---------------------------------------------------------- synthetic labels
    if not ds.company.get("synthetic"):
        err("SYNTHETIC_LABEL", "company_profile.yaml must be labelled synthetic: true")
    if "FICTIONAL" not in ds.company["entity"]["legal_name"]:
        err("SYNTHETIC_LABEL", "Entity legal name must carry the FICTIONAL label")
    for t in ds.third_parties:
        if not t.get("real_entity") and "FICTIONAL" not in t["name"]:
            err("SYNTHETIC_LABEL", f"{t['id']}: fictional third party must be labelled FICTIONAL")

    # ---------------------------------------------------------- methodology
    bands = m["rating_bands"]
    if [b["max_score"] for b in bands] != sorted(b["max_score"] for b in bands) or bands[-1]["max_score"] < 25:
        err("BAD_BANDS", "rating_bands must be ascending and reach 25")
    weights = sum(d["weight"] for d in m["impact_dimensions"].values())
    if abs(weights - 1.0) > 1e-9:
        err("BAD_WEIGHTS", f"impact dimension weights sum to {weights}, expected 1.0")
    if not 0 < ce["max_reduction"] < 1:
        err("BAD_MAX_REDUCTION", "max_reduction must be between 0 and 1 (exclusive)")
    for cat, a in appetite.items():
        if a["appetite"] > a["tolerance"]:
            err("BAD_APPETITE", f"{cat}: appetite exceeds tolerance")

    return issues


def has_errors(issues: list[Issue]) -> bool:
    return any(i.level == "ERROR" for i in issues)
