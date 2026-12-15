# Executive report — ICT risk and regulatory compliance (FY2026)

**Ardenne Crest Fund Management S.A. (FICTIONAL)** · assessment as of 2026-12-14 · RegTech — Digital Risk & Compliance Intelligence v2.0.0 · prepared by Hamid Asadi

> **Synthetic data.** The entity, its test results and its findings are fictional. This report does not claim legal compliance, formal audit assurance or real-world control testing.

## 1. Overall conclusion

ICT risk is managed within the Board's tolerance, but **10 of 20 risks are above appetite** when only demonstrated control effectiveness counts. Of the 111 applicable requirements, 44 are fully met, 36 partially met, 23 not met, and for 8 **no conclusion can be formed** because operation or evidence has not been demonstrated. DORA compliance stands at 40.0% of applicable DORA requirements.

## 2. Key messages for the Board

1. **3 key controls failed**: CTL-IAM-03 privileged access management (just-in-time admin); CTL-TPR-03 dora article 30 contractual provisions; CTL-TPR-05 ict concentration risk assessment. Each one alone defeats the related obligation, so those requirements are reported **Non-compliant** whatever the average.
2. **Assurance is thinner than it looks.** 12 controls have never been tested for operating effectiveness and 14 lack current evidence. 3 appetite breaches would disappear if untested controls were proven effective. Testing them, starting with CTL-CLD-02, CTL-BCM-04, CTL-AST-02, is the cheapest risk reduction available.
3. **Third-party ICT risk remains the main exposure.** 2 Tier 1 providers raise a high concern (TP-05, TP-02). The AI document-processing vendor (TP-05) was contracted before due diligence, and has no exit plan and no transfer impact assessment for its US fail-over.
4. **Incident reporting has not been exercised end to end.** The obligation (DORA Art. 19, RTS (EU) 2025/301, Circular CSSF 25/893) is rated "Unable to conclude".

## 3. Conclusions by framework

| Framework | Req. | Met | Partial | Not met | Unable | N/A |
|---|---|---|---|---|---|---|
| DORA | 36 | 14 | 10 | 8 | 3 | 1 |
| NIST_CSF | 36 | 14 | 14 | 5 | 3 | 0 |
| GDPR | 11 | 5 | 5 | 1 | 0 | 0 |
| AI_ACT | 5 | 1 | 0 | 4 | 0 | 0 |
| ISO27001 | 18 | 8 | 5 | 4 | 1 | 0 |
| CSSF | 5 | 1 | 1 | 1 | 1 | 1 |
| INTERNAL | 2 | 1 | 1 | 0 | 0 | 0 |

## 4. Risks above appetite (demonstrated basis)

| Risk | Title | Residual | Appetite / tolerance | If assertions proven | Due to untested controls |
|---|---|---|---|---|---|
| R-10 | Confidential or personal data leaks through generative AI tools | 9.0 | 6 / 10 | 7.3 | No |
| R-13 | Concentration on one cloud provider for productivity, identity and infrastructure | 8.9 | 6 / 9 | 8.3 | No |
| R-08 | Unlawful international transfer through an AI vendor sub-processor | 7.6 | 4 / 8 | 7.6 | No |
| R-05 | Cloud misconfiguration exposes investor data to the internet | 7.1 | 6 / 9 | 6.7 | No |
| R-14 | Incomplete register of information and DORA contract gaps | 6.5 | 6 / 9 | 6.5 | No |
| R-15 | Misuse of standing privileged access in cloud and identity platforms | 6.5 | 4 / 8 | 6.5 | No |
| R-17 | Critical systems cannot be recovered within RTO / RPO after a destructive event | 6.5 | 6 / 9 | 5.4 | Yes |
| R-06 | Regional outage of the public cloud hosting in-house critical workloads | 6.5 | 6 / 9 | 5.8 | Yes |
| R-20 | Compromise of the legacy unsupported file server | 6.3 | 6 / 9 | 6.3 | No |
| R-07 | Unauthorised disclosure of investor KYC documents | 4.4 | 4 / 8 | 4.0 | Yes |

## 5. Remediation

34 actions cover all 118 gaps; 13 are P1 (due within 60 days). Largest P1 workloads: CISO (5), Cloud Platform Lead (2), Head of Data & AI (1). Every action is **Open**: no progress is claimed. Closure requires closure evidence, an independent retest and approval (P1: CRO (Conducting Officer — Risk); Audit Committee informed).

## 6. Decisions requested

* Approve the P1 remediation plan and its deadlines.
* Approve the operating-effectiveness testing plan for the 12 untested controls, prioritised by risk reduction.
* Direct legal review of the 6 unresolved interpretations, notably the AI use-case classification (INT-01) and the exit-plan exemption for the depositary bank (INT-06).

## 7. Method changes since V1

V2 uses ordered gates instead of averages and separates maturity, assessed effectiveness and evidence sufficiency. Its headline residual risk gives no credit to untested controls. As a result, 12 conclusions changed: 4 were downgraded and 8 became "Unable to conclude". The reviewer's three cases (DORA-09-4D, GDPR-32, ISO-A.8.24) are no longer reported as compliant.
