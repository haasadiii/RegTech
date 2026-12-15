# Case study — RegTech DRCI: evidence-gated ICT risk & compliance assessment

**Hamid Asadi** · Master's in Digital Transformation and FinTech, University of Luxembourg · Target roles: Digital Security & Compliance · Technology Risk · IT Audit · RegTech

> Portfolio project using **synthetic data for a fictional Luxembourg fund manager**. It claims no legal compliance, audit assurance or real-world control testing.

## The problem
A Luxembourg UCITS management company and AIFM must meet DORA (applicable since 17 January 2025), the GDPR, the phased EU AI Act and CSSF circulars, and it uses NIST CSF 2.0 and ISO/IEC 27001 as its control language. In practice these assessments live in disconnected spreadsheets: obligations are copied by hand, conclusions are averaged, and nobody can show *why* a requirement is "compliant". I built a reproducible tool that turns obligations, controls, evidence and risks into **traceable conclusions**.

## What I built
* **Obligations as data:** 113 requirements (DORA 36, NIST CSF 2.0 36, GDPR 11, AI Act 5, ISO 27001 18, CSSF 5, internal 2). Each has a cited article, an official URL, a paraphrased summary, an applicability rationale, a control objective, evidence, owner and frequency. Legal, Level 2, supervisory, voluntary and internal sources are labelled separately, and every control mapping is marked illustrative.
* **Control assessment in four dimensions:** maturity (0–5), operating basis (demonstrated / not tested), assessed effectiveness and evidence sufficiency, plus demonstrated, prudent and asserted scores.
* **Gated conclusions:** a failed key control makes a requirement Non-compliant whatever the average. With no demonstrated assurance, the result is *Unable to conclude*. Evidence, testing and deficiency caps can only lower a result.
* **ICT risk engine:** 20 scenarios in 9 categories; inherent → residual on three bases; appetite and tolerance from a Board statement; a calculation trace for every risk; a sensitivity sweep and a ranking of which untested controls to test first.
* **Remediation tracker:** 34 actions covering all 118 gaps, each with a root-cause hypothesis, action plan, owner, deadline, independent retest, closure evidence and approval. The workflow rules are enforced in code, and every action is honestly shown as Open.
* **Third-party risk:** provider tiering and assurance scoring, 10 due-diligence checks ("not evidenced" rather than assumed), a 28-question RFI bank and a weighted RFP matrix with knock-outs.
* **Deliverables:** self-contained HTML dashboard, Excel working papers whose formulas reconcile to the engine (recalculated with LibreOffice), SQLite with 11 standalone SQL queries, 5 generated policies, an executive report, and 95 automated tests.

## What it found (synthetic entity)
* 44 of 111 applicable requirements are fully met; 8 cannot be concluded; 26 conclusions were set or capped by a gate.
* 3 of 15 key controls failed: standing privileged access, DORA Art. 30 contract clauses, and the Art. 29 concentration assessment.
* 10 of 20 risks are above appetite when only demonstrated controls count, against 7 if management's assertions were accepted. Testing three controls (CTL-CLD-02, CTL-BCM-04, CTL-AST-02) would clear three breaches.
* The AI document-processing vendor is the weakest Tier 1 provider: due diligence after go-live, no exit plan, and no transfer impact assessment for a US fail-over.

## Responding to independent review
An independent reviewer reproduced V1 (46 tests, 13 deterministic outputs) and found that **DORA-09-4D, GDPR-32 and ISO-A.8.24 were reported as compliant despite outdated evidence**. The cause was methodological: V1 multiplied an average by an evidence factor, so strong controls could hide stale evidence. In V2 I:

1. replaced averaging with ordered gates and separated the four control dimensions;
2. made residual risk give no credit to untested controls, keeping the old results as a sensitivity view;
3. re-implemented V1 inside V2 and proved it matches V1's published outputs, so every change can be explained (12 conclusions changed: 4 downgraded, 8 now unable to conclude, none upgraded).

The three findings are now Partially compliant, Partially compliant and Unable to conclude. A test shows that refreshing the outdated evidence alone restores DORA-09-4D.

## Regulatory rigour
I checked current status before coding: the AI Act as amended by Regulation (EU) 2026/1744 (Annex III high-risk duties deferred to 2 December 2027); the GDPR "Digital Omnibus" (proposal only, not law); and the post-DORA CSSF circulars (20/750 now applies only to non-DORA entities; 22/806 to non-ICT outsourcing). Each reference carries a verification status: 50 confirmed on official sources, 12 on secondary reproductions, 31 still awaiting a paragraph check, 18 ISO numbers that cannot be checked without a licence. Ten legal interpretations are logged separately, for example whether a regulated depositary bank can really be exempted from DORA exit planning.

## Skills shown
DORA ICT risk management and third-party risk · control design vs operating-effectiveness testing · evidence sufficiency · risk appetite design · GDPR and AI Act governance · audit trail and reproducibility · Python, SQL, Excel modelling and test automation.

**Stack:** Python 3.10+, PyYAML, openpyxl, SQLite, pytest, LibreOffice (recalculation check), vanilla HTML/CSS/JS.
