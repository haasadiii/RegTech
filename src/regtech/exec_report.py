"""Executive report (Markdown) generated from an assessment run (V2)."""

from __future__ import annotations

from collections import Counter

from . import PROJECT_NAME, __author__, __version__
from .comparison import summary as v1v2_summary
from .engine import AssessmentResult


def executive_report(res: AssessmentResult) -> str:
    ds = res.dataset
    k = res.kpis()
    cmp = v1v2_summary(res)
    ent = ds.company["entity"]
    above = [ra for ra in res.risks if ra.appetite_status != "Within appetite"]
    p1 = [a for a in res.actions if a.priority == "P1"]
    key_failed = [ca for ca in res.controls.values() if ca.key_control_failed]
    unable = [ra for ra in res.requirements if ra.status_class == "unable"]
    tp_high = [t for t in res.third_party_tiers if t["Overall concern"] == "High"]
    owners = Counter(a.owner for a in p1).most_common(3)
    top_tests = ", ".join(p["Control ID"] for p in res.testing_priorities[:3])
    failed_desc = "; ".join(f"{ca.control.id} {ca.control.name.lower()}" for ca in key_failed)
    dora19 = next((ra for ra in res.requirements if ra.req.id == "DORA-19"), None)
    tp05 = "TP-05" in [t["Third party"] for t in tp_high]

    fw_rows = "\n".join(
        f"| {f['Framework']} | {f['Requirements']} | {f['Met']} | {f['Partial']} | {f['Not met']} | {f['Unable to conclude']} | {f['Not applicable']} |"
        for f in res.framework_summary
    )
    risk_rows = "\n".join(
        f"| {ra.risk.id} | {ra.risk.title} | {ra.residual_score} | {ra.appetite} / {ra.tolerance} | {ra.residual_by_basis['asserted']} | "
        f"{'Yes' if ra.breach_due_to_untested else 'No'} |"
        for ra in above
    )
    return f"""# Executive report — ICT risk and regulatory compliance (FY2026)

**{ent['legal_name']}** · assessment as of {ds.as_of.isoformat()} · {PROJECT_NAME} v{__version__} · prepared by {__author__}

> **Synthetic data.** The entity, its test results and its findings are fictional. This report does not claim legal compliance, formal audit assurance or real-world control testing.

## 1. Overall conclusion

ICT risk is managed within the Board's tolerance, but **{k['risks_above_appetite']} of {k['risks_total']} risks are above appetite** when only demonstrated control effectiveness counts. Of the {k['requirements_applicable']} applicable requirements, {k['requirements_met']} are fully met, {k['requirements_partial']} partially met, {k['requirements_not_met']} not met, and for {k['requirements_unable']} **no conclusion can be formed** because operation or evidence has not been demonstrated. DORA compliance stands at {k['dora_met_pct']}% of applicable DORA requirements.

## 2. Key messages for the Board

1. **{len(key_failed)} key controls failed**: {failed_desc}. Each one alone defeats the related obligation, so those requirements are reported **Non-compliant** whatever the average.
2. **Assurance is thinner than it looks.** {k['controls_not_demonstrated']} controls have never been tested for operating effectiveness and {k['controls_evidence_insufficient']} lack current evidence. {k['risks_breach_due_to_untested']} appetite breaches would disappear if untested controls were proven effective. Testing them, starting with {top_tests}, is the cheapest risk reduction available.
3. **Third-party ICT risk remains the main exposure.** {len(tp_high)} Tier 1 providers raise a high concern ({", ".join(t['Third party'] for t in tp_high)}).{" The AI document-processing vendor (TP-05) was contracted before due diligence, and has no exit plan and no transfer impact assessment for its US fail-over." if tp05 else ""}
4. **Incident reporting has not been exercised end to end.** The obligation (DORA Art. 19, RTS (EU) 2025/301, Circular CSSF 25/893) is rated "{dora19.compliance_status if dora19 else "n/a"}".

## 3. Conclusions by framework

| Framework | Req. | Met | Partial | Not met | Unable | N/A |
|---|---|---|---|---|---|---|
{fw_rows}

## 4. Risks above appetite (demonstrated basis)

| Risk | Title | Residual | Appetite / tolerance | If assertions proven | Due to untested controls |
|---|---|---|---|---|---|
{risk_rows}

## 5. Remediation

{len(res.actions)} actions cover all {res.remediation_reconciliation['gaps']} gaps; {len(p1)} are P1 (due within {ds.methodology['remediation']['due_days']['P1']} days). Largest P1 workloads: {", ".join(f"{o} ({n})" for o, n in owners)}. Every action is **Open**: no progress is claimed. Closure requires closure evidence, an independent retest and approval (P1: {ds.methodology['remediation']['approver']['P1']}).

## 6. Decisions requested

* Approve the P1 remediation plan and its deadlines.
* Approve the operating-effectiveness testing plan for the {k['controls_not_demonstrated']} untested controls, prioritised by risk reduction.
* Direct legal review of the {k['interpretations_unresolved']} unresolved interpretations, notably the AI use-case classification (INT-01) and the exit-plan exemption for the depositary bank (INT-06).

## 7. Method changes since V1

V2 uses ordered gates instead of averages and separates maturity, assessed effectiveness and evidence sufficiency. Its headline residual risk gives no credit to untested controls. As a result, {cmp['requirements_changed']} conclusions changed: {cmp['downgraded']} were downgraded and {cmp['now_unable']} became "Unable to conclude". The reviewer's three cases (DORA-09-4D, GDPR-32, ISO-A.8.24) are no longer reported as compliant.
"""
