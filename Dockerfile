# syntax=docker/dockerfile:1
# RegTech DRCI V3 — Streamlit application (default) or REST API.
#   docker build -t regtech-drci-v3:3.0.0 .
#   docker run --rm -p 8501:8501 regtech-drci-v3:3.0.0                         # app  -> http://localhost:8501
#   docker run --rm -p 8000:8000 regtech-drci-v3:3.0.0 api --host 0.0.0.0      # API  -> http://localhost:8000/docs
# The image is self-contained and works offline. LibreOffice is NOT included, so the in-container
# workbook build skips formula recalculation (reported as "skipped"); run `make build` on a host with LibreOffice for that check.
# BASE_IMAGE may point at an official mirror of the same image, e.g. when Docker Hub rate-limits anonymous pulls:
#   docker build --build-arg BASE_IMAGE=public.ecr.aws/docker/library/python:3.13-slim -t regtech-drci-v3:3.0.0 .
ARG BASE_IMAGE=python:3.13-slim
FROM ${BASE_IMAGE}

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/app/src:/app/app REGTECH_ROOT=/app REGTECH_OFFLINE=1 REGTECH_LOG_JSON=1 \
    REGTECH_WORKSPACE_MODE=per_session

WORKDIR /app
COPY requirements-lock.txt ./
# Optional build secret "pipca": a CA bundle for builds behind a TLS-intercepting proxy. It is mounted only for
# this step and is NOT stored in the image:  docker build --secret id=pipca,src=/path/to/ca.crt ...
RUN --mount=type=secret,id=pipca,required=false \
    if [ -s /run/secrets/pipca ]; then export PIP_CERT=/run/secrets/pipca; fi; \
    pip install -r requirements-lock.txt

COPY pyproject.toml README.md LICENSE ./
COPY .streamlit ./.streamlit
COPY config ./config
COPY data ./data
COPY sql ./sql
COPY templates ./templates
COPY src ./src
COPY app ./app
COPY docs/deliverables ./docs/deliverables

RUN useradd --create-home --uid 10001 appuser && mkdir -p /app/var /app/outputs && chown -R appuser /app/var /app/outputs
USER appuser

EXPOSE 8501 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD ["python", "-m", "regtech.v3", "health"]
ENTRYPOINT ["python", "-m", "regtech.v3"]
CMD ["app", "--address", "0.0.0.0"]
