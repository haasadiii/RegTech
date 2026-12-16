# Threat model: RegTech DRCI V3 (STRIDE)

**Scope:** the Streamlit application, the FastAPI API, the SQLite workspace, the evidence file store and generated exports, in two deployment modes:
- **local single-user** (`REGTECH_WORKSPACE_MODE=shared`, bound to 127.0.0.1)
- **public demonstration** (`per_session`, Docker)

**Assets:**
- integrity of assessment conclusions and the audit trail
- integrity and confidentiality of uploaded evidence
- availability of the demo
- the author's reputation (no misleading claims)

**Assumptions:**
- the data is synthetic
- there is no authentication (documented)
- the host OS and container runtime are trusted

## Data flow and trust boundaries

```
Browser ──(TB1: HTTP, untrusted input)──> Streamlit server ──> service layer ──> SQLite workspace / evidence store
API client ──(TB1)──> FastAPI (read-only + stateless calculators) ──> service layer (read)
Operator ──(TB2: shell)──> CLI (build / reset / demo / verify-audit) ──> files under var/ and outputs/
Exports ──(TB3: files opened elsewhere)──> Excel / browser / PDF reader
```

## STRIDE analysis

| # | Threat | Where | Mitigation in code | Residual risk / status |
|---|---|---|---|---|
| S1 | **Spoofing**: anyone selects "Reviewer" or "Administrator" | Role selector (Settings menu) | Labelled in the UI, the API and the docs as a *demonstration feature, not a security boundary* (`ROLE_NOTICE`); SoD checks compare the names entered | **Accepted for the demo.** A real deployment needs SSO/OIDC and server-side role mapping. |
| S2 | Spoofed actor names in the audit log | All writes | Names are cleaned and length-limited; every write is chained in the audit log | Accepted (same root cause as S1) |
| T1 | **Tampering**: editing or deleting audit events in SQLite | `audit_log` | SHA-256 chain over the previous hash plus the canonical event; `verify-audit`, the Audit page and the API endpoint detect the first broken link (tested for edit and delete) | Whole-chain rewrite by someone with file access is not detected (no external anchor). Documented. |
| T2 | Tampering with stored evidence files | Evidence store | SHA-256 recorded at upload; integrity check per file and on download; content-addressed names | Detected, not prevented (tested) |
| T3 | **SQL injection** | Workspace reads, API search | All values bound with `?`; generic `rows()` restricted to allow-listed tables and a strict clause regex; API search filters in Python, not SQL | Tested with injection strings (workspace and API) |
| T4 | Path traversal through file names | Upload | Storage name is `<EVD-ID>/v<n>_<sha12><ext>`; the original name is kept only as escaped metadata; `path_for` enforces containment; evidence IDs are pattern-checked | Tested (`../`, `..\`, absolute and drive paths) |
| T5 | Back-dating or out-of-order workflow events | Remediation, incidents, tests | Dates bounded by the assessment date; events must follow the previous event; transitions are enforced (V2 workflow engine + V3 checks) | Tested |
| T6 | Closing findings without evidence or approval | Remediation | `Ready for retest` needs ACCEPTED evidence for the same control dated after opening; `Retest passed` needs an approved independent test recorded by that tester; `Closed` needs a different approver and an Effective control on a demonstrated basis | Tested end to end (`seed_demo`) |
| R1 | **Repudiation** of decisions | All workflows | Append-only audit events with actor, role, timestamp and details; exportable as JSON lines | Actor identity is not authenticated (S1) |
| I1 | **Information disclosure**: real confidential documents uploaded to a public demo | Evidence upload | Mandatory "synthetic material" confirmation; bundled synthetic samples so uploading is never required; per-session workspaces in the demo; size limits | Users can still ignore the warning. The public demo should be reset regularly. |
| I2 | Stack traces or internals shown to users | UI, API | `showErrorDetails = "none"`; `run_action` shows validation messages only; the API returns a uniform error envelope with no traceback | Tested (error envelope) |
| I3 | Secrets in the repository | Repo | No secrets are needed; `.env.example` holds none; secret scan in CI | 0 findings at release |
| I4 | **XSS** through user text rendered as Markdown/HTML | UI, HTML report, vendor report | `ui.esc()` escapes HTML and Markdown control characters; `html.escape` in reports; embedded JSON is `</`-safe; CSP `default-src 'none'` in the standalone HTML | Tested (`</script>` payload, Markdown links) |
| I5 | **CSV/formula injection** in exports | CSV, RoI zip | Cells starting with `= + - @ \t \r` are prefixed with `'` | Tested |
| D1 | **Denial of service**: oversized or decompression-bomb uploads | Upload | Size limit (default 5 MB, max 25 MB); OOXML zip checks (50 MB uncompressed, ratio ≤ 100) | Tested. No rate limiting. |
| D2 | Expensive recomputation | Snapshot | Results cached per workspace revision; one engine run takes about 0.1–0.6 s | No request throttling (demo scale) |
| E1 | **Elevation**: malicious file content executed | Upload, download | Extension allow-list plus a dangerous-suffix block (anywhere in the name); magic-byte match; PDF active-content scan; macro-enabled OOXML rejected; downloads served as attachments; no file is ever executed or rendered as HTML | No antivirus. Documented. |
| E2 | Container breakout or privilege | Docker | Non-root user (uid 10001); minimal slim image; no secrets in the image (the build CA is passed only as a BuildKit secret) | Image scanning not performed |
| E3 | Supply-chain compromise | Dependencies | Pinned top-level requirements plus a full lockfile; `pip-audit` in CI | Hash-pinning (`--require-hashes`) not used |

## Abuse cases tested automatically
`tests/v3/test_v3_evidence_and_audit.py`, `test_v3_reports_api.py`, `test_v3_workflows.py` and `test_v3_app.py` cover:
- 18 malicious or malformed uploads and the size limit
- 5 path-traversal names
- audit-chain edits and deletions
- 3 SQL-injection clauses and 5 API search payloads
- XSS through evidence titles and Markdown
- CSV formula injection
- illegal workflow transitions and back-dating
- SoD violations
- malformed JSON and the API error envelope

## Recommendations before any real-data use
1. Put the application behind an identity provider and map roles server-side.
2. Anchor the audit-chain head externally (for example a signed daily digest) or use WORM storage.
3. Add antivirus scanning and PDF sanitisation for uploads.
4. Add rate limiting and request size limits at a reverse proxy.
5. Use hash-pinned dependencies and container image scanning.
