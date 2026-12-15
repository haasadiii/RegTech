# Installation, deployment and reset

All commands run from the repository root. The release was verified on CPython 3.13 only (`pyproject.toml` declares Python ≥ 3.10; older versions were not tested).

## 1. Local Python (verified)

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-lock.txt
pip install -r requirements-dev.txt   # tests and security tools (optional)
```

One-command start of the application on http://localhost:8501:

```bash
PYTHONPATH=src:app python -m regtech.v3 app
```

`make start` does the same (and `make api`, `make test`, `make build`, `make demo`, `make reset`, `make security`).

Other commands:

| Command | Purpose |
|---|---|
| `python -m regtech.v3 api` | Read-only REST API on http://localhost:8000 (OpenAPI JSON at `/openapi.json`, Swagger UI at `/docs` when online) |
| `python -m regtech.v3 build` | Generate every output into `outputs/v3/` plus `manifest.json` (SHA-256 of every file) |
| `python -m regtech.v3 demo` | Load the guided demo workflow into an empty workspace |
| `python -m regtech.v3 reset` | **Clean reset**: delete the workspace database and stored evidence (back to the V2 assessment of record) |
| `python -m regtech.v3 verify-audit` | Verify the hash-chained audit log |
| `python -m regtech.v3 health [--url …]` | Exit 0 if the app (or API) answers its health endpoint |
| `python -m regtech run` | Original V2 pipeline (unchanged) |
| `python -m pytest -q` | Full test suite |
| `tests/e2e/run_e2e.sh` | Browser E2E workflows (needs Node.js and Playwright with Chromium) |

**Offline mode** is the default (`REGTECH_OFFLINE=1`). The application never calls the network. The seeded demonstration data lives in `data/` and is loaded automatically; the guided demo adds one complete remediation workflow on top.

**Configuration**: see `.env.example`. Export the variables in your shell or pass the file to Docker with `--env-file`. No secrets are required.

## 2. Docker (verified in the development container)

```bash
docker build -t regtech-drci-v3:3.0.0 .
docker run --rm -p 8501:8501 regtech-drci-v3:3.0.0                       # application
docker run --rm -p 8000:8000 regtech-drci-v3:3.0.0 api --host 0.0.0.0    # API
```

- The image runs as a non-root user and defines a `HEALTHCHECK` (Streamlit `/_stcore/health`).
- `REGTECH_WORKSPACE_MODE=per_session` is preset, so each browser session gets its own throw-away workspace.
- For persistence, mount a volume on `/app/var`.
- Behind a TLS-intercepting proxy, pass its CA as a build secret: `docker build --secret id=pipca,src=/path/ca.crt …`. The secret is not stored in the image.
- If Docker Hub rate-limits anonymous pulls (HTTP 429), use the official mirror of the same base image: `docker build --build-arg BASE_IMAGE=public.ecr.aws/docker/library/python:3.13-slim …`. The verified build in the test report used this mirror for that reason.
- LibreOffice is not in the image. In-container builds therefore report the Excel recalculation as "skipped".

## 3. Continuous integration

`.github/workflows/ci.yml` installs LibreOffice and runs:
- the V2 pipeline (validate, run, Excel recalculation), the test suite and the V3 build;
- bandit, pip-audit and the secret scan;
- a Docker build with a health-endpoint smoke test.

The workflow runs on GitHub on every push to `main` and on every pull request. It also checks linting and formatting with ruff.

## 4. Low-cost demonstration hosting

The offline dashboard (synthetic data) is published on GitHub Pages at <https://haasadiii.github.io/RegTech/> by `.github/workflows/pages.yml`. The full interactive application runs on Streamlit Community Cloud at <https://regtech-rgsfprpkryaxwvwgpazcbg.streamlit.app/>, in per-session mode. To host it elsewhere, these are suitable low-cost options:

| Option | Notes |
|---|---|
| Streamlit Community Cloud | Free tier, deploys from a public GitHub repository. Set `REGTECH_WORKSPACE_MODE=per_session` as a secret/env setting. `requirements.txt` is used. |
| Hugging Face Spaces (Docker) | The free CPU tier can run the Dockerfile as is (port 8501). |
| Any container host (Fly.io, Render, Azure Container Apps, Cloud Run) | Use the Docker image. Configure scale-to-zero to avoid cost and keep per-session workspaces. |

### Streamlit Community Cloud

The app adds `src/` to the import path itself, so no `PYTHONPATH` is needed.

1. Sign in at <https://share.streamlit.io> with your GitHub account and choose **Create app**, then **Deploy a public app from GitHub**.
2. Repository `haasadiii/RegTech`, branch `main`, main file path `app/streamlit_app.py`.
3. Under **Advanced settings**, choose Python 3.13 and add this line to **Secrets**:
   ```toml
   REGTECH_WORKSPACE_MODE = "per_session"
   ```
4. Deploy. Dependencies come from `requirements.txt`.

Before publishing:
1. Keep per-session mode on.
2. Schedule deletion of `var/sessions/`.
3. Add a banner linking to `KNOWN_LIMITATIONS.md`.
4. Remember that there is **no authentication**: the demo must only ever hold synthetic data.

## 5. Reset and cleanup

- **Application:** Audit trail & admin page → type `RESET` → *Reset workspace*. The reset itself is recorded in the new audit log.
- **CLI:** `python -m regtech.v3 reset`.
- **Everything generated:** `make clean` (removes `outputs/`), and delete `var/` to remove the workspace, evidence and per-session folders.
