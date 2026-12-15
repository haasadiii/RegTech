# Methodology (V2)

All parameters live in [`config/methodology.yaml`](../config/methodology.yaml) (version 2.0.0). The run manifest records the SHA-256 of every input, so each result can be traced back to the exact calibration that produced it. **All organisational data is synthetic. No legal compliance, audit assurance or real-world control testing is claimed.**

## 1. Pipeline

```
validate inputs ─► control assessment ─► requirement conclusions (gates) ─► gap register ─► remediation tracker
                         │                                                                      │
                         └──────────► residual risk on 3 bases ─► sensitivity / testing priorities
third-party register ─► tiering, due diligence, RFI, RFP          verification & interpretation registers
                                         │
     CSV · JSON · Excel working papers (formulas + reconciliation) · HTML · SQLite + SQL · policies · executive report
```

The run stops on any validation ERROR: a broken reference, an invalid enumeration, an unofficial source URL, a missing rationale for a "Not applicable" or "Conditional" item, an ISO entry that is not author-written, a missing synthetic label, or an unknown reference in the verification register.

## 2. Control assessment — four separate dimensions

V1 combined everything into one score. That is how an outdated evidence item could coexist with a "Compliant" conclusion. V2 records four dimensions separately:

| Dimension | Question it answers | Values |
|---|---|---|
| **Maturity** (derived rubric) | How established is the control? | 0 Non-existent · 1 Initial · 2 Developing · 3 Defined · 4 Managed · 5 Optimised |
| **Operating basis** | Has operation been tested recently? | Demonstrated (test ≤ 12 months) · Stale test · Not tested |
| **Assessed effectiveness** | What did testing show? | Effective · Partially effective · Weak · Ineffective · *Not demonstrated* |
| **Evidence sufficiency** | Is every required evidence item current? | Sufficient · Insufficient — outdated · Insufficient — missing · No evidence |

### 2.1 Scores on three bases

`score = implementation factor × design factor × operating factor`. When a control is untested, or its test is stale, the operating factor is replaced by the credit for the chosen basis:

| Basis | Untested credit | Use |
|---|---|---|
| demonstrated | 0.0 | Headline: no credit without a current test |
| prudent | 0.5 | V1 behaviour (comparison and sensitivity) |
| asserted | 1.0 | Management's assertion accepted at face value |

### 2.2 Assessed effectiveness

A tested control is rated on its demonstrated score (≥ 0.75 Effective, ≥ 0.45 Partially effective, > 0 Weak, 0 Ineffective). An untested control is rated *Not demonstrated*, unless its design or implementation already shows a deficiency (asserted score < 0.75). In that case the deficiency rating applies, because no test is needed to see a missing control.

### 2.3 Maturity rubric (derived, not a self-assessment)

0 = not implemented (or planned with no design) · 1 = planned, or design ineffective · 2 = partially implemented or design partially effective · 3 = implemented with effective design · 4 = level 3 plus operation demonstrated (Effective or with exceptions) plus sufficient evidence · 5 = level 4 plus automated and tested fully Effective.

Maturity and effectiveness can diverge. CTL-INC-02 is Defined (3) but Not demonstrated. CTL-SEC-02 is tested Effective but only Defined (3), because its evidence is outdated.

### 2.4 Evidence freshness and key controls

Every registered evidence item is required. An item is *Missing* without a date and *Outdated* when its age exceeds the validity window for its control's frequency (Continuous 3 months, Monthly 2, Quarterly 4, Semi-annual 7, Annual 13, Event-driven 13, Per audit plan 36). These windows are a methodology choice, not a legal rule (interpretation INT-09).

The fictional entity designates **15 key controls**. A key control rated Weak or Ineffective is a *failed key control*.

## 3. Regulatory assessment conclusion — ordered gates

The conclusion is formed by the rules below, **in this order**. A later rule can never override an earlier one, and the caps in step 5 can only lower a conclusion.

| # | Gate | Condition | Result |
|---|---|---|---|
| 0 | Applicability | Not applicable (with rationale) | Not applicable |
| 1 | DESIGN_GAP | Applicable requirement with no mapped control | Non-compliant / Not aligned |
| 2 | CRITICAL_CONTROL | Any mapped **key** control failed | Non-compliant / Not aligned — whatever the average |
| 3 | NO_ASSURANCE | No deficiency evident **and** (no mapped control demonstrated **or** none has current evidence) | **Unable to conclude** |
| 4 | Baseline | Mean *demonstrated* score: ≥ 0.75 met, ≥ 0.40 partial, else not met | Score-only status |
| 5 | EVIDENCE_CAP · TESTING_CAP · DEFICIENCY_CAP | Baseline is met, but any mapped control has insufficient evidence, is not demonstrated, or is assessed below Effective | Capped at Partially compliant / Partially aligned |

Labels depend on the source: legal and supervisory sources and internal policy use Compliant / Partially compliant / Non-compliant; voluntary frameworks (NIST CSF, ISO/IEC 27001) use Aligned / Partially aligned / Not aligned. Each requirement records its score-only status, the gates triggered and a generated rationale. Every gate can be switched off in the config, for sensitivity checks only.

**Reviewer cases.** DORA-09-4D and GDPR-32 were Compliant in V1 despite outdated EVD-019. They are now Partially compliant (EVIDENCE_CAP). ISO-A.8.24, whose only control has no current evidence, is now Unable to conclude (NO_ASSURANCE). Refreshing EVD-019 restores Compliant for DORA-09-4D, which shows the evidence gate is the only thing blocking it (test `test_refreshing_evd019_is_the_only_thing_blocking_dora_09_4d`).

## 4. Residual risk — demonstrated vs asserted

Inherent risk = likelihood × impact, where impact is the max of five dimensions. Controls reduce likelihood (preventive, directive) or impact (detective, corrective):

```
CE_component  = relevance-weighted mean control score (primary 1.0, supporting 0.5); x0.5 if supporting-only
residual lvl  = 1 + (level - 1) x (1 - CE x 0.8)
residual      = residual likelihood x residual impact
```

Residual risk is computed on all three bases. The **headline and the appetite decision use the demonstrated basis**. Each risk also shows the prudent (V1) and asserted residuals, the *assurance gap* (demonstrated − asserted), and whether an appetite breach would disappear if the untested controls were proven effective.

**Sensitivity analysis**
* *Credit sweep:* average residual and the number of breaches for untested credits 0, 0.25, 0.5, 0.75 and 1.0.
* *Testing priorities:* for each untested control, the residual reduction and the breaches removed if a test proved it at its asserted level, ranked to show which tests reduce reported risk most.

Risk-specific overrides with a mandatory rationale are kept from V1. Example: patch management gives no protection to an out-of-support OS (R-20).

## 5. Gap register and remediation tracker

* **Gaps:** requirement gaps (partial, not met or unable), control gaps (implementation, design or operating deficiency, or untested), control exceptions (tested "with exceptions") and evidence gaps.
* **Actions:** one per control with any gap. Each requirement gap is linked to the actions of its controls, and a reconciliation proves every gap is covered.
* **Priority:** P1 = failed key control, or a deficient primary control for a risk above appetite (due in 60 days). P2 = other deficiencies, or key controls not demonstrated or with exceptions (120 days). P3 = exceptions or evidence refresh on non-key controls (180 days).
* **Fields:** root-cause category and *preliminary hypothesis* (or "not yet analysed"), action plan, owner, accountable executive, due date, independent retester (never the owner), planned retest date, closure evidence, approval route.
* **Workflow:** Open → In progress → Ready for retest → Retest passed / failed → Closed, or Risk accepted. Each transition is enforced: retest needs closure evidence; retest and closure need someone other than the owner; closure needs a passed retest. The shipped update log is empty, so **every action is Open**. No remediation result is claimed.

## 6. Third-party ICT risk

* **Tiering:** a weighted inherent score of criticality (5 if the provider supports a CIF), data sensitivity, substitutability, concentration (number of CIFs) and data location. Tier 1 ≥ 3.5, Tier 2 ≥ 2.5.
* **Assurance:** mean of Art. 30 contract status, exit plan, due-diligence currency, documented subcontracting and due diligence before contracting. Overall concern = tier × assurance.
* **Technology due diligence:** 10 checks evaluated from the register. Where the register has no data, the result is *Not evidenced — request via RFI*, never assumed.
* **RFI bank:** 28 questions (10 knock-out), mapped illustratively to DORA, GDPR, AI Act, NIST and ISO numbers.
* **RFP matrix:** 7 weighted criteria (weights sum to 1), knock-outs disqualify, documented tie-break. Bidders are **synthetic**.

## 7. Verification and interpretation registers

Every requirement carries a verification status: *verified_official*, *verified_secondary*, *pending_paragraph*, *licensed_text* (ISO) or *internal*. A separate register lists the legal interpretations the assessment relies on (INT-01 to INT-10), each with a status (Unresolved, Assumption, Resolved, Methodology choice, Monitor) and a resolution path. See [`regulatory_sources.md`](regulatory_sources.md).

## 8. Excel working papers

The workbook recomputes the core logic with formulas from blue inputs and the Parameters sheet:
* control scores, operating basis and assessed effectiveness;
* evidence status;
* requirement conclusions with all gates (via a requirement–control link sheet);
* residual risk with weights, supporting-only caps and overrides;
* the RFP weighted scores and ranking.

Green cells hold the Python engine's values only so that a *Reconciliation* sheet can compare them. The pipeline recalculates the workbook with LibreOffice (when available) and requires "ALL CHECKS PASS" with zero formula errors.

## 9. Reproducibility

The assessment date is fixed, ordering is deterministic and rounding is explicit. CSV, JSON, Markdown and HTML outputs are byte-identical across runs (tested). The Excel and SQLite files are binary, and their content is checked through reconciliation.

## 10. Known limitations

* Effectiveness is assessed per control, not per asset; asset-specific weaknesses need explicit overrides.
* Likelihood × impact on ordinal scales is a convention, not a probability model.
* Evidence validity windows, key-control designation and gate order are methodology choices that Internal Audit should calibrate.
* The regulatory database is scoped (113 requirements). It is not an exhaustive legal inventory, and 31 references still await a paragraph-level check against the official text.
