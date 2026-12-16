"""Role work queues and record views (redesign R-02, R-03, R-04, R-05, R-06).

The work-queue model must add no scoring of its own: every status, number and explanation is checked
against the engine result here.
"""

import re
from collections import Counter
from types import SimpleNamespace

import pytest

from regtech.mapping import GATE_TEXT
from regtech.v3.service import control_state
from regtech.v3.workqueue import (
    PERSPECTIVES,
    TIERS,
    Model,
    control_confidence,
    order_key,
    requirement_confidence,
)


@pytest.fixture(scope="module")
def model(pf_ro):
    return Model(pf_ro)


# ------------------------------------------------------------------ R-03 confidence from existing states
@pytest.mark.parametrize("basis", ["Demonstrated", "Not tested"])
@pytest.mark.parametrize("suff", ["Sufficient", "Insufficient — outdated", "Insufficient — missing"])
def test_control_confidence_covers_every_engine_state(basis, suff):
    c = control_confidence(SimpleNamespace(operating_basis=basis, evidence_sufficiency=suff))
    assert c.label in {"Demonstrated", "Evidence gap", "Not demonstrated"}
    assert basis in c.engine_term and suff in c.engine_term  # the engine's own words stay visible
    if basis != "Demonstrated":
        assert c.key == "not_demonstrated"
    elif suff == "Sufficient":
        assert c.key == "demonstrated"
    else:
        assert c.key == "evidence_gap"


@pytest.mark.parametrize("gate", sorted(GATE_TEXT))
def test_requirement_confidence_covers_every_engine_gate(gate):
    c = requirement_confidence(SimpleNamespace(gates=[gate], evidence_sufficiency="Sufficient"))
    assert c.detail == GATE_TEXT[gate]  # explanation is the engine's text, unchanged
    assert gate in c.engine_term


def test_confidence_labels_contain_no_invented_numbers(model):
    labels = set()
    for ca in model.controls.values():
        labels.add(control_confidence(ca).label)
    for r in model.res.requirements:
        labels.add(requirement_confidence(r).label)
    assert labels and not any(re.search(r"\d|%", label) for label in labels)


# ------------------------------------------------------------------ R-06 ordering and the executive view
@pytest.mark.parametrize("perspective", PERSPECTIVES)
def test_queues_follow_the_documented_ordering_rule(model, perspective):
    q = model.queue(perspective, owner="CISO")
    assert q, perspective
    keys = [order_key(it) for it in q]
    assert keys == sorted(keys)
    assert all(it.tier == TIERS[it.group] for it in q)


def test_executive_view_shows_at_most_five_priorities_failed_key_controls_first(model):
    pri = model.executive_priorities()
    assert 1 <= len(pri) <= 5
    failed = set(model.failed_key_controls())
    assert {it.id for it in pri[: len(failed)]} == failed


def test_headline_is_built_from_engine_counts(model):
    head, sub = model.headline()
    held = sum(1 for r in model.res.requirements if "CRITICAL_CONTROL" in r.gates)
    ev = Counter(es.status for ca in model.controls.values() for es in ca.evidence)
    unable = sum(1 for r in model.res.requirements if r.status_class == "unable")
    assert "Three key controls have failed" in head and "nine requirements" in head and held == 9
    assert f"{ev['Outdated'] + ev['Missing']} evidence items" in sub and f"{unable} requirements" in sub


# ------------------------------------------------------------------ R-04 owner and next step
@pytest.mark.parametrize("perspective", PERSPECTIVES)
def test_every_item_has_an_owner_label_and_a_next_action(model, perspective):
    for it in model.queue(perspective, owner="CISO"):
        assert it.owner_label.strip()
        assert it.next_action.strip()
        assert it.due_label.strip()
        assert it.why.strip()
        assert it.record and it.record[0] in {"control", "evidence", "requirement", "risk", "incident", "action"}


def test_unassigned_items_are_counted_not_hidden(model):
    q = model.queue("Compliance Officer")
    unassigned = [it for it in q if it.owner is None]
    # incidents carry no owner in the synthetic register: they must surface as "Unassigned"
    assert all(it.owner_label == "Unassigned" for it in unassigned)
    assert {it.kind for it in unassigned} <= {"incident"}


# ------------------------------------------------------------------ R-05 role content
def test_compliance_officer_queue_combines_modules(model):
    kinds = {it.kind for it in model.queue("Compliance Officer")}
    assert {"control", "evidence", "requirement", "incident"} <= kinds


def test_control_owner_queue_is_limited_to_that_owner(model):
    for it in model.queue("Control Owner", owner="CISO"):
        assert it.owner == "CISO", it


def test_internal_auditor_queue_contains_no_mutating_work(model):
    q = model.queue("Internal Auditor")
    assert q and {it.kind for it in q} <= {"control", "requirement"}
    assert all(not it.next_action.lower().startswith(("submit", "approve", "close")) for it in q)


# ------------------------------------------------------------------ R-02 explanations equal the engine
@pytest.mark.parametrize("cid", ["CTL-IAM-03", "CTL-TPR-03", "CTL-TPR-05", "CTL-GOV-01", "CTL-AST-02"])
def test_control_record_numbers_equal_the_engine(model, cid):
    ca = model.controls[cid]
    rec = model.control_record(cid)
    assert rec["state"] == control_state(ca)
    assert rec["factors"] == {
        "implementation": ca.implementation_factor,
        "design": ca.design_factor,
        "operating": ca.operating_factor,
    }
    assert rec["scores"] == ca.scores and rec["score"] == ca.score
    assert [e["id"] for e in rec["evidence"]] == [es.evidence.id for es in ca.evidence]
    assert [e["status"] for e in rec["evidence"]] == [es.status for es in ca.evidence]
    assert {r["id"] for r in rec["requirements"]} == {r.req.id for r in model.res.requirements if cid in r.req.controls}
    assert rec["trace"]  # the engine's decision trace is shown, not re-written


def test_failed_key_control_record_explains_the_gate(model):
    rec = model.control_record("CTL-IAM-03")
    text = " ".join(rec["why"])
    assert "CRITICAL_CONTROL" in text and "Global Administrator" in text
    assert all(r["status"] == "Not met" for r in rec["requirements"])
    assert rec["action"]["id"] == "RA-008" and rec["action"]["blockers"]


def test_requirement_and_risk_records_equal_the_engine(model):
    r = model.reqs["DORA-09-4C"]
    rec = model.requirement_record("DORA-09-4C")
    assert rec["gates"] == [{"gate": g, "text": GATE_TEXT[g]} for g in r.gates]
    assert rec["compliance_score"] == r.compliance_score
    ra = model.risks["R-15"]
    rr = model.risk_record("R-15")
    assert rr["residual"]["score"] == ra.residual_score and rr["appetite"] == ra.appetite
    assert " ".join(rr["trace"]).replace(" ", "") == ra.calculation_trace.replace(" ", "")


def test_evidence_chain_uses_engine_status_words(model):
    chain = model.control_chain("CTL-TPR-05")
    statuses = [n["status"] for n in chain]
    assert statuses[1] == "Ineffective"  # control state
    assert statuses[2] == "Not tested"  # no current operating test
    assert statuses[3] == "Missing"  # EVD-047
    assert chain[4]["label"].startswith("Action RA-")
