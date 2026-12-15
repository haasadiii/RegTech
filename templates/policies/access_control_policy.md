# Access Control Policy

$header

## 1. Purpose
To make sure logical and physical access to information and ICT assets is limited to what legitimate, approved business functions require (DORA Art. 9(4)(c)), protected by strong authentication (DORA Art. 9(4)(d)), and reviewed regularly.

## 2. Scope
All user, service, privileged and third-party accounts on systems that $short operates or uses, including Microsoft Entra ID, Microsoft 365, Azure, SaaS applications and provider portals.

## 3. Principles
* **Least privilege and need-to-know:** access is the minimum needed for the role.
* **Segregation of duties:** no single person can initiate and approve the same critical transaction, or develop and deploy to production unaided.
* **Individual accountability:** shared accounts are prohibited except documented break-glass accounts.
* **Deny by default:** access not explicitly granted is refused.

## 4. Requirements
| # | Requirement | Standard |
|---|---|---|
| AC-1 | Joiners, movers and leavers | Access is provisioned from an approved HR event. Leavers are disabled within **24 hours** of the leaving date; movers lose access they no longer need within 5 working days. |
| AC-2 | Authentication | MFA for all users; phishing-resistant MFA for administrators and remote access; legacy authentication blocked. |
| AC-3 | Privileged access | No standing privileged roles. Admin rights are granted just-in-time, approved, time-limited and logged. Two break-glass accounts are monitored with an alert on every use. |
| AC-4 | Access reviews | Business owners recertify access to CIF applications **quarterly** and privileged roles **monthly**; removals are completed within 5 working days. |
| AC-5 | Third-party access | Named accounts, MFA, time-bound, approved by the business owner, and covered by contract (DORA Art. 30). |
| AC-6 | Service accounts | Owned, inventoried, non-interactive and with credentials stored in a vault and rotated. |
| AC-7 | Physical access | Data-centre and office access restricted and logged; colocation access via the provider's controlled process. |
| AC-8 | Logging | Authentication and privileged activity are logged to the SIEM and retained for 12 months. |

## 5. Controls implementing this policy
$control_table

## 6. Exceptions and review
Exceptions need a risk acceptance by the CISO with an expiry date of no more than 6 months. The policy is reviewed annually.

## 7. References
DORA Art. 9(4)(c)-(d) · RTS (EU) 2024/1774 · GDPR Art. 32 · NIST CSF 2.0 PR.AA-01, PR.AA-03, PR.AA-05 · ISO/IEC 27001:2022 Annex A 5.15-5.18, 8.2, 8.5 (numbers only).
