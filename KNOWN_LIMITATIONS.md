# Known limitations: RegTech DRCI V3

This file lists what the project does **not** do, or does only partly. Read it before you rely on any output. Everything here is a fact about the delivered code and data, not a plan.

## 1. Nature of the project
- **Synthetic data.** The entity, systems, people, tests, evidence, incidents, vendors, bidders and AI systems are fictional. Ardenne Crest Fund Management S.A. does not exist. No result describes a real organisation.
- **Not an audit, certification or legal advice.** Conclusions come from documented rules applied to synthetic inputs. They are not an audit opinion, an ISAE/ISAE-type report, a certification or a legal interpretation.
- **Independent portfolio project.** It is not affiliated with, reviewed or endorsed by any consulting firm, supervisor or standards body.
- **AI-assisted development.** The code and documents were produced with AI assistance under the author's direction. Treat them as a portfolio work product that still needs review.

## 2. Regulatory content
- **ISO/IEC 27001:2022 (18 references).** Only clause numbers and the author's own topic labels are used. Nothing was verified against the licensed text, and no ISO text is reproduced.
- **GDPR.** Verified against the Official Journal text of Regulation (EU) 2016/679. Corrigenda were not checked separately.
- **CSSF circulars.** Applicability was checked on the CSSF web pages (titles, dates, amendments). Five circular PDFs were not re-read paragraph by paragraph in V3.
- **V2 data anomaly.** Some V2 records carry `checked_on: 2026-12-15`. That is the V2 release date and is kept as found. V3 verification dates are recorded separately in `data/regulatory/verification_v3_checks.yaml`.
- **Interpretations.** Ten V2 interpretations and the V3 changes CHG-01…06 are the author's reading. Items marked "unresolved" stay unresolved.
- **AI Act.** The tool uses the text as amended by Regulation (EU) 2026/1744 (Art. 4 replaced, Art. 113 application dates, Art. 111(4) transition). Other pending proposals are not modelled. The screening covers Art. 5, Art. 6(1)–(3), Annex III, Art. 26 and Art. 50. It does not cover GPAI-model obligations (Chapter V), the scope of Art. 27, Art. 86 or national rules.
- **Regulatory change register.** It contains six verified entries. It is not a horizon-scanning feed, and the application never fetches anything from the internet (offline by design).

## 3. Methodology
- **Ordinal scores.** Likelihood, impact and residual scores are ordinal expert judgements (1–25). They are not calibrated probabilities or loss estimates. Multiplying ordinal scales is a convention, not a measurement.
- **Residual formula.** `rL = 1 + (L−1)(1 − CE × 0.8)` uses a fixed 80 % maximum reduction from `config/methodology.yaml`. That parameter is a design choice and is not empirically derived.
- **Concentration index.** The spend Herfindahl–Hirschman index (HHI) is an illustrative indicator chosen by the author. DORA prescribes no index.
- **Vendor critical floor.** A score of 0 on any weighted criterion disqualifies a bidder. This V3 rule is the author's own and sits alongside the RFP knock-out questions.
- **Weights and thresholds** (RFP weights, appetite and tolerance, gate thresholds) are illustrative synthetic Board decisions.

## 4. DORA module
- **Incident classification** implements the RTS (EU) 2024/1772 Art. 8(1) logic with the Art. 9 thresholds. It does **not** model recurring incidents (Art. 8(2)) or the analysis for significant cyber threats.
- **Reporting deadlines** follow the RTS (EU) 2025/301 Art. 5. The weekend rule moves a deadline to noon on the next working day. **Bank holidays are not modelled**, and the exemption of certain entity types from the weekend relief is not checked.
- **No submission.** The tool never submits anything to the CSSF, the CNPD or any authority. Every deadline row says "Not submitted by this tool (illustrative)".
- **Register of Information export.** The export is *illustrative*. Its columns are descriptive names inspired by templates B_01.01, B_02.01, B_05.01, B_06.01 and B_07.01 of the ITS (EU) 2024/2956. They are **not** the official data-point codes, and the export is **not** validated against the ESA data point model, taxonomy or XBRL-CSV rules.
- **No feeds.** RTO/RPO, testing and exit data come from synthetic YAML registers. There are no system integrations.

## 5. Application and security
- **No authentication.** The role selector (Assessor, Reviewer, Risk Committee, Administrator) is a **demonstration feature, not a security boundary**. Segregation-of-duties rules are enforced on the *names entered* (for example, the reviewer must differ from the tester), and anyone can type any name. Do not expose a writable instance to untrusted users with real data.
- **Public demo mode.** `REGTECH_WORKSPACE_MODE=per_session` gives every browser session its own throw-away workspace. Sessions are not cleaned up automatically: the `var/sessions/` folders stay until the operator deletes them.
- **The audit log is tamper-evident, not tamper-proof.** Each event is hash-chained (SHA-256), so editing or deleting an event is detected by `verify-audit`. Someone with write access to the SQLite file could still rewrite the whole chain consistently. There is no external anchoring, HMAC key or WORM storage.
- **The API is read-only and unauthenticated.** It has no rate limiting. Its stateless calculators (scenario, incident classification, AI screening) write nothing.
- **Swagger UI offline.** The Swagger UI (`/docs`) loads its JavaScript and CSS from a CDN (FastAPI default), so it does not render offline. The `/openapi.json` specification and the endpoints themselves work offline.
- **Upload security.** Uploads pass an allow-list, magic-byte checks, size limits, an active-content scan for PDFs, a macro and zip-bomb check for OOXML files, and UTF-8 and JSON checks. There is **no antivirus scanning**, and PDFs are not sanitised or re-rendered.
- **Dependency scanning** (`pip-audit`) reflects the advisory databases on the scan date only.

## 6. Reports and verification evidence
- **LibreOffice, not Excel.** Workbook formulas were recalculated with **LibreOffice Calc (headless)**, not Microsoft Excel. No Excel validation is claimed.
- **No Excel check in Docker.** The Docker image does not include LibreOffice, so a build inside the container reports the Excel recalculation as "skipped".
- **PDF rendering.** PDFs are produced by a small Markdown-to-ReportLab renderer. Without DejaVu fonts it falls back to Helvetica and replaces some typographic characters.
- **Screenshots** are real captures of the running application (headless Chromium in a Linux container). Fonts and rendering may differ on other systems.
- **Performance figures** were measured once, in one cloud container (see the Test Execution Report). They are indicative only, not benchmarks.

## 7. Deployment
- **Docker.** The image was built and run in the development container. The image was not published to any registry.
- **No hosting.** No cloud deployment exists. `docs/DEPLOYMENT.md` describes low-cost hosting options, none of which was used.
- **CI not run.** The GitHub Actions workflow is included but has **not been executed on GitHub**, because nothing was pushed or published.
