"""Optional guided-demo seed: replays one complete, rule-compliant remediation workflow.

Everything is synthetic and recorded through the normal service calls (so every
rule and audit entry applies). It is opt-in (Audit trail & admin page, or
`python -m regtech.v3.demo`) and undone by the clean reset.
"""

from __future__ import annotations

from datetime import date

from .schemas import ControlTestInput, EvidenceMetadata, RemediationEventInput, ReviewDecision
from .service import AssessmentService

DEMO_DATE = date(2027, 3, 31)
PIM_EXPORT = (
    b"# SYNTHETIC demo evidence - fictional entity\nrole,assignment_type,count\n"
    b"Global administrator,eligible (just-in-time),3\nGlobal administrator,standing,0\nPrivileged role administrator,eligible,2\n"
)


def seed_demo(svc: AssessmentService) -> list[str]:
    """Close RA-008 (CTL-IAM-03) end to end and leave one item in each review queue. Returns a log."""
    if svc.ws.has_content():
        raise ValueError("the workspace is not empty — reset it before loading the demo")
    log = []
    svc.set_assessment_date(DEMO_DATE, "Demo Administrator")
    log.append(f"Assessment date rolled forward to {DEMO_DATE} (evidence ages accordingly).")
    a = next(x for x in svc.result().actions if x.control_id == "CTL-IAM-03")
    svc.record_remediation_event(
        RemediationEventInput(
            action_id=a.id,
            status="In progress",
            event_date=date(2027, 1, 5),
            actor="CISO",
            comment="PIM roll-out started",
        )
    )
    eid = svc.register_evidence(
        EvidenceMetadata(
            control_id="CTL-IAM-03",
            title="PIM export: zero standing global admins (SYNTHETIC)",
            evidence_type="Configuration export",
            classification="Internal",
            owner="CISO",
            evidence_date=date(2027, 1, 20),
            supersedes="EVD-016",
            synthetic_confirmation=True,
        ),
        "pim_export_SYNTHETIC.csv",
        PIM_EXPORT,
        "IAM Engineer",
    )
    svc.review_evidence(
        eid,
        ReviewDecision(decision="Approve", reviewer="ICT Risk Manager", comment="Export matches tenant configuration"),
    )
    svc.record_remediation_event(
        RemediationEventInput(
            action_id=a.id,
            status="Ready for retest",
            event_date=date(2027, 1, 21),
            actor="CISO",
            closure_evidence_id=eid,
            comment="Evidence accepted",
        )
    )
    tid = svc.submit_control_test(
        ControlTestInput(
            control_id="CTL-IAM-03",
            test_date=date(2027, 2, 1),
            implementation_status="Implemented",
            design_effectiveness="Effective",
            operating_effectiveness="Effective",
            procedure="Re-extracted all privileged assignments; triggered a test activation alert",
            population=42,
            sample_size=42,
            sampling_method="Full population",
            exceptions=0,
            tester="Internal Audit",
        )
    )
    svc.review_control_test(
        tid, ReviewDecision(decision="Approve", reviewer="Head of Internal Audit", comment="Workpaper reviewed")
    )
    svc.record_remediation_event(
        RemediationEventInput(
            action_id=a.id,
            status="Retest passed",
            event_date=date(2027, 2, 2),
            actor="Internal Audit",
            comment="Independent retest passed",
        )
    )
    svc.record_remediation_event(
        RemediationEventInput(
            action_id=a.id, status="Closed", event_date=date(2027, 2, 5), actor="CRO", comment="Closure approved"
        )
    )
    log.append(
        f"{a.id} (CTL-IAM-03) closed: evidence {eid} accepted, independent test #{tid} approved, retest passed, CRO approved."
    )
    svc.submit_control_test(
        ControlTestInput(
            control_id="CTL-TPR-03",
            test_date=date(2027, 3, 15),
            implementation_status="Partially implemented",
            design_effectiveness="Partially effective",
            operating_effectiveness="Effective with exceptions",
            procedure="Sampled CIF contracts against the Art. 30 clause checklist",
            population=9,
            sample_size=5,
            sampling_method="Judgemental / risk-based",
            exceptions=2,
            exception_detail="TP-05 and TP-08 lack exit/transition clauses",
            tester="Vendor & Outsourcing Manager",
        )
    )
    log.append("Draft test for CTL-TPR-03 left in the review queue (switch to Reviewer to approve or reject).")
    return log


if __name__ == "__main__":  # pragma: no cover
    for line in seed_demo(AssessmentService()):
        print(line)
