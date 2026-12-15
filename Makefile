# RegTech DRCI — V2 engine targets (unchanged) + V3 application targets.
PY ?= python3
export PYTHONPATH := src:app

.PHONY: help install validate run summary sql verify-excel test start api build demo reset verify-audit security docker docker-run clean
help:
	@echo "make install | start | api | test | build | demo | reset | verify-audit | security | docker | docker-run"

install:      ; $(PY) -m pip install -r requirements-lock.txt && $(PY) -m pip install -r requirements-dev.txt
# ---- V2 baseline engine (preserved)
validate:     ; $(PY) -m regtech validate
run:          ; $(PY) -m regtech run
summary:      ; $(PY) -m regtech summary
sql:          ; $(PY) -m regtech sql
verify-excel: ; $(PY) -m regtech verify-excel
# ---- V3
start:        ; $(PY) -m regtech.v3 app
api:          ; $(PY) -m regtech.v3 api
test:         ; $(PY) -m pytest -q
build:        ; $(PY) -m regtech.v3 build
demo:         ; $(PY) -m regtech.v3 demo
reset:        ; $(PY) -m regtech.v3 reset
verify-audit: ; $(PY) -m regtech.v3 verify-audit
security:
	$(PY) -m bandit -q -r src app -c bandit.yaml
	$(PY) -m pip_audit -r requirements-lock.txt --progress-spinner off
	$(PY) scripts/secret_scan.py
docker:       ; docker build -t regtech-drci-v3:3.0.0 .
docker-run:   ; docker run --rm -p 8501:8501 regtech-drci-v3:3.0.0
clean:        ; rm -rf outputs .pytest_cache
