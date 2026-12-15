# Information Security Policy

> **SYNTHETIC DOCUMENT — FICTIONAL ENTITY.** Generated as a portfolio template for Ardenne Crest Fund Management S.A. (FICTIONAL). It has not been approved by any management body, describes no real organisation and is not legal advice.

| Document control | |
|---|---|
| Entity | Ardenne Crest Fund Management S.A. (FICTIONAL) |
| Document ID | ACFM-POL-ISP |
| Version | 1.0 — DRAFT |
| Owner | CISO |
| Approver | Board of Directors |
| Status | Draft for illustration — not approved |
| Review cycle | Annual and after major ICT incidents (DORA Art. 6(5)) |
| Generated | 2026-12-14 by RegTech DRCI v2.0.0 |


## 1. Purpose
This policy sets the principles by which ACFM protects the confidentiality, integrity, availability and authenticity of information and ICT assets that support its critical or important functions (CIFs). It forms part of the ICT risk management framework required by DORA Art. 6 and implements the information security policy element of DORA Art. 9(4)(a).

## 2. Scope
All employees, conducting officers, directors, contractors and ICT third-party service providers; all information assets and ICT assets, whether on premises, in the cloud (Microsoft 365, Microsoft Azure) or operated by third parties.

## 3. Roles and responsibilities
| Role | Responsibility |
|---|---|
| Board of Directors | Approves this policy and the ICT risk appetite; holds ultimate responsibility for ICT risk (DORA Art. 5(2)). |
| CRO (Conducting Officer — Risk) | Owns the ICT risk management framework; second-line oversight through the ICT Risk Manager. |
| CISO | Maintains this policy and the security standards; reports to the CRO, with direct access to the Board. |
| Head of IT | Operates security controls (first line). |
| Data Protection Officer | Advises on personal-data security (GDPR Art. 32, 39). |
| Internal Audit | Independently audits the framework (DORA Art. 6(6)). |
| All staff | Comply with this policy and report suspected incidents immediately. |

## 4. Policy statements
1. **Risk-based protection.** Security measures are proportionate to the classification of information and the criticality of the function it supports. ICT risk is assessed at least annually, before major changes and, for legacy systems, every year (DORA Art. 8).
2. **Asset management.** Every ICT and information asset has an owner, a classification and a CIF mapping in the inventory (DORA Art. 8(1), 8(4)).
3. **Access control.** Access follows least privilege and need-to-know, with strong authentication; see the Access Control Policy.
4. **Cryptography.** Data is encrypted in transit and at rest according to its classification, and keys are managed securely (DORA Art. 9(4)(d)).
5. **Secure configuration and patching.** Systems are hardened against approved baselines. Critical vulnerabilities on internet-facing systems are fixed within 14 days (internal standard IS-07; DORA Art. 9(4)(f)).
6. **Change management.** Changes to production follow a risk-based change process with segregation of duties (DORA Art. 9(4)(e)).
7. **Monitoring and detection.** Security events are logged and monitored 24x7 (DORA Art. 10).
8. **Incident management.** Incidents are managed and reported under the Incident Response Procedure (DORA Arts 17-19; GDPR Arts 33-34).
9. **Business continuity.** Backups, recovery objectives and continuity plans meet the BIA and are tested at least annually (DORA Arts 11-12).
10. **Third parties.** ICT providers are assessed before contracting, contracted under DORA Art. 30 terms and monitored (DORA Arts 28-30).
11. **Awareness.** Security and resilience training is compulsory for all staff and senior management (DORA Art. 13(6)).
12. **Artificial intelligence.** AI systems are used only under the AI Governance Policy.

## 5. Risk appetite
The Board's appetite for residual ICT risk (scores on the 1-25 scale of the ICT risk methodology):

| Risk category | Appetite level | Max residual (appetite) | Tolerance |
|---|---|---|---|
| Cybersecurity | Low | 6 | 9 |
| Operational | Moderate | 8 | 12 |
| Cloud security | Low | 6 | 9 |
| Data privacy | Minimal | 4 | 8 |
| AI governance | Moderate | 6 | 10 |
| Third-party ICT | Low | 6 | 9 |
| Access management | Minimal | 4 | 8 |
| Business continuity | Low | 6 | 9 |
| Information security | Low | 6 | 9 |

## 6. Controls implementing this policy
| Control | Description | Owner | Frequency | Key | FY2026 assessed effectiveness (synthetic) |
|---|---|---|---|---|---|
| CTL-GOV-01 | ICT risk management framework approved and reviewed by the Board | CRO (Conducting Officer — Risk) | Annual | Yes | Effective |
| CTL-GOV-02 | Management body ICT & cyber-risk training | Company Secretary | Annual | No | Effective |
| CTL-GOV-03 | Digital operational resilience strategy with KRIs | CRO (Conducting Officer — Risk) | Annual | No | Partially effective |
| CTL-GOV-04 | Independent internal audit of the ICT risk management framework | Head of Internal Audit | Per audit plan | No | Effective |
| CTL-GOV-05 | Regulatory change monitoring (ICT, data, AI) | Head of Compliance | Quarterly | No | Effective |
| CTL-AST-01 | ICT and information asset inventory mapped to critical functions | Head of IT | Quarterly | No | Weak |
| CTL-AST-02 | Data inventory and classification (incl. personal data) | CISO | Semi-annual | No | Weak |
| CTL-RSK-01 | ICT risk assessment (annual, on major change, legacy systems) | ICT Risk Manager (2nd line) | Annual | No | Effective |
| CTL-SEC-01 | Information security policy and standards | CISO | Annual | No | Effective |
| CTL-SEC-02 | Encryption of data at rest and in transit; key management | Head of IT | Continuous | Yes | Effective |
| CTL-SEC-03 | Vulnerability and patch management | Head of IT | Continuous | Yes | Effective |
| CTL-SEC-04 | Secure configuration baselines (cloud and Microsoft 365) | CISO | Continuous | No | Weak |
| CTL-SEC-05 | ICT change management | Head of IT | Continuous | No | Effective |
| CTL-SEC-06 | Email security, anti-phishing and data-loss prevention | CISO | Continuous | No | Effective |
| CTL-SEC-07 | Endpoint detection & response and device compliance | Head of IT | Continuous | No | Effective |
| CTL-CLD-01 | Cloud security posture management and landing-zone guardrails | Cloud Platform Lead | Continuous | No | Weak |
| CTL-CLD-02 | Multi-region resilience for critical cloud workloads | Cloud Platform Lead | Annual | No | Weak |

## 7. Compliance, exceptions and review
Exceptions require a documented risk acceptance approved under the treatment policy. Breaches may lead to disciplinary action. The policy is reviewed at least annually and after major ICT-related incidents or supervisory findings (DORA Art. 6(5)).

## 8. References
DORA (Regulation (EU) 2022/2554) Arts 5-14, 17-19, 28-30 · RTS (EU) 2024/1774 · GDPR Art. 32 · NIST CSF 2.0 GV.PO-01 · ISO/IEC 27001:2022 clause 5.2 and Annex A 5.1 (numbers only).
