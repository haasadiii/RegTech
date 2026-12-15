# AI Governance Policy

> **SYNTHETIC DOCUMENT — FICTIONAL ENTITY.** Generated as a portfolio template for Ardenne Crest Fund Management S.A. (FICTIONAL). It has not been approved by any management body, describes no real organisation and is not legal advice.

| Document control | |
|---|---|
| Entity | Ardenne Crest Fund Management S.A. (FICTIONAL) |
| Document ID | ACFM-POL-AIG |
| Version | 1.0 — DRAFT |
| Owner | Head of Data & AI |
| Approver | Board of Directors |
| Status | Draft for illustration — not approved |
| Review cycle | Annual and on AI Act guidance or amendments |
| Generated | 2026-12-14 by RegTech DRCI v2.0.0 |


## 1. Purpose
To make sure AI systems used by ACFM are inventoried, classified under the EU AI Act, used lawfully and safely, and overseen by competent people. As a **deployer**, ACFM follows Regulation (EU) 2024/1689 as amended by Regulation (EU) 2026/1744.

## 2. Scope
All AI systems: built in-house, bought, or embedded in SaaS products (including generative AI assistants), used by staff or on behalf of ACFM.

## 3. Regulatory timeline (as verified for this policy)
| Obligation | Applies from |
|---|---|
| Prohibited practices (Art. 5) and AI literacy (Art. 4) | 2 February 2025 (Art. 4 reworded by Reg. (EU) 2026/1744 from 27 July 2026) |
| Transparency obligations (Art. 50) | 2 August 2026 |
| High-risk obligations for Annex III systems, incl. deployer duties (Art. 26) | 2 December 2027 (deferred by Reg. (EU) 2026/1744) |

## 4. Principles
1. **Inventory first (gate).** No AI system enters production before it is registered in the AI inventory with an owner, purpose, data categories, provider and AI Act classification (internal policy AIP-01).
2. **Prohibited practices screening.** Every use case is screened against Art. 5 before approval and again on material change.
3. **Risk classification.** Each use case is classified (prohibited / high-risk under Annex III / transparency obligation / minimal). The reasoning is documented, and a legal review is needed for borderline cases (see interpretation INT-01).
4. **Data protection by design.** A DPIA screening, and where required a full DPIA, is completed before go-live (GDPR Art. 35). Investor data is not used to train third-party models.
5. **Human oversight.** Outputs that affect investors (e.g. KYC extraction) are reviewed by trained staff with the authority and time to override. Override and error rates are monitored monthly against a 2% error threshold.
6. **Vendor governance.** AI providers undergo due diligence and RFI questions RFI-23 to RFI-28. Contracts exclude training on ACFM data, restrict processing to the EEA unless a transfer mechanism is documented, and require notice of model changes.
7. **AI literacy (Art. 4).** Role-based literacy measures for staff operating or relying on AI and a Board briefing each year. Completion is tracked, although the Act no longer requires a guaranteed level.
8. **Transparency (Art. 50).** AI-generated content published to inform the public is either under documented editorial control or labelled (see interpretation INT-02).
9. **Acceptable use.** Only sanctioned AI tools may be used. Confidential or personal data must not be entered into unsanctioned tools, and web filtering enforces this.
10. **High-risk readiness.** Before any Annex III use (e.g. AI CV screening in HR), complete a readiness assessment for Art. 26 deployer duties and obtain ExCo approval.

## 5. Roles
| Role | Responsibility |
|---|---|
| Board | Approves this policy; receives an annual AI risk report. |
| Head of Data & AI | Policy owner; maintains the AI inventory; chairs the AI review group. |
| Business owners | Operate AI systems according to instructions for use; ensure human oversight. |
| DPO | DPIA, transfer and data-use review. |
| CISO | Security of AI systems; blocks unsanctioned tools. |
| Compliance | Regulatory monitoring (incl. AI Act guidance). |

## 6. Controls implementing this policy
| Control | Description | Owner | Frequency | Key | FY2026 assessed effectiveness (synthetic) |
|---|---|---|---|---|---|
| CTL-TPR-02 | Pre-contract due diligence and risk assessment of ICT providers | Vendor & Outsourcing Manager | Event-driven | No | Effective |
| CTL-PRV-02 | Data protection impact assessments | Data Protection Officer | Event-driven | No | Effective |
| CTL-PRV-03 | Processor agreements and international-transfer safeguards | Data Protection Officer | Annual | No | Partially effective |
| CTL-AI-01 | AI system inventory and AI Act risk classification | Head of Data & AI | Semi-annual | No | Weak |
| CTL-AI-02 | AI literacy programme | Head of Data & AI | Annual | No | Effective |
| CTL-AI-03 | Human review and quality assurance of AI document extraction | Head of Investor Services | Monthly | Yes | Effective |
| CTL-AI-04 | AI vendor data-use restrictions and model governance | Head of Data & AI | Annual | No | Partially effective |
| CTL-AI-05 | Generative AI acceptable-use policy and blocking of unsanctioned AI tools | CISO | Continuous | No | Weak |

## 7. References
Regulation (EU) 2024/1689 Arts 4, 5, 6, 26, 50, Annex III · Regulation (EU) 2026/1744 · GDPR Arts 22, 28, 35, 44-46 · DORA Art. 28 (AI providers as ICT third parties) · NIST CSF 2.0 GV.SC-06.
