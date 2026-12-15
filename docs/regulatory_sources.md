# Regulatory sources and verification log (V2)

**Verification dates:** 14–15 December 2026. **Verified by:** Hamid Asadi, with web research tooling.

Each fact used to set applicability, dates or scope was checked against an official source where one was reachable. Where only secondary sources (law firms, industry analysis) gave the latest status, this is stated. **Re-verify before relying on any item: regulation changes.**

## 1. Source classification used in the tool

| Category (`frameworks.yaml`) | Meaning | Sources in this project |
|---|---|---|
| `legal_requirement` | Binding EU Regulation, directly applicable in Luxembourg | DORA, GDPR, EU AI Act |
| `level2_binding` | Binding Commission Delegated / Implementing Regulation (RTS / ITS) | DORA RTS/ITS listed below |
| `supervisory_requirement` | National supervisory requirements (CSSF circulars) | CSSF 25/882, 25/893, 25/892, 22/806, 20/750 |
| `voluntary_framework` | No legal force unless adopted | NIST CSF 2.0 |
| `voluntary_standard` | Voluntary, certifiable, copyrighted standard | ISO/IEC 27001:2022 |
| `internal_policy` | Fictional entity's own rules | INT-ISS-07, INT-AI-01 |

## 2. Verification log

| # | Item verified | Result used in the tool | Source(s) | Source type |
|---|---|---|---|---|
| 1 | DORA identity and application date | Regulation (EU) 2022/2554, published 27 Dec 2022; applies from 17 Jan 2025, no transitional period | https://eur-lex.europa.eu/eli/reg/2022/2554/oj ; https://www.fma.gv.at/en/cross-sectoral-topics/dora/general-questions-dora/ | Official |
| 2 | DORA scope for fund managers | Art. 2(1)(k) AIFMs and 2(1)(l) management companies in scope; sub-threshold AIFMs (Art. 3(2) AIFMD) excluded by Art. 2(3)(a) unless they opted in | EIOPA/Commission Q&A DORA003; ESMA Q&A 2356 (https://www.esma.europa.eu/node/214306) | Official |
| 3 | DORA Art. 16 simplified framework | Not available to ManCos / AIFMs (covers small non-interconnected investment firms, exempted PIs/EMIs/CIs, small IORPs) | DORA Art. 16(1) | Official (legal text) |
| 4 | DORA Level 2 acts | RTS RMF (EU) 2024/1774; incident classification (EU) 2024/1772; ICT TPP policy (EU) 2024/1773; register of information ITS (EU) 2024/2956; incident reporting RTS (EU) 2025/301 and ITS (EU) 2025/302; TLPT RTS (EU) 2025/1190 | ESMA DORA page; national competent authorities' DORA pages (BaFin/Bundesbank, CNB, FSMA) | Official |
| 5 | Incident reporting time limits | Initial ≤ 4h after classification as major and ≤ 24h after awareness; intermediate ≤ 72h after initial; final ≤ 1 month after latest intermediate (RTS (EU) 2025/301 Art. 5) | https://eur-lex.europa.eu/eli/reg_del/2025/301/oj and secondary summaries | Official + secondary |
| 6 | CSSF circulars after DORA | 20/750 (as amended by 25/881) applies only to non-DORA entities; 25/882 covers ICT third-party services for DORA entities; 22/806 (as amended by 25/883) applies to DORA entities only for non-ICT outsourcing; 25/880 covers PSPs only | https://www.cssf.lu/en/2025/04/updates-of-several-cssf-circulars-related-to-ict-risk-management-and-use-of-ict-third-parties-ict-outsourcing/ | Official |
| 7 | CSSF incident reporting | Circular CSSF 25/893 (28 May 2025) sets modalities for major ICT incident and significant cyber threat reporting; DORA entities no longer under 24/847 for this. Circular 25/892 adopts the ESA guidelines on aggregated incident costs and losses (DORA Art. 11(10)/(11)) | https://www.cssf.lu/en/2025/05/publication-of-two-new-circulars-ict-related-incident-classification-and-reporting-for-dora-entities-and-other-payment-service-providers-and-adoption-of-esa-guidelines-on-the-estimation-of-aggregated/ | Official |
| 8 | Latest CSSF amendments | Circular CSSF 26/915 (Aug 2026) amended 20/750, 22/806, 25/881, 25/882, 25/883, 25/892 and 25/893 for third-country branches | https://www.cssf.lu/en/Document/circular-cssf-26-915/ | Official |
| 9 | Designated CTPPs | ESAs published 19 designated CTPPs on 18 Nov 2025, including Microsoft Ireland Operations Limited, AWS EMEA Sarl, Google Cloud EMEA Limited | https://www.esma.europa.eu/sites/default/files/2025-11/List_of_designated_CTPPs.pdf | Official |
| 10 | AI Act amendment | Regulation (EU) 2026/1744 (Digital Omnibus on AI), OJ 24 Jul 2026, in force 27 Jul 2026 | https://eur-lex.europa.eu/eli/reg/2026/1744/oj | Official |
| 11 | AI Act dates after amendment | Annex III high-risk obligations deferred to 2 Dec 2027; Annex I to 2 Aug 2028; Art. 50 transparency applies since 2 Aug 2026 (Art. 50(2) marking grace to 2 Dec 2026 for systems placed on market before 2 Aug 2026); Art. 4 replaced: deployers "take measures to support" AI literacy | EUR-Lex (above) + secondary analyses (e.g. White & Case, Cuatrecasas, CMS) | Official + secondary |
| 12 | Original AI Act phasing | In force 1 Aug 2024; Chapters I–II (Art. 4, Art. 5) from 2 Feb 2025; GPAI from 2 Aug 2025 | Regulation (EU) 2024/1689 Art. 113 | Official (legal text) |
| 13 | GDPR status | GDPR applies unchanged. Digital Omnibus GDPR amendments (COM(2025) 837) are a proposal: Council mandate 21 Oct 2026; no Parliament position as of Nov/Dec 2026 | Secondary sources (legal analyses, Nov–Dec 2026) | Secondary — check the EP Legislative Observatory |
| 14 | NIST CSF version | CSF 2.0, NIST CSWP 29, 26 Feb 2024 is current; NIST adds guides and informative references | https://www.nist.gov/cyberframework ; https://doi.org/10.6028/NIST.CSWP.29 | Official |
| 15 | ISO/IEC 27001 edition | 2022 edition + Amd 1:2024; 2013 certificates expired after 31 Oct 2025 | Certification-body notices (BSI, SGS, NSAI) | Secondary (ISO text is paywalled) |

## 3. Copyright and reuse

* **EU legislation (EUR-Lex):** summaries are the author's paraphrases; no articles are reproduced.
* **NIST CSF 2.0:** a US Government work. Subcategory identifiers are used; outcome text is paraphrased.
* **ISO/IEC 27001:2022:** copyrighted. Only clause and Annex A **numbers** are cited, with **author-written topic labels** (`Topic: ...`) and summaries (`Author's summary: ...`). A validation rule (`ISO_TEXT_GUARD`) rejects ISO entries that do not follow this pattern. Get requirement wording from a licensed copy.
* **CSSF circulars:** paraphrased; links point to cssf.lu.

## 4. What is NOT claimed

* No statement is made about any real organisation's controls, contracts or security posture. The only real company in the data (Microsoft Ireland Operations Limited) is named as a technology supplier to the fictional entity, together with its public CTPP designation; contract terms and assessments attributed to it are synthetic.
* Requirement-to-control mappings and cross-framework overlaps are illustrative analysis by the author, not official mappings.

## 5. V2 — reference verification register

Each of the 113 requirement references carries a verification status (`data/regulatory/verification.yaml` → `outputs/csv/reference_verification.csv`). The EUR-Lex full-text pages could not be read by the research tooling used here (they returned metadata only). Where no official page quoting the provision was found, a reference is therefore marked **pending_paragraph**, not verified.

| Framework | verified_official | verified_secondary | pending_paragraph | licensed_text | internal |
|---|---|---|---|---|---|
| DORA | 6 | 11 | 19 | 0 | 0 |
| NIST_CSF | 36 | 0 | 0 | 0 | 0 |
| GDPR | 1 | 0 | 10 | 0 | 0 |
| AI_ACT | 2 | 1 | 2 | 0 | 0 |
| ISO27001 | 0 | 0 | 0 | 18 | 0 |
| CSSF | 5 | 0 | 0 | 0 | 0 |
| INTERNAL | 0 | 0 | 0 | 0 | 2 |
| **Total** | 50 | 12 | 31 | 18 | 2 |

* **verified_official:** NIST CSF 2.0 subcategories confirmed in CSWP 29 Appendix A; CSSF circular scope on cssf.lu; individual DORA, GDPR and AI Act provisions where an official page (EUR-Lex RTS text, ESAs/EIOPA/EBA Q&A, NCA guidance, CNPD, the Commission's AI Act Service Desk) quotes or applies them.
* **verified_secondary:** confirmed on a secondary reproduction of the Official Journal text.
* **pending_paragraph:** the article subject matches official listings, but the paragraph has not yet been checked against EUR-Lex. Check these before relying on the paragraph number.

## 6. V2 — legal interpretations relied on

Verified references are kept separate from judgement calls. These positions are **not** settled law:

| ID | Topic | Status | Affects |
|---|---|---|---|
| INT-01 | AI KYC extraction is not an Annex III high-risk use | Unresolved | AIA-06; AIA-26 |
| INT-02 | Art. 50(4) editorial-control exception for published content | Unresolved | AIA-50 |
| INT-03 | TLPT not applicable | Assumption (synthetic) | DORA-26 |
| INT-04 | Split treatment of the delegated fund administrator | Unresolved | CSSF-22-806; DORA-28-3; DORA-30 |
| INT-05 | GDPR Art. 22 not triggered because of human review | Unresolved | GDPR-22 |
| INT-06 | Exit plan 'not required' for the regulated depositary bank (TP-07) | Unresolved — not supported by text found | DORA-28-8 |
| INT-07 | Proportionality depth (DORA Art. 4) | Resolved — Art. 16(1) entity list verified (ESMA Q&A 2292) | DORA-06-1 |
| INT-08 | GDPR Art. 30(5) record-keeping exemption | Resolved — verified with CNPD guidance | GDPR-30 |
| INT-09 | Evidence validity windows | Methodology choice — not a legal requirement | DORA-09-4D; GDPR-32; ISO-A.8.24 |
| INT-10 | Pending GDPR amendments (Digital Omnibus, COM(2025) 837) | Monitor | GDPR-33 |

The full text, including the position taken and the resolution path, is in `outputs/csv/legal_interpretations.csv` and the workbook sheet *Interpretations*.
