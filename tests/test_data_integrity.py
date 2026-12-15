"""Data-governance tests: integrity, provenance, copyright and synthetic labelling."""

from urllib.parse import urlparse

from regtech.validation import has_errors, validate


def test_shipped_dataset_has_no_errors(base_ds):
    issues = validate(base_ds)
    assert not has_errors(issues), [i.message for i in issues if i.level == "ERROR"]


def test_phase_one_frameworks_fully_populated(base_ds):
    counts = {}
    for r in base_ds.requirements:
        counts[r.framework] = counts.get(r.framework, 0) + 1
    assert counts["DORA"] >= 30
    assert counts["NIST_CSF"] >= 30
    for fw in ("GDPR", "AI_ACT", "ISO27001", "CSSF"):
        assert counts[fw] >= 4, fw


def test_nist_covers_all_six_functions(base_ds):
    prefixes = {r.id[:2] for r in base_ds.requirements if r.framework == "NIST_CSF"}
    assert prefixes == {"GV", "ID", "PR", "DE", "RS", "RC"}


def test_sources_are_official(base_ds):
    official = set(base_ds.framework_meta["official_domains"])
    for r in base_ds.requirements:
        u = urlparse(r.source_url)
        if r.framework == "INTERNAL":
            assert u.scheme == "internal"
        else:
            assert u.scheme == "https" and u.netloc in official, r.id


def test_unknown_reference_is_caught(ds):
    ds.requirements[0].controls.append("CTL-DOES-NOT-EXIST")
    assert any(i.code == "UNKNOWN_CONTROL" for i in validate(ds))


def test_iso_copyright_guard(ds):
    iso = next(r for r in ds.requirements if r.framework == "ISO27001")
    iso.summary = "The organization shall determine ..."  # looks like copied standard text
    assert any(i.code == "ISO_TEXT_GUARD" for i in validate(ds))


def test_not_applicable_needs_rationale(ds):
    r = next(r for r in ds.requirements if r.id == "DORA-26")
    r.applicability_rationale = ""
    assert any(i.code == "MISSING_RATIONALE" for i in validate(ds))


def test_synthetic_labels_enforced(ds):
    tp = next(t for t in ds.third_parties if not t["real_entity"])
    tp["name"] = "Some Real-Sounding Provider S.A."
    assert any(i.code == "SYNTHETIC_LABEL" for i in validate(ds))


def test_real_provider_is_only_named_with_public_ctpp_source(base_ds):
    real = [t for t in base_ds.third_parties if t["real_entity"]]
    assert len(real) == 1
    assert real[0]["ctpp_source"].startswith("https://www.esma.europa.eu/")


def test_methodology_weights_sum_to_one(base_ds):
    w = sum(d["weight"] for d in base_ds.methodology["impact_dimensions"].values())
    assert abs(w - 1) < 1e-9


def test_verified_regulatory_facts_recorded(base_ds):
    fw = base_ds.frameworks
    assert fw["DORA"].raw["application_date"] == "2025-01-17"
    assert "2026/1744" in fw["AI_ACT"].status_on_verification
    assert "2 Dec 2027" in fw["AI_ACT"].status_on_verification
    assert "NOT law" in fw["GDPR"].status_on_verification
    assert "non-DORA" in fw["CSSF"].status_on_verification
