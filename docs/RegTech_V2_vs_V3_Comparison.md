# RegTech DRCI: V2 vs V3 comparison

V3 **wraps** the V2 engine; it does not replace it. The V2 release is preserved as git tag `v2.0.0-baseline`, and its 95 regression tests run unchanged in V3. An empty V3 workspace reproduces the V2 headline results exactly. This is asserted by `tests/v3/test_v3_baseline_and_service.py`.

## 1. Capability comparison

| Area | V2 (baseline) | V3 Professional |
|---|---|---|
| Interface | CLI + static HTML report | Interactive Streamlit app (13 pages, light/dark, global filters and search, drill-down from every KPI) + V2 CLI + V3 CLI + read-only REST API |
| User input | Edit YAML files | Validated forms (pydantic) stored in a SQLite workspace; recalculation from **approved** inputs only |
| Control assessment | 4 dimensions, gates | The same, plus **5 explicit states**, decision trace, test procedures, sampling, exceptions, draft → independent review, history |
| Evidence | YAML register | Functional register: uploads with validation, SHA-256, versions, review with SoD, expiry monitoring, integrity verification, synthetic samples |
| Audit trail | Run manifest (hashes of inputs and outputs) | Same, plus an append-only **hash-chained** event log with verification in UI, CLI and API |
| Risk | Demonstrated / prudent / asserted residual, sensitivity | Same, plus a **scenario simulator** (8 templates, treatments, appetite/tolerance overrides) labelled HYPOTHETICAL, and governed reassessment and appetite workflows |
| Remediation | Enforced workflow on YAML updates | Interactive workflow with closure gates (accepted evidence, independent retest by the tester, different approver, Effective control), board progress, what-if |
| DORA | Requirement mapping | Workspace: incident classification (RTS 2024/1772), deadlines (RTS 2025/301), incident workflow, RTO/RPO, testing, contracts, exit, concentration, dependency map, illustrative RoI export |
| Third parties | Tiering, due diligence, RFI, RFP matrix | Interactive vendor workspace, bidder entry, weight sensitivity, knock-out **and** critical-floor disqualification before ranking, vendor reports |
| AI governance | 5 AI Act requirements | AI inventory (5 fictional systems), rule-based screening with documented steps and application dates (as amended by Reg. 2026/1744), literacy, AI incidents, change history |
| Regulatory verification | 50 official, 12 secondary-only, 31 pending, 18 ISO, 2 internal | **93 official**, 0 secondary-only, 0 pending, 18 ISO (not verified, licence required), 2 internal; 71 anchored quotations; source register; change register (6 entries) |
| Excel | 29 sheets, Reconciliation sheet | 52 sheets: the 29 V2 sheets plus V3 Read Me, 21 V3 sheets and a V3 Reconciliation sheet (LibreOffice recalculated) |
| SQL | 11 queries | 15 queries (11 V2 + 4 V3), reconciled with Python |
| Reports | HTML, executive report (MD), CSV | Plus a standalone interactive HTML, executive PDF, 9 Markdown reports, vendor reports and a manifest with SHA-256 |
| Tests | 95 | 95 V2 (unchanged) + V3 suites (service, security, workflows, DORA, vendors, AI, reports, API, Streamlit pages), plus 27 browser E2E checks |
| Security | Not assessed | Threat model, security assessment, bandit, pip-audit, secret scan, upload hardening, XSS and CSV-injection guards |
| Deployment | `pip install -e .` | Lockfile, Dockerfile (verified), CI workflow (not run on GitHub), Makefile, `.env.example`, health check, reset |

## 2. Results at the assessment of record (synthetic, 14 Dec 2026)

| Indicator | V2 | V3 (empty workspace) | Note |
|---|---|---|---|
| Applicable requirements met | 44 / 111 | 44 / 111 | Identical (same engine) |
| Legal and supervisory requirements met | 38.2 % | 38.2 % | V3 adds the source-type split on the dashboard |
| Unable to conclude / gate-limited | 8 / 26 | 8 / 26 | Identical |
| Key controls failed | 3 / 15 | 3 / 15 | Identical |
| Controls "Effective" | 27 (V2 *assessed effectiveness*) | **23** (V3 *state*) | See §3 |
| Risks above appetite (demonstrated) | 10 / 20 | 10 / 20 | Identical |
| Average inherent → residual | 11.25 → 5.62 | 11.25 → 5.62 | Identical |
| Remediation actions / P1 | 34 / 13 | 34 / 13 | Identical |
| References verified on official sources | 50 | 93 | V3 verification work |

## 3. Why "Effective" differs (27 vs 23)

V2's *assessed effectiveness* describes how well a control operates. The V3 **state** also enforces the evidence dimension, with this precedence:

> Ineffective > Insufficient evidence > Not tested > Partially effective > Effective

So a control is "Effective" only if it was tested and its evidence is sufficient.

Four controls that V2 rates as operating effectively have insufficient evidence (for example, outdated evidence). V3 shows them as **Insufficient evidence**, so the dashboard cannot present them as effective.

Cross-tabulation (V2 assessed effectiveness → V3 state), computed from the engine output:

| V2 assessed effectiveness | V3 state | Controls |
|---|---|---|
| Effective | Effective | 23 |
| Effective | Insufficient evidence | 4 |
| Partially effective | Partially effective | 4 |
| Partially effective | Insufficient evidence | 1 |
| Partially effective | Not tested | 1 |
| Not demonstrated | Insufficient evidence | 2 |
| Ineffective | Ineffective | 2 |
| Weak | Ineffective | 10 |

This does not change any requirement conclusion: the V2 gates already used the evidence dimension. It changes only how control status is *displayed and counted*.

## 4. What did not change
- The gate order, gate thresholds, residual formula, appetite and tolerance bands, untested credits (0 / 0.5 / 1.0), remediation transitions and TPRM rules (`config/methodology.yaml`).
- The synthetic dataset of record. V3 inputs live in a separate workspace and can be reset at any time.

## 5. New methodology in V3 (author's choices, documented)
- Five-state control display precedence (§3).
- The vendor **critical floor**: a weighted criterion scored 0 disqualifies the bidder, in addition to the RFP knock-out questions.
- The spend HHI as an illustrative concentration indicator. DORA prescribes no index.
- Simulator treatments: Transfer reduces only the financial impact dimension; Avoid sets likelihood to 1; Accept changes no score.
- DORA classification and deadlines implemented from RTS 2024/1772 and RTS 2025/301. Recurring incidents and bank holidays are not modelled.
