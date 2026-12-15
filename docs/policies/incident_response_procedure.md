# ICT Incident Response and Regulatory Reporting Procedure

> **SYNTHETIC DOCUMENT — FICTIONAL ENTITY.** Generated as a portfolio template for Ardenne Crest Fund Management S.A. (FICTIONAL). It has not been approved by any management body, describes no real organisation and is not legal advice.

| Document control | |
|---|---|
| Entity | Ardenne Crest Fund Management S.A. (FICTIONAL) |
| Document ID | ACFM-PRC-IRP |
| Version | 1.0 — DRAFT |
| Owner | CISO |
| Approver | CRO (Conducting Officer — Risk) |
| Status | Draft for illustration — not approved |
| Review cycle | Annual and after each major incident or exercise |
| Generated | 2026-12-14 by RegTech DRCI v2.0.0 |


## 1. Purpose
To detect, contain, recover from and learn from ICT-related incidents, and to meet regulatory notification deadlines under DORA (Arts 17-19, RTS (EU) 2024/1772 and (EU) 2025/301, Circular CSSF 25/893) and the GDPR (Arts 33-34).

## 2. Roles
| Role | Responsibility |
|---|---|
| Incident Manager (CISO or deputy) | Leads the response, classifies the incident, keeps the log. |
| CRO | Decides on DORA "major" classification and signs regulatory notifications. |
| DPO | Assesses personal-data breaches and CNPD notification. |
| MSSP (NordWatch MDR, fictional) | 24x7 detection and triage; escalates within agreed SLAs. |
| Crisis team (CEO-led) | Activated for major incidents; owns external communication (DORA Art. 11(7), Art. 14). |

## 3. Process
1. **Detect and log.** Every ICT-related incident and significant cyber threat is recorded with a reference number and timestamps (DORA Art. 17(2)).
2. **Triage and classify.** Apply the classification criteria of RTS (EU) 2024/1772: clients, financial counterparts and transactions affected; reputational impact; duration and downtime; geographical spread; data losses; criticality of services; economic impact.
3. **Contain and eradicate.** Follow the relevant playbook (ransomware, BEC, cloud misconfiguration, provider outage, data leakage).
4. **Recover.** Restore from verified backups (NIST RC.RP-03), within the RTO/RPO of the affected CIF.
5. **Notify.** Apply the timelines below.
6. **Review.** Run a post-incident review for major and significant incidents and record root cause, costs and losses (DORA Art. 13(2); Circular CSSF 25/892).

## 4. Regulatory notification timelines
| Trigger | Recipient | Deadline | Source |
|---|---|---|---|
| Major ICT-related incident — initial notification | CSSF | As early as possible, within **4 hours** of classification as major and no later than **24 hours** after awareness | RTS (EU) 2025/301 Art. 5; Circular CSSF 25/893 |
| Major ICT-related incident — intermediate report | CSSF | Within **72 hours** of the initial notification | RTS (EU) 2025/301 Art. 5 |
| Major ICT-related incident — final report | CSSF | Within **one month** of the latest intermediate report | RTS (EU) 2025/301 Art. 5 |
| Significant cyber threat | CSSF | Voluntary notification | DORA Art. 19(2) |
| Personal-data breach (risk to individuals) | CNPD | Without undue delay, where feasible within **72 hours** of awareness | GDPR Art. 33 |
| Personal-data breach (high risk) | Affected individuals | Without undue delay | GDPR Art. 34 |
| Major incident affecting clients' financial interests | Clients | Without undue delay, with measures taken | DORA Art. 19(3) |

*The timelines are summarised for operational use. Check the current official texts before relying on them.*

## 5. Severity matrix (internal)
| Severity | Example | Escalation |
|---|---|---|
| SEV-1 (potentially major) | CIF unavailable beyond RTO; ransomware; investor data exfiltration | Incident Manager → CRO and CEO within 30 minutes; crisis team on standby |
| SEV-2 (significant) | Degraded CIF within RTO; contained malware; privileged-account misuse | Incident Manager → CRO within 2 hours |
| SEV-3 (minor) | Single-user phishing click with no compromise | Handled by the IT service desk / MSSP |

## 6. Controls implementing this procedure
| Control | Description | Owner | Frequency | Key | FY2026 assessed effectiveness (synthetic) |
|---|---|---|---|---|---|
| CTL-DET-01 | 24x7 security monitoring (SIEM + MDR) | CISO | Continuous | Yes | Effective |
| CTL-DET-02 | Security logging, retention and integrity | CISO | Continuous | No | Partially effective |
| CTL-INC-01 | ICT incident management and classification | CISO | Event-driven | Yes | Effective |
| CTL-INC-02 | Regulatory incident reporting (CSSF / CNPD) | CRO (Conducting Officer — Risk) | Event-driven | Yes | Not demonstrated |
| CTL-INC-03 | Post-incident review and lessons learned | CISO | Event-driven | No | Effective |
| CTL-PRV-05 | Personal-data breach management | Data Protection Officer | Event-driven | Yes | Effective |
| CTL-BCM-04 | Crisis management and crisis communication plan | CEO / Conducting Officer | Annual | No | Not demonstrated |

## 7. Testing
The procedure, including an end-to-end simulation of a CSSF submission, is exercised at least annually. *Synthetic finding: the simulation has not yet been performed (CTL-INC-02, "Not demonstrated").*

## 8. References
DORA Arts 17-19 · RTS (EU) 2024/1772 · RTS (EU) 2025/301 · ITS (EU) 2025/302 · Circulars CSSF 25/893 and 25/892 · GDPR Arts 33-34 · NIST CSF 2.0 DE.AE-08, RS.MA-01, RS.CO-02, RS.AN-03.
