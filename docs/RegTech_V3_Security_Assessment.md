# RegTech DRCI V3: Security Assessment

| | |
|---|---|
| **Scope** | Source code in `src/` and `app/`, dependencies (`requirements-lock.txt`), repository content, Docker image, application behaviour (upload, workflow, audit, API) |
| **Method** | Threat modelling (STRIDE, `docs/threat_model.md`), automated static analysis (bandit), dependency vulnerability audit (pip-audit), repository secret scan, abuse-case tests (pytest), browser tests (Playwright), manual code review of the security-relevant modules |
| **Date / environment** | 15 Dec 2026, development container (see the Test Execution Report §1) |
| **Assessor** | The author, with AI assistance. This is a self-assessment, **not an independent penetration test or certification**. |

## 1. Summary

The application is a **single-user / demonstration** GRC tool holding **synthetic data only**. For that context, the controls are appropriate:
- strict input validation;
- hardened uploads;
- parameterised SQL;
- output escaping;
- a tamper-evident audit trail;
- secure defaults (offline, no secrets, no error details, non-root container).

The main residual risks are architectural and are documented, not hidden:
1. **No authentication.** Roles are a labelled demonstration.
2. **The audit chain is tamper-evident, not tamper-proof.**
3. **No antivirus scanning of uploads.**

The application **must not be used with real or confidential data** without the measures in §6.

## 2. Automated check results (verification run of 15 Dec 2026)

| Check | Tool | Result |
|---|---|---|
| Static analysis | bandit 1.9.4 (`-r src app`, config `bandit.yaml`) | **0 open issues** across 9,162 LOC; 11 findings reviewed and annotated (`# nosec` with a justification comment), listed in §3 |
| Dependency vulnerabilities | pip-audit 2.10.1 on `requirements-lock.txt` | **45 packages, 0 known vulnerabilities** (advisory data as of the scan date) |
| Secrets | `scripts/secret_scan.py` (patterns for cloud and API keys, tokens, private keys, JWTs, credentials in URLs, and high-entropy assignments) | **156 tracked files, 0 findings** |
| Abuse-case tests | pytest (`tests/v3/`) | All passed (see the Test Execution Report): malicious uploads, path traversal, SQL injection, XSS, CSV injection, audit tampering, workflow bypass, API error handling |
| Container | Docker build and run | Runs as uid 10001; HEALTHCHECK healthy; no secrets baked in (the build CA is passed only as a BuildKit secret) |

The raw results are in `docs/verification/verification_results.json`.

## 3. Reviewed static-analysis findings

| Location | Bandit ID | Finding | Assessment |
|---|---|---|---|
| `src/regtech/v3/workspace.py` (`rows`) | B608 | SQL built with an f-string | Table is checked against an allow-list; WHERE/ORDER must fully match a strict regex (column names, `?`, AND/OR, comparison operators); values are bound. Injection tests pass. **Accepted.** |
| `src/regtech/v3/workspace.py` (`has_content`) | B608 | f-string SQL | Table names come from a code constant tuple; no user input. **Accepted.** |
| `src/regtech/database.py` | B608 | f-string INSERT | Table names are code constants; values bound. **Accepted.** |
| `src/regtech/excel_check.py` (×2), `src/regtech/v3/__main__.py` | B404/B603 | `subprocess` use | Fixed argument vectors (LibreOffice; Streamlit/uvicorn via `sys.executable`), no shell, no user-controlled program. **Accepted.** |
| `src/regtech/v3/__main__.py` | B310 | `urlopen` | Health probe; the scheme is now restricted to http/https (**fixed** during the assessment), and the URL is supplied by the operator. **Accepted.** |
| `src/regtech/v3/reports.py` | B406 | `xml.sax.saxutils.escape` import | Used to *escape* output for ReportLab; no XML is parsed. False positive. |
| `src/regtech/v3/reports.py` | B105 | "hardcoded password" | A result column named "Pass". False positive. |

## 4. Control review against the brief

| Requirement | Implementation | Evidence |
|---|---|---|
| Dependency vulnerability checks | pip-audit locally and in CI | §2 |
| Secret scanning | Repository scanner locally and in CI; `.env.example` contains no secrets; the app needs none | §2 |
| Secure input handling | pydantic models with closed vocabularies, bounds, date limits and text cleaning (control characters stripped, lengths capped); `extra="forbid"` on API bodies | `schemas.py`, tests |
| File upload protection | Allow-list (pdf, png, jpg, txt, csv, md, json, xlsx, docx); dangerous suffix anywhere in the name blocked; magic bytes; PDF active-content scan; macro-enabled and zip-slip/zip-bomb OOXML rejected; NUL/UTF-8/JSON checks; size limit (default 5 MB); content-addressed storage; path containment; SHA-256 integrity; mandatory synthetic confirmation | `evidence_store.py`, 33 tests, E2E W4 |
| SQL injection prevention | Bound parameters; allow-listed generic reads; API search in Python | tests |
| XSS prevention | `ui.esc()` for Markdown, `html.escape` in reports, `</`-safe JSON, CSP `default-src 'none'` in the standalone HTML, no user HTML rendered, SVG/HTML uploads blocked | tests |
| Sensitive information handling | Synthetic-only data; Streamlit `showErrorDetails = "none"`; API 500 without traceback; no telemetry (`gatherUsageStats = false`); offline mode; per-session workspaces for public demos | config, tests |
| Audit log integrity | SHA-256 hash chain, verification in UI, CLI and API; edit and delete detected | tests |
| Secure configuration defaults | The `app`/`api` CLI binds to 127.0.0.1 by default (Docker explicitly binds 0.0.0.0 inside the container); XSRF protection on; upload limit capped at 25 MB; JSON logs; non-root container; per-session mode in Docker | `.streamlit/config.toml`, `settings.py`, `Dockerfile` |
| Threat modelling | STRIDE with trust boundaries and abuse cases | `docs/threat_model.md` |
| Access control | **Not implemented.** Role switching is labelled as a demonstration in the UI, the API description and the docs; SoD is enforced on the names entered | `ROLE_NOTICE`, KNOWN_LIMITATIONS §5 |
| API hardening | Read-only; validated query parameters (pattern, length, bounds); consistent error envelope; `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` | tests |

## 5. Findings

| ID | Severity (for a real-data deployment) | Finding | Status |
|---|---|---|---|
| F-01 | High | No authentication or authorisation; anyone can act as any role | **Open by design** (demo). Documented in the UI and docs. |
| F-02 | Medium | Audit chain can be rewritten consistently by someone with write access to the database file | Open. Recommend external anchoring or WORM. |
| F-03 | Medium | No antivirus or content disarm for uploaded files | Open. Files are never executed or rendered inline; dangerous types are blocked. |
| F-04 | Low | No rate limiting or request throttling on the app or API | Open. Use a reverse proxy in any hosted deployment. |
| F-05 | Low | Per-session workspaces are not deleted automatically | Open. Operator clean-up is documented. |
| F-06 | Low | Dependencies are pinned, but not hash-pinned; the container image is not scanned | Open. |
| F-07 | Info | Swagger UI loads assets from a CDN (it does not work offline; it is a third-party asset load when online) | Open. The `/openapi.json` specification is available offline. |
| F-08 | Low | Health-probe CLI accepted any URL scheme | **Fixed** (http/https only). |

## 6. Conditions for any use beyond the synthetic demo
1. Place the application behind an identity provider (OIDC/SAML) and enforce roles server-side.
2. Anchor audit-chain heads externally and back up the workspace.
3. Add malware scanning and PDF sanitisation.
4. Use TLS termination, rate limits and request size limits at a reverse proxy.
5. Use hash-pinned dependencies, scan the image, and keep pip-audit in CI.
6. Carry out an independent penetration test and a data-protection review before processing personal data.
