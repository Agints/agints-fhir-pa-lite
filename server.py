"""FastAPI application for Agints FHIR PA Lite (Apache 2.0)."""

from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

import db

WEB_DIR = Path(__file__).parent / "web"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="Agints FHIR PA Lite",
    description="Open-source deterministic clinical prior authorization & HL7 FHIR R4 Questionnaire sandbox (Apache 2.0) by Agints.com.",
    version="1.0.0",
    lifespan=lifespan,
)


class EvaluateRequest(BaseModel):
    guideline_id: str = Field(..., examples=["MNG-OXY-01"])
    member_ref: str = Field(default="SYNTH-MEMBER-1042", max_length=64)
    inputs: dict[str, Any] = Field(default_factory=dict)


def _csv_safe(val: Any) -> str:
    s = str(val if val is not None else "")
    if s and s[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + s
    return s


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    db.init_db()
    return {"status": "ok", "service": "agints-fhir-pa-lite"}


@app.get("/api/guidelines")
def api_guidelines(q: str = Query(default="", max_length=80)) -> dict[str, Any]:
    return {"guidelines": db.list_guidelines(q)}


@app.post("/api/evaluate")
def api_evaluate(req: EvaluateRequest) -> dict[str, Any]:
    g = db.get_guideline(req.guideline_id)
    if not g:
        raise HTTPException(status_code=404, detail=f"Guideline '{req.guideline_id}' not found")
    result = db.evaluate_rule(g, req.inputs)
    return db.record_evaluation(g["id"], req.member_ref, req.inputs, result)


@app.get("/api/fhir/Questionnaire/{guideline_id}")
def api_fhir_questionnaire(guideline_id: str) -> JSONResponse:
    g = db.get_guideline(guideline_id)
    if not g:
        raise HTTPException(status_code=404, detail=f"Guideline '{guideline_id}' not found")
    return JSONResponse(
        content=db.build_fhir_questionnaire(g),
        media_type="application/fhir+json",
    )


@app.get("/api/audit")
def api_audit(limit: int = Query(default=25, ge=1, le=200)) -> dict[str, Any]:
    return {"evaluations": db.list_evaluations(limit=limit)}


@app.get("/api/export/audit.csv")
def api_export_csv() -> Response:
    rows = db.list_evaluations(limit=500)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["id", "guideline_id", "member_ref", "decision", "rationale", "policy_citation", "equity_alert", "created_at"])
    for r in rows:
        writer.writerow([
            _csv_safe(r["id"]),
            _csv_safe(r["guideline_id"]),
            _csv_safe(r["member_ref"]),
            _csv_safe(r["decision"]),
            _csv_safe(r["rationale"]),
            _csv_safe(r["policy_citation"]),
            _csv_safe(r["equity_alert"]),
            _csv_safe(r["created_at"]),
        ])
    return Response(
        content=buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="fhir-pa-audit.csv"'},
    )
