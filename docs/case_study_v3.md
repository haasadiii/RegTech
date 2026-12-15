# RegTech DRCI V3: Evidence-gated GRC for a Luxembourg fund manager

**Hamid Asadi**, University of Luxembourg (Digital Transformation, FinTech, Technology Risk, Digital Security and Compliance). Independent, AI-assisted portfolio project. Synthetic data; not affiliated with any firm; not audit or legal advice.

## The problem
Compliance dashboards often **average away** what matters: an expired evidence item, an untested control or a failed key control disappears into a "mostly green" score. For a DORA-regulated fund manager, that is false assurance. The question is not "what is our score?" but **"which conclusions are supported by current evidence?"**

## The approach
- **Ordered conclusion gates.** A design gap, a failed key control or no assurance decides a conclusion before any average is computed. Later rules can only lower it.
- **Five explicit control states.** Effective, Partially effective, Ineffective, Not tested, Insufficient evidence. A policy document can never make a control effective.
- **Three evidence bases for residual risk.** Demonstrated (the headline), prudent and asserted. The gap between them is the assurance gap.
- **Workflows with segregation of duties.** Independent review of tests and evidence, and remediation closure only with accepted evidence, an independent retest and a separate approver. Every change is recorded in a hash-chained audit log.
- **Hypothetical ≠ observed.** Scenario and what-if results are labelled and never saved.

## What was built (fictional Ardenne Crest Fund Management S.A.)

| Area | Scope |
|---|---|
| Regulatory intelligence | 113 requirements (DORA, GDPR, EU AI Act, CSSF, NIST CSF 2.0, ISO/IEC 27001 numbers only); 93 verified on official texts; source, interpretation and change registers |
| Control & evidence | 47 controls, 15 key; test entry with sampling and exceptions; evidence register with SHA-256, versions, expiry and hardened uploads |
| ICT risk | 20 risks; heat maps; 8 scenario templates (ransomware, cloud outage, critical third-party failure, data breach, privileged access, AI leakage, DR failure, legacy) |
| DORA | Incident classification (RTS 2024/1772) and deadlines (RTS 2025/301); RTO/RPO; testing; contracts; exit; concentration; illustrative Register of Information |
| Third parties and AI | Vendor comparison with disqualification before ranking; AI Act screening of 5 systems with documented reasoning |
| Delivery | Streamlit app (13 pages), read-only FastAPI, Excel (52 sheets), SQLite and 15 SQL queries, HTML and PDF reports, Docker |

![Executive dashboard: every KPI is computed from the data and opens the records behind it (real screenshot)](dashboard)

---pagebreak---

## Example: a failed key control, end to end
CTL-IAM-03 (privileged access management) is a **failed key control**, so the CRITICAL_CONTROL gate makes its linked requirements non-compliant, whatever their average.

The guided demo then replays the remediation of RA-008 through the normal service rules:
1. accepted evidence (a synthetic PIM export);
2. a retest by Internal Audit, who is not the owner, approved by a reviewer;
3. closure approved by the CRO.

Any shortcut is blocked. For example, "Closed" from "Open" fails, and so does an approver who is also the retester.

![Scenario simulator: observed bases (solid) vs hypothetical results (hatched); ordinal scores, not probabilities (real screenshot)](simulator)

## Results at the assessment of record (synthetic, 14 Dec 2026)

| Indicator | Value | Why it matters |
|---|---|---|
| Legal & supervisory requirements met | 38.2 % | Evidence gates, not averages |
| Unable to conclude / gate-limited | 8 / 26 | Honest "we don't know" instead of a green score |
| Key controls failed | 3 of 15 | Each one blocks the requirements it supports |
| Controls "Effective" (tested + sufficient evidence) | 23 of 47 | V2 counted 27; 4 had insufficient evidence |
| Risks above appetite (demonstrated) | 10 of 20 | 7 if management assertions were proven: the assurance gap |
| Major incidents (synthetic) | 3, with deadline calendars | Reporting is illustrative and never submitted |
| Vendor RFP | B2 scores highest but is disqualified | A high aggregate cannot hide a critical deficiency |

## Quality and transparency
- **Tests:** 243 automated tests (95 preserved V2 regression tests), plus 27 browser end-to-end checks that found and fixed 2 real defects.
- **Reconciliation:** Excel formulas recalculated with LibreOffice match Python and SQL.
- **Security:** 0 open bandit issues; 0 known vulnerable dependencies; 0 secrets found; threat model and security assessment included.
- **Limitations, stated openly:** synthetic data and ordinal scores; no authentication (role switching is a demonstration); ISO text not verified (licence); the Register of Information export is not validated against the official taxonomy; LibreOffice, not Excel; AI-assisted development.
