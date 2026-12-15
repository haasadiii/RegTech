"""RegTech DRCI V3 — FastAPI interface (read-only analytics + stateless calculators).

Why an API: lets other tools (a BI dashboard, a GRC system, a notebook) consume the same
evidence-gated results as the UI without re-implementing the methodology.

Design decisions:
* READ-ONLY for the assessment workspace. There is no authentication in this portfolio
  project, so the API exposes no endpoint that changes assessment data; workflow changes
  happen in the UI (whose role switch is explicitly a demonstration feature).
* Stateless calculators (scenario simulation, DORA incident classification, AI Act screening)
  validate their input with the same pydantic models as the UI and never persist anything.
* One error format for every failure: {"error": {"code", "message", "details"}}.

Run:  uvicorn regtech.v3.api:app --port 8000   (OpenAPI docs at /docs, schema at /openapi.json)
"""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from typing import Any, Literal, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import V3_VERSION
from .ai_governance import AIAnswers, classify_ai
from .dora import ClassificationInput, NOT_SUBMITTED, classify, gdpr_breach_deadline, report_deadlines
from .platform import SOURCE_CATEGORY, Platform
from .scenarios import HYPOTHETICAL, TEMPLATES, ScenarioInput, simulate
from .service import control_decision_trace, control_state

DISCLAIMER = (
    "Synthetic portfolio data (fictional entity). Not legal advice, not an audit opinion. "
    "Independent project by Hamid Asadi; no affiliation with any firm or authority."
)
LABEL = {
    "met": "Met",
    "partial": "Partially met",
    "not_met": "Not met",
    "unable": "Unable to conclude",
    "na": "Not applicable",
}

app = FastAPI(
    title="RegTech DRCI V3 API",
    version=V3_VERSION,
    description="Read-only analytical endpoints and stateless calculators over the evidence-gated RegTech DRCI engine. "
    + DISCLAIMER,
    contact={"name": "Hamid Asadi (portfolio project)"},
    license_info={"name": "MIT"},
)


@lru_cache(maxsize=1)
def platform() -> Platform:
    return Platform()


# ---------------------------------------------------------------------------- errors
class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    error: ErrorBody


def _err(status: int, code: str, message: str, details: Any = None) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message, "details": details}})


@app.exception_handler(RequestValidationError)
async def _validation(_: Request, exc: RequestValidationError):
    details = [{"loc": list(e.get("loc", [])), "msg": e.get("msg", "")} for e in exc.errors()]
    return _err(422, "validation_error", "Request failed validation", details)


@app.exception_handler(StarletteHTTPException)
async def _http(_: Request, exc: StarletteHTTPException):
    code = {404: "not_found", 405: "method_not_allowed", 400: "bad_request"}.get(exc.status_code, "http_error")
    return _err(exc.status_code, code, str(exc.detail))


@app.exception_handler(ValueError)
async def _value(_: Request, exc: ValueError):
    return _err(400, "bad_request", str(exc)[:500])


@app.exception_handler(Exception)
async def _unexpected(_: Request, exc: Exception):  # never leak stack traces
    return _err(500, "internal_error", "Unexpected server error")


@app.middleware("http")
async def _security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "no-referrer")
    resp.headers.setdefault("Cache-Control", "no-store")
    return resp


ERR = {400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 422: {"model": ErrorResponse}}


# ---------------------------------------------------------------------------- models
class Health(BaseModel):
    status: Literal["ok"]
    version: str
    assessment_date: str
    workspace_revision: int
    audit_chain_ok: bool


class KPIOut(BaseModel):
    key: str
    label: str
    value: Any
    display: str
    severity: str
    definition: str
    drill_down_page: str


class RequirementOut(BaseModel):
    id: str
    framework: str
    reference: str
    title: str
    source_type: str
    applicability: str
    conclusion: str
    gates: list[str]
    evidence_sufficiency: str
    demonstrated_score: Optional[float]
    verification_status: str
    controls: list[str]


class RequirementDetail(RequirementOut):
    summary: str
    rationale: str
    official_quote: str = ""
    source_url: str = ""
    interpretations: list[str] = []


class ControlOut(BaseModel):
    id: str
    name: str
    domain: str
    owner: str
    key_control: bool
    state: str
    tested: bool
    evidence_sufficiency: str
    demonstrated_score: float
    maturity: int


class ControlDetail(ControlOut):
    decision_trace: list[str]
    evidence: list[dict]


class RiskOut(BaseModel):
    id: str
    title: str
    category: str
    inherent: float
    residual_demonstrated: float
    residual_prudent: float
    residual_asserted: float
    appetite: float
    tolerance: float
    appetite_status: str
    calculation_trace: str


class Page(BaseModel):
    total: int
    limit: int
    offset: int
    items: list


class ScenarioOut(BaseModel):
    label: str
    risk_id: str
    rows: list[dict]
    controls: list[dict]
    explanation: list[str]
    warnings: list[str]


class IncidentClassifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    inputs: ClassificationInput
    aware_at: Optional[datetime] = None
    classified_at: Optional[datetime] = None
    personal_data_breach: bool = False


class IncidentClassifyOut(BaseModel):
    major: bool
    critical_services: bool
    other_thresholds_met: int
    thresholds: dict[str, dict]
    explanation: list[str]
    deadlines: list[dict]
    notice: str


class AIClassifyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["provider", "deployer"]
    answers: AIAnswers


class AIClassifyOut(BaseModel):
    category: str
    high_risk: bool
    steps: list[str]
    obligations: list[dict]
    flags: list[str]


# ---------------------------------------------------------------------------- endpoints
@app.get("/health", response_model=Health, tags=["meta"])
def health() -> Health:
    pf = platform()
    return Health(
        status="ok",
        version=V3_VERSION,
        assessment_date=str(pf.svc.assessment_date),
        workspace_revision=pf.svc.ws.revision(),
        audit_chain_ok=pf.svc.ws.verify_audit_chain()["ok"],
    )


@app.get("/api/v1/kpis", response_model=list[KPIOut], tags=["dashboard"])
def kpis() -> list[KPIOut]:
    return [
        KPIOut(
            key=k.key,
            label=k.label,
            value=k.value,
            display=k.display,
            severity=k.severity,
            definition=k.help,
            drill_down_page=k.page,
        )
        for k in platform().kpis()
    ]


def _req_out(r, ver) -> dict:
    v = ver.get(r.req.id, {})
    return dict(
        id=r.req.id,
        framework=r.req.framework,
        reference=r.req.ref,
        title=r.req.title,
        source_type=SOURCE_CATEGORY.get(r.category, r.category),
        applicability=r.req.applicability_status,
        conclusion=LABEL[r.status_class],
        gates=list(r.gates),
        evidence_sufficiency=r.evidence_sufficiency,
        demonstrated_score=r.compliance_score,
        verification_status=v.get("Verification status", ""),
        controls=list(r.req.controls),
    )


@app.get("/api/v1/requirements", response_model=Page, tags=["regulatory"], responses=ERR)
def requirements(
    framework: Optional[str] = Query(None, max_length=20, pattern=r"^[A-Z0-9_]+$"),
    conclusion: Optional[Literal["Met", "Partially met", "Not met", "Unable to conclude", "Not applicable"]] = None,
    q: Optional[str] = Query(None, max_length=100),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> Page:
    res = platform().snapshot().result
    ver = {r["Requirement ID"]: r for r in res.reference_register}
    items = [
        r
        for r in res.requirements
        if (not framework or r.req.framework == framework)
        and (not conclusion or LABEL[r.status_class] == conclusion)
        and (not q or q.lower() in f"{r.req.id} {r.req.ref} {r.req.title}".lower())
    ]
    return Page(
        total=len(items),
        limit=limit,
        offset=offset,
        items=[RequirementOut(**_req_out(r, ver)) for r in items[offset : offset + limit]],
    )


@app.get("/api/v1/requirements/{req_id}", response_model=RequirementDetail, tags=["regulatory"], responses=ERR)
def requirement(req_id: str) -> RequirementDetail:
    res = platform().snapshot().result
    r = next((x for x in res.requirements if x.req.id == req_id), None)
    if r is None:
        raise HTTPException(404, f"requirement {req_id[:40]} not found")
    ver = {x["Requirement ID"]: x for x in res.reference_register}
    v = ver.get(r.req.id, {})
    return RequirementDetail(
        **_req_out(r, ver),
        summary=r.req.summary,
        rationale=r.rationale,
        official_quote=v.get("Verbatim quote (official text)", "") or "",
        source_url=r.req.source_url,
        interpretations=[i["ID"] for i in res.interpretations if r.req.id in i["Affects"]],
    )


def _ctl_out(cid, ca) -> dict:
    return dict(
        id=cid,
        name=ca.control.name,
        domain=ca.control.domain,
        owner=ca.control.owner,
        key_control=ca.key_control,
        state=control_state(ca),
        tested=ca.tested,
        evidence_sufficiency=ca.evidence_sufficiency,
        demonstrated_score=ca.scores["demonstrated"],
        maturity=ca.maturity_level,
    )


@app.get("/api/v1/controls", response_model=list[ControlOut], tags=["controls"], responses=ERR)
def controls(
    state: Optional[
        Literal["Effective", "Partially effective", "Ineffective", "Not tested", "Insufficient evidence"]
    ] = None,
    key_only: bool = False,
) -> list[ControlOut]:
    res = platform().snapshot().result
    return [
        ControlOut(**_ctl_out(cid, ca))
        for cid, ca in res.controls.items()
        if (not state or control_state(ca) == state) and (not key_only or ca.key_control)
    ]


@app.get("/api/v1/controls/{control_id}", response_model=ControlDetail, tags=["controls"], responses=ERR)
def control(control_id: str) -> ControlDetail:
    res = platform().snapshot().result
    ca = res.controls.get(control_id)
    if ca is None:
        raise HTTPException(404, f"control {control_id[:40]} not found")
    return ControlDetail(
        **_ctl_out(control_id, ca),
        decision_trace=control_decision_trace(ca, res.dataset.methodology),
        evidence=[
            {"id": e.evidence.id, "title": e.evidence.title, "date": str(e.evidence.date or ""), "status": e.status}
            for e in ca.evidence
        ],
    )


@app.get("/api/v1/risks", response_model=list[RiskOut], tags=["risk"])
def risks() -> list[RiskOut]:
    res = platform().snapshot().result
    return [
        RiskOut(
            id=ra.risk.id,
            title=ra.risk.title,
            category=ra.risk.category,
            inherent=ra.inherent_score,
            residual_demonstrated=ra.residual_score,
            residual_prudent=ra.residual_by_basis["prudent"],
            residual_asserted=ra.residual_by_basis["asserted"],
            appetite=ra.appetite,
            tolerance=ra.tolerance,
            appetite_status=ra.appetite_status,
            calculation_trace=ra.calculation_trace,
        )
        for ra in res.risks
    ]


@app.get("/api/v1/scenarios/templates", tags=["risk"])
def scenario_templates() -> dict[str, str]:
    return TEMPLATES


@app.post(
    "/api/v1/scenarios/simulate",
    response_model=ScenarioOut,
    tags=["risk"],
    responses=ERR,
    summary="Hypothetical scenario (never persisted, never changes the assessment)",
)
def scenario(inp: ScenarioInput) -> ScenarioOut:
    sr = simulate(platform().snapshot().result, inp)
    return ScenarioOut(
        label=HYPOTHETICAL,
        risk_id=sr.risk_id,
        rows=sr.rows,
        controls=sr.controls,
        explanation=sr.explanation,
        warnings=sr.warnings,
    )


@app.post(
    "/api/v1/dora/incidents/classify",
    response_model=IncidentClassifyOut,
    tags=["DORA"],
    responses=ERR,
    summary="Classify an ICT incident (RTS (EU) 2024/1772) and compute illustrative report deadlines (RTS (EU) 2025/301)",
)
def incident_classify(body: IncidentClassifyIn) -> IncidentClassifyOut:
    c = classify(body.inputs)
    dl = []
    if c.major and body.aware_at and body.classified_at:
        dl = report_deadlines(body.aware_at, body.classified_at)
    if body.personal_data_breach and body.aware_at:
        dl.append(gdpr_breach_deadline(body.aware_at))
    for r in dl:
        r["Deadline"] = r["Deadline"].isoformat(timespec="minutes")
    return IncidentClassifyOut(
        major=c.major,
        critical_services=c.critical_services,
        other_thresholds_met=c.other_thresholds_met,
        thresholds={k: {"met": v[0], "detail": v[1]} for k, v in c.thresholds.items()},
        explanation=c.explanation,
        deadlines=dl,
        notice=NOT_SUBMITTED,
    )


@app.post(
    "/api/v1/ai/classify",
    response_model=AIClassifyOut,
    tags=["AI governance"],
    responses=ERR,
    summary="Rule-based AI Act screening (not a legal determination)",
)
def ai_classify(body: AIClassifyIn) -> AIClassifyOut:
    c = classify_ai(body.answers, body.role, platform().svc.assessment_date)
    return AIClassifyOut(
        category=c.category, high_risk=c.high_risk, steps=c.steps, obligations=c.obligations, flags=c.flags
    )


@app.get("/api/v1/vendors/comparison", tags=["third parties"])
def vendor_comparison() -> dict:
    return platform().vendors.compare()


@app.get("/api/v1/remediation/actions", tags=["remediation"])
def remediation_actions(overdue_only: bool = False) -> list[dict]:
    pf = platform()
    acts = pf.overdue() if overdue_only else pf.actions()
    return [
        {
            "id": a.id,
            "control": a.control_id,
            "title": a.title,
            "priority": a.priority,
            "owner": a.owner,
            "status": a.status,
            "due": a.due.isoformat(),
        }
        for a in acts
    ]


@app.get("/api/v1/verification/register", tags=["regulatory"])
def verification_register(status: Optional[str] = Query(None, max_length=30)) -> list[dict]:
    rows = platform().snapshot().result.reference_register
    return [r for r in rows if not status or r["Verification status"] == status]


@app.get("/api/v1/audit/verify", tags=["meta"])
def audit_verify() -> dict:
    return platform().svc.ws.verify_audit_chain()
