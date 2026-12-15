# Product research: what GRC users struggle with

Product owner: Hamid Asadi · Phase 1 of the evidence-driven redesign · researched 16 December 2026

This document collects the evidence behind the DRCI redesign. It keeps three kinds of input apart:

1. **Industry research.** Published surveys from 2025 and 2026.
2. **Category complaints.** Problems that GRC users report about the products they use. They are treated as hypotheses and checked against layer 1 and public reviews.
3. **Design standards.** Nielsen's 10 usability heuristics and WCAG 2.2 AA (see [REQUIREMENTS.md](REQUIREMENTS.md)).

**What this research is not.** None of it was collected from DRCI users. DRCI is a portfolio project with synthetic data and no customers. The findings describe the GRC software category and the people who work in it. They are used to decide what DRCI should get right, not to claim that DRCI has solved these problems for anyone.

## 1. Method and limits

- **Sources were read as public summaries.** Most full reports sit behind a sign-up form. Every figure below was taken from the publisher's own summary, its press release, or a news article that reports the survey. Each figure links to where it was read. If the full PDFs are added later, the figures should be checked against them.
- **Most publishers sell GRC software.** CUBE, Hyperproof, Onspring and RegScale all sell products that solve the problems their surveys describe. Their numbers may lean toward showing a large problem. The IIA is a professional body, but Optro (formerly AuditBoard) sponsored its 2026 Pulse survey.
- **G2 data is aggregated review themes.** G2 groups review comments into "pros and cons" themes with counts. These were read from G2 comparison and review pages on 16 December 2026. The counts change over time, reviewers choose themselves, and some vendors invite reviews. A theme count shows that a complaint exists, not how common it is.
- **Gartner was not used.** Gartner Peer Insights needs a sign-in to read full reviews, and Gartner states that its publications may not be used as input to generative AI. Because this research was carried out with an AI assistant, Gartner content was left out.
- **Paraphrased, not quoted.** Findings are written in my own words with a link to the source.

## 2. Industry research (layer 1)

| # | Report | Publisher (type) | Sample and fieldwork | Read from |
|---|---|---|---|---|
| S1 | Cost of Compliance 2026: From adoption to assurance | CUBE (RegTech vendor) | More than 2,000 manager-level and above compliance and risk professionals in 11 countries, in finance and banking, insurance and professional services. Fieldwork June–July 2026, published 4 November 2026. | [Press release](https://www.taiwannews.com.tw/en/news/6472002), [FinTech Global](https://fintech.global/2026/11/13/compliance-gets-faster-but-firms-trust-it-less-cube-finds/), [Macau Business](https://macaubusiness.com/compliance-and-risk-teams-are-handling-regulatory-change-faster-but-fewer-believe-their-approach-is-effective-cube-survey-finds/) |
| S2 | 2026 IT Risk and Compliance Benchmark Report | Hyperproof (GRC vendor) | 1,002 GRC and security professionals across industries (technology close to half). Fieldwork November–December 2025, published 12 February 2026. | [Top 5 takeaways](https://hyperproof.io/resource/top-5-takeaways-from-the-2026-it-risk-and-compliance-benchmark-report/), [mid-year review](https://hyperproof.io/resource/mid-year-review-of-it-risk-and-compliance/) |
| S3 | 2026 GRC Benchmarking Report | Onspring (GRC vendor) | 126 GRC practitioners in North America. Fieldwork 4 March – 10 April 2026. **Small sample.** | [Onspring summary](https://onspring.com/ai-in-grc-benchmark-report/), [report PDF cover pages](https://software.onspring.com/hubfs/Ebooks/2026%20GRC%20Benchmarking%20Report%20E-Book.pdf), [Smart Industry](https://www.smartindustry.com/industry-news/news/55394129/ai-has-yet-to-reach-full-adoption-across-most-grc-teams-report-finds) |
| S4 | 2026 North American Pulse of Internal Audit | Internal Audit Foundation / The IIA (professional body), sponsored by Optro | 373 chief audit executives, mostly in the US (84%). Fieldwork 23 October – 2 December 2025, published 10 March 2026. | [IIA press release](https://www.theiia.org/en/content/communications/press-releases/2026/march/internal-audit-is-being-asked-to-do-more-with-less-according-to-new-report-from-the-internal-audit-foundation/) |
| S5 | 2026 State of Continuous Controls Monitoring | RegScale (GRC vendor) | 253 security leaders (CISOs, CIOs, CROs, security directors). Fieldwork September–October 2025, published 20 January 2026. | [Business Wire](https://www.businesswire.com/news/home/20260120755843/en/2026-State-of-CCM-Report-Resource-Constraints-Drive-85-of-Organizations-to-Rethink-Traditional-GRC-Approaches), [Help Net Security](https://www.helpnetsecurity.com/2026/01/21/regscale-continuous-controls-monitoring/), [IT Brief](https://itbrief.com.au/story/manual-compliance-strain-fuels-automation-push-survey) |

### Findings that matter for DRCI

**F1. Firms work faster but trust their compliance less (S1).** Only 45% of firms rated their compliance approach as generally or highly effective, down from 59% a year earlier, while 61% now embed regulatory change within a year (26% in 2025). CUBE frames the gap as one between activity and the ability to show that it works.
→ *DRCI should make every conclusion provable on screen, not just record that work happened.*

**F2. Firms cannot yet prove AI governance (S1).** 59% say AI is embedded or advanced in core processes, but only 34% are confident they could show their AI governance to a regulator today. Only 40% rate their data governance as completely effective.
→ *DRCI's AI governance module should show the evidence behind each AI system's classification, not only the classification.*

**F3. Evidence collection is the heaviest manual task (S3, S5).** Onspring's respondents chose evidence collection and documentation most often as their most time-consuming activity (25.9%), followed by risk assessments (19.8%) and third-party reviews (16.5%). In RegScale's survey, 53% put the equivalent of one full-time person on evidence collection.
→ *Evidence status, age and gaps belong in the daily work queue, not on a separate register page.*

**F4. Repetitive administration takes a large share of time (S2).** 76% of Hyperproof's respondents spend 30% or more of their time on repetitive administrative tasks.
→ *Fewer steps for common tasks; no re-entering of data that the engine already knows.*

**F5. Monitoring is mostly periodic, so information goes stale (S5, S1).** Only 28% monitor security controls continuously in real time; 72% rely on periodic assessments. Only 4% describe their GRC as fully automated end to end.
→ *Every view must say how current its data is: assessment date, evidence age, validity window.*

**F6. Spreadsheets and point tools persist, so work is fragmented (S2, S3).** 34% still manage third-party risk in spreadsheets (S2). Onspring notes that tasks become harder when data, workflows and ownership are spread across disconnected systems (S3, no figure given). Hyperproof links ad hoc risk management, which often relies on disconnected spreadsheets and point tools, to a higher breach rate: 50% for ad hoc programmes versus 27% for integrated, automated ones (S2, correlation only).
→ *One queue per role that brings together controls, evidence, actions, risks and vendors; clean import and export.*

**F7. Teams must do more with less (S4, S5).** Internal audit functions reporting budget cuts rose from 11% to 19%, and staff cuts from 11% to 18% (S4). Financial services was the exception, with stable budgets. 85% of RegScale's respondents delayed or dropped GRC activities because of limited resources, and 44% postponed control testing (S5).
→ *Queues must be prioritised by consequence, so that limited time goes to what matters most.*

## 3. Category complaints checked against the evidence (layer 2)

Status key:
- **Verified**: supported by a survey figure, or by the same theme across several products and many reviews.
- **Partly supported**: supported indirectly, or only by a few reviews.
- **Assumption**: no credible public evidence was found. The design may still address it, but it is not presented as a researched need.

| # | Complaint | Status | Evidence |
|---|---|---|---|
| C1 | Excessive clicks and confusing navigation | Partly supported | G2 themes: "Complex Navigation" for ISMS.online (13 reviews), "Not Intuitive" for ISMS.online (10), LogicManager (13) and SureCloud (6). No survey measures clicks. Related: F4. |
| C2 | Steep learning curve | **Verified** | G2 "Learning Curve" theme for Workiva (85 reviews), Optro (39–55), Hyperproof (17), and individual Optro reviews describing slow onboarding of new team members. |
| C3 | Difficult configuration and onboarding | **Verified** | G2: "Lack of Guidance" for Optro (44–60 reviews); "Complex Implementation" and "Difficult Setup" for OneTrust Tech Risk & Compliance (6 each); "Complex Setup" for ServiceNow GRC (2). One ServiceNow IRM reviewer described long configuration and learning time because of the product's breadth. |
| C4 | Limited reporting flexibility | Partly supported | Optro reviewers asked for more flexible reports and configuration. G2 "Inadequate/Limited Reporting" for ZenGRC (3) and Archer (1). Counts are small. |
| C5 | Alert fatigue | Assumption | No survey figure found. The only source is a vendor blog arguing that GRC monitoring produces false positives. With only 28% monitoring in real time (F5), alert volume is not yet the common case. |
| C6 | Unclear task ownership | Partly supported | Onspring (S3) links difficulty to ownership spread across disconnected systems; Hyperproof (S2) describes central teams chasing evidence from distributed stakeholders. No figure. |
| C7 | Poor evidence traceability | **Verified** | F1 (confidence 45%, down from 59%), F2 (34% could demonstrate AI governance), F3 (evidence collection the most time-consuming task). These measure the burden of proof and the gap in it, not a user-interface problem directly. |
| C8 | Stale or unreliable information | Partly supported | F5: 72% rely on periodic assessments; only 40% rate data governance completely effective (S1). Staleness follows from periodic assessment but was not measured directly. |
| C9 | Fragmented workflows | **Verified** | F6 (34% spreadsheet TPRM; disconnected systems). An Optro reviewer found it hard to link modules into one coherent programme. |
| C10 | Difficult data import and export | Partly supported | Integration is the top G2 complaint for compliance-automation tools: Vanta "Integration Issues" (179) and "Limited Integrations" (149), Secureframe (184 / 145), Drata (38 / 43). File import and export specifically were not measured. |
| C11 | Overcomplicated interfaces | Partly supported | G2 "Lack of Clarity" for Thoropass (39) and LogicManager (13); an Optro reviewer felt too many options were packed into one space. |
| C12 | Poor explanation of risk and compliance outcomes | Partly supported | F1 (firms cannot show that compliance works). Earlier Hyperproof research ([summer 2025](https://hyperproof.io/resource/6-key-findings-2025-benchmark-report/)) reported a communication gap between operational teams and board oversight. G2 "Lack of Clarity" (C11). |

**Found by the research but not on the original list:**
- **N1. Prioritise under scarce resources (F7).** This was not one of the twelve complaints, but it is one of the strongest findings.
- **N2. Prove AI governance (F2).** This is directly relevant to DRCI's AI governance module.

G2 sources (read 16 December 2026):
- [Optro, Vanta and Drata](https://www.g2.com/compare/optro-vs-vanta-vs-drata)
- [Drata, Vanta and Secureframe](https://www.g2.com/compare/drata-vs-vanta-vs-secureframe)
- [Optro reviews summary](https://www.g2.com/survey_responses/auditboard-review-7258413)
- [Optro review page](https://www.g2.com/survey_responses/optro-review-7258413)
- [Optro details](https://www.g2.com/products/auditboard/details)
- [ServiceNow GRC and Workiva](https://www.g2.com/compare/servicenow-servicenow-integrated-risk-management-vs-workiva-workiva)
- [ServiceNow IRM reviews](https://g2.com/products/servicenow-servicenow-integrated-risk-management/reviews)
- [OneTrust TRC, Vanta and Drata](https://www.g2.com/compare/onetrust-tech-risk-compliance-vs-vanta-vs-drata)
- [Hyperproof and ServiceNow GRC](https://www.g2.com/compare/hyperproof-vs-servicenow-governance-risk-and-compliance-grc)
- [ISMS.online, Optro and Archer](https://www.g2.com/compare/isms-online-vs-optro-vs-archer-technologies-archer)
- [LogicManager and ServiceNow GRC](https://www.g2.com/compare/logicmanager-vs-servicenow-governance-risk-and-compliance-grc)
- [Archer and ZenGRC](https://www.g2.com/compare/archer-technologies-archer-vs-zengrc)
- [Drata, SAI360, Thoropass and Vanta](https://www.g2.com/compare/drata-vs-sai360-vs-thoropass-vs-vanta)
- [ServiceNow GRC and SureCloud](https://www.g2.com/compare/servicenow-governance-risk-and-compliance-grc-vs-surecloud)

## 4. Reference products: what to learn, not what to copy

Only public material (product pages, documentation, public reviews) was used. No interface or asset is reproduced.

| Product | Lesson for DRCI |
|---|---|
| Linear | One focused list with a detail pane, keyboard-first movement, restrained colour. |
| Stripe dashboard | Every number links to the records behind it; explanatory text sits next to the data. |
| Ramp | Work is framed as what needs your action now, rather than everything at once. |
| Vercel | Clear status vocabulary and plain, dense typography. |
| Vanta, Optro, ServiceNow IRM, Workiva | Workflow vocabulary that practitioners already know (control test, evidence request, issue, remediation, attestation). The reviews above are a warning about breadth: learning curve, setup and lack of guidance are their most frequent complaints. |

## 5. What this means for the redesign

The redesign should compete on **clarity and proof**, not on feature count. Every complaint above, and both new findings, are translated into requirements with measurable acceptance criteria in [REQUIREMENTS.md](REQUIREMENTS.md). Each requirement keeps the ID of the finding it came from, so the line from evidence to feature to test can be followed in both directions.
