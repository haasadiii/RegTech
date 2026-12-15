# Architecture decision: keep Streamlit for the redesign

Status: **Proposed**. Awaiting the product owner's approval as decision D-03 in [DECISIONS.md](DECISIONS.md).
Date: 16 December 2026

## Question

Can the redesign meet its requirements in Streamlit, or does it need a separate frontend, such as React or Next.js on top of the existing FastAPI?

## What the redesign needs, and what Streamlit 1.68 offers

Every capability below was checked against the installed Streamlit 1.68.0.

| Need (requirement) | Streamlit 1.68 | Assessment |
|---|---|---|
| Record panel beside the list (R-01, R-02) | `st.dialog(..., position="right")` opens a full-height sheet from the right edge (checked in a test app on 16 Dec 2026). Its width can be set in pixels. `st.dataframe(on_select=...)` gives row selection. | Feasible. The panel is modal, not a permanent split view. |
| Role homes and queues (R-04 to R-06) | Pages, keyed containers, `st.fragment` for partial reruns. | Feasible. |
| Deep links to a record | `st.query_params` | Feasible. A URL can open a specific record. |
| Keyboard support (R-10) | `st.button(..., shortcut=...)`. Native focus order for widgets. | Partly. A full command palette (Ctrl/⌘K with fuzzy search over everything) would need a custom component. |
| Premium visual design (guardrails) | Theme configuration, self-hosted fonts, CSS on stable keyed-container classes (`st-key-*`). | Feasible, with care. CSS that targets Streamlit's internal markup can break on upgrades, so the version is pinned and visual regression screenshots are kept. |
| Downloads and imports (R-11, R-12) | `st.download_button`, `st.file_uploader` with the existing upload validation. | Feasible. |
| Performance | The whole script reruns on every interaction, which the engine snapshot cache already reduces. | Acceptable for a portfolio demo. A large real deployment would feel slower than a single-page app. |

## Options

| | A. Keep Streamlit (recommended) | B. React/Next.js on the existing FastAPI |
|---|---|---|
| Effort | Redesign the 13 existing pages and add role homes. Weeks of part-time work. | Rebuild every page, state handling, file uploads, the role switch, tests and hosting. Several times the effort. |
| Risk to existing features | Low. Same service layer, the existing 243 tests and the 28 E2E checks stay valid. | High. Every workflow must be rebuilt and re-verified. |
| Ceiling on interaction quality | Medium. No permanent split pane, limited shortcuts. | High. Full control. |
| Hosting | Free Streamlit Community Cloud, already live. | Two services (frontend and API) to host and secure. |
| Portfolio story | "I made deliberate design decisions inside a framework's limits." | "I built a full-stack app", but the time would go into plumbing rather than GRC substance. |

## Recommendation

**Keep Streamlit.** None of the requirements is blocked. The two that are only partly met (a permanent split view and a full command palette) are interaction refinements. They are not what a financial-services hiring manager will judge in five minutes. The FastAPI layer already exists, so a future migration stays possible and nothing in this redesign closes it off.

Mitigations:
- Pin the Streamlit version.
- Restrict CSS to keyed containers and theme settings.
- Keep screenshot-based visual regression checks.
- Record every limitation that affects a requirement as "Partly met because of the framework", not as "Done".
