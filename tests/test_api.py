"""Automated API and deterministic rule tests for Agints FHIR PA Lite."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["FHIR_PA_DB_PATH"] = str(Path(tempfile.gettempdir()) / "test_fhir_pa_lite.db")

from fastapi.testclient import TestClient
import db
from server import app

client = TestClient(app)


def setup_module() -> None:
    if db.DB_PATH.exists():
        db.DB_PATH.unlink()
    db.init_db()


def test_health() -> None:
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_list_and_search_guidelines() -> None:
    r = client.get("/api/guidelines")
    assert r.status_code == 200
    assert len(r.json()["guidelines"]) == 3

    r2 = client.get("/api/guidelines?q=E1390")
    assert r2.status_code == 200
    assert r2.json()["guidelines"][0]["id"] == "MNG-OXY-01"


def test_oxygen_group1_approval_and_equity_prompt() -> None:
    r = client.post(
        "/api/evaluate",
        json={
            "guideline_id": "MNG-OXY-01",
            "member_ref": "SYNTH-001",
            "inputs": {"spo2": 88, "hematocrit": 45.0, "lab_age_days": 10},
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["decision"] == "APPROVED"
    assert "ABG" in body["equity_alert"]


def test_oxygen_stale_lab_triggers_clinical_review() -> None:
    r = client.post(
        "/api/evaluate",
        json={
            "guideline_id": "MNG-OXY-01",
            "member_ref": "SYNTH-002",
            "inputs": {"spo2": 86, "hematocrit": 44.0, "lab_age_days": 45},
        },
    )
    assert r.status_code == 200
    assert r.json()["decision"] == "NEEDS_CLINICAL_REVIEW"


def test_fhir_r4_questionnaire_export() -> None:
    r = client.get("/api/fhir/Questionnaire/MNG-OXY-01")
    assert r.status_code == 200
    assert "application/fhir+json" in r.headers["content-type"]
    q = r.json()
    assert q["resourceType"] == "Questionnaire"
    assert q["status"] == "active"
    assert len(q["item"]) == 3


def test_csv_export_neutralizes_formula_injection() -> None:
    client.post(
        "/api/evaluate",
        json={
            "guideline_id": "MNG-MRI-02",
            "member_ref": "=CMD|'/C calc'!A0",
            "inputs": {"conservative_weeks": 6, "red_flag": False},
        },
    )
    r = client.get("/api/export/audit.csv")
    assert r.status_code == 200
    assert "'=CMD" in r.text
