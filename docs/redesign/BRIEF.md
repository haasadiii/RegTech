# Redesign brief

**Product owner:** Hamid Asadi (MSc Digital Transformation & FinTech, University of Luxembourg)
**Approved:** 16 December 2026
**How it was written:** the brief was drafted with an AI assistant and reviewed by the product owner. The product owner added the guardrails in section 2.

This is the brief that governs the redesign. Where any other document disagrees with it, the brief wins.

## 1. Brief

**Context.** RegTech DRCI is a Streamlit GRC application for a fictional Luxembourg fund management company, covering DORA, GDPR, the EU AI Act, CSSF, NIST CSF 2.0 and ISO/IEC 27001. It runs on a V2 assessment engine with evidence gates, a hash-chained audit trail and synthetic data.

**Authorship.**
- The product owner decides. Implementation follows those decisions.
- Material decisions are presented with options and trade-offs, and are recorded in [DECISIONS.md](DECISIONS.md) with the owner's reason.
- The disclosure "independent, AI-assisted portfolio project by Hamid Asadi" stays. Synthetic data is never presented as real.

**Evidence base.** There are three layers, kept separate:
1. Industry research from 2025–2026 (CUBE, Hyperproof, Onspring, IIA Pulse), with sample size, date, publisher and bias recorded.
2. Category complaints, treated as hypotheses and labelled Verified, Partly supported or Assumption.
3. Design standards: Nielsen's heuristics and WCAG 2.2 AA.

Every item is traced: finding → requirement → feature → acceptance test → status.

**Design direction.**
- Learn from public material only: clarity from Linear, Stripe, Ramp and Vercel; workflows from Vanta, ServiceNow IRM, Workiva and Optro (formerly AuditBoard).
- Create an original identity and copy no interface or asset.
- Avoid card overload, repeated layouts and decoration.

**Scope, in priority order.**
1. A "My work" home for five demo roles.
2. A record panel that shows why, the evidence, the owner, the next action and the calculation.
3. An executive view with at most five priorities.
4. Search, keyboard support, and import and export.
5. Consistency across the remaining pages.

**Boundaries.**
- Preserve the engine, scoring rules, evidence gates, regulatory references, disclosures and audit trail.
- Do not fabricate results or compliance claims.
- Keep Streamlit unless a documented benefit justifies a migration and the product owner approves it.

**Way of working.**
- Three phases, each on its own branch and pull request. The product owner merges.
- Phase 1 contains research, requirements and decisions only, with no UI code.

**Quality.**
- Existing tests and browser E2E checks must keep passing.
- New Playwright tests cover the role views, filters and drill-downs.
- Check accessibility and responsive layouts, and run at least three screenshot review cycles.
- Give every requirement a final status with linked evidence.
- Run a five-minute test for a hiring manager.

**Interview kit.** A one-page note in the product owner's voice.

## 2. Product owner's guardrails

- Ask the product owner only about material product, visual identity, architecture, methodology and release choices. Handle minor, reversible implementation decisions independently and document them.
- Create two genuinely distinct visual concepts for approval before implementing the final design.
- Aim for the craftsmanship of a premium modern SaaS product. Avoid default Streamlit aesthetics, generic AI styling, oversized typography, excessive borders, repetitive cards and unnecessary decoration.
- Derive evidence-confidence explanations from existing evidence states and validation rules. Never invent confidence percentages or unvalidated scoring systems.
- For aggregate KPIs, the filtered supporting records must be reachable within two clicks, with the underlying evidence directly accessible from each record.
- Keep automated navigation and accessibility checks separate from real human usability validation. Passing automated checks does not equal full WCAG compliance or proven user comprehension.
- Run all mutation and workflow tests against an isolated synthetic test workspace. Never modify the demonstration records during automated testing.
- Preserve the existing live application. Deliver the redesigned version as a reviewable preview before merging or deploying. No production deployment without the product owner's approval.
