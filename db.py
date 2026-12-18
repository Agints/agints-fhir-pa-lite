"""SQLite persistence and deterministic clinical rule engine for Agints FHIR PA Lite."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(os.environ.get("FHIR_PA_DB_PATH", "fhir_pa_lite.db"))

SEED_GUIDELINES: list[dict[str, Any]] = [
    {
        "id": "MNG-OXY-01",
        "title": "Home Oxygen Therapy (Adult)",
        "codes": "E1390, E1391, E1392",
        "effective_date": "2026-01-01",
        "policy_ref": "Beacon Clinical Policy §4.2.1 (Synthetic Sample)",
        "summary": "Deterministic room-air SpO2 / PaO2 hypoxemia thresholds with borderline hematocrit and pulse-oximetry equity ABG check.",
        "criteria_json": json.dumps({
            "spo2_auto_approve_max": 88,
            "spo2_borderline_max": 89,
            "hematocrit_borderline_min": 56.0,
            "equity_abg_range": [88, 92],
            "lab_window_days": 30,
        }),
    },
    {
        "id": "MNG-MRI-02",
        "title": "Lumbar Spine MRI Without Contrast",
        "codes": "72148",
        "effective_date": "2026-01-01",
        "policy_ref": "Beacon Clinical Policy §7.1.4 (Synthetic Sample)",
        "summary": "Requires >= 6 weeks conservative therapy or documented neurological red-flag findings prior to advanced imaging.",
        "criteria_json": json.dumps({
            "min_conservative_weeks": 6,
            "red_flags": ["cauda_equina", "progressive_weakness", "suspected_infection"],
        }),
    },
    {
        "id": "MNG-PT-03",
        "title": "Outpatient Physical Therapy Continuation",
        "codes": "97110, 97112, 97140",
        "effective_date": "2026-01-01",
        "policy_ref": "Beacon Clinical Policy §9.3.2 (Synthetic Sample)",
        "summary": "Evaluates functional outcome improvement and visit count thresholds for continuation beyond initial 12 visits.",
        "criteria_json": json.dumps({
            "auto_approve_max_visits": 12,
            "min_functional_gain_pct": 15,
        }),
    },
]


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS guidelines (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                codes TEXT NOT NULL,
                effective_date TEXT NOT NULL,
                policy_ref TEXT NOT NULL,
                summary TEXT NOT NULL,
                criteria_json TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS pa_evaluations (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guideline_id TEXT NOT NULL,
                member_ref TEXT NOT NULL,
                inputs_json TEXT NOT NULL,
                decision TEXT NOT NULL,
                rationale TEXT NOT NULL,
                policy_citation TEXT NOT NULL,
                equity_alert TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            """
        )
        for g in SEED_GUIDELINES:
            conn.execute(
                """
                INSERT OR IGNORE INTO guidelines
                (id, title, codes, effective_date, policy_ref, summary, criteria_json)
                VALUES (:id, :title, :codes, :effective_date, :policy_ref, :summary, :criteria_json)
                """,
                g,
            )


def list_guidelines(q: str = "") -> list[dict[str, Any]]:
    with get_conn() as conn:
        if q.strip():
            like = f"%{q.strip()}%"
            rows = conn.execute(
                """
                SELECT * FROM guidelines
                WHERE id LIKE ? OR title LIKE ? OR codes LIKE ? OR summary LIKE ?
                ORDER BY id
                """,
                (like, like, like, like),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM guidelines ORDER BY id").fetchall()
    return [dict(r) | {"criteria": json.loads(r["criteria_json"])} for r in rows]


def get_guideline(guideline_id: str) -> dict[str, Any] | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM guidelines WHERE id = ?", (guideline_id,)).fetchone()
    if not row:
        return None
    return dict(row) | {"criteria": json.loads(row["criteria_json"])}


def evaluate_rule(guideline: dict[str, Any], inputs: dict[str, Any]) -> dict[str, str]:
    gid = guideline["id"]
    ref = guideline["policy_ref"]
    equity_alert = ""

    if gid == "MNG-OXY-01":
        spo2 = float(inputs.get("spo2", 91))
        hct = float(inputs.get("hematocrit", 44.0))
        lab_days = int(inputs.get("lab_age_days", 10))
        if 88 <= spo2 <= 92:
            equity_alert = (
                "Pulse-oximetry equity prompt: SpO2 between 88% and 92% should be "
                "confirmed with arterial blood gas (ABG) if occult hypoxemia is suspected."
            )
        if lab_days > 30:
            return {
                "decision": "NEEDS_CLINICAL_REVIEW",
                "rationale": f"Qualifying oximetry lab is {lab_days} days old (exceeds 30-day window).",
                "policy_citation": f"{ref} — 30-Day Lab Recency Rule",
                "equity_alert": equity_alert,
            }
        if spo2 <= 88:
            return {
                "decision": "APPROVED",
                "rationale": f"Group I Hypoxemia met: room-air SpO2 {spo2:.0f}% <= 88% within 30-day window.",
                "policy_citation": f"{ref} — Group I Criteria",
                "equity_alert": equity_alert,
            }
        if spo2 <= 89 and hct > 56.0:
            return {
                "decision": "APPROVED",
                "rationale": f"Group II Borderline Hypoxemia met: SpO2 {spo2:.0f}% with elevated hematocrit {hct:.1f}% (> 56%).",
                "policy_citation": f"{ref} — Group II Borderline Criteria",
                "equity_alert": equity_alert,
            }
        return {
            "decision": "DENIED",
            "rationale": f"Room-air SpO2 {spo2:.0f}% and hematocrit {hct:.1f}% do not meet Group I/II hypoxemia thresholds.",
            "policy_citation": f"{ref} — Standard Coverage Threshold",
            "equity_alert": equity_alert,
        }

    if gid == "MNG-MRI-02":
        weeks = int(inputs.get("conservative_weeks", 4))
        red_flag = bool(inputs.get("red_flag", False))
        if red_flag:
            return {
                "decision": "APPROVED",
                "rationale": "Expedited approval: documented neurological red-flag finding bypasses conservative therapy wait.",
                "policy_citation": f"{ref} — Neurological Red-Flag Bypass",
                "equity_alert": "",
            }
        if weeks >= 6:
            return {
                "decision": "APPROVED",
                "rationale": f"Conservative therapy threshold met ({weeks} weeks >= 6 weeks).",
                "policy_citation": f"{ref} — Conservative Therapy Requirement",
                "equity_alert": "",
            }
        return {
            "decision": "NEEDS_CLINICAL_REVIEW",
            "rationale": f"Only {weeks} weeks of conservative therapy documented (minimum 6 weeks without red flags).",
            "policy_citation": f"{ref} — Step-Therapy Documentation Rule",
            "equity_alert": "",
        }

    # MNG-PT-03
    visits = int(inputs.get("completed_visits", 8))
    gain = float(inputs.get("functional_gain_pct", 20))
    if visits <= 12 or gain >= 15:
        return {
            "decision": "APPROVED",
            "rationale": f"Continuation approved: {visits} completed visits with {gain:.0f}% documented functional improvement.",
            "policy_citation": f"{ref} — Functional Progress Criteria",
            "equity_alert": "",
        }
    return {
        "decision": "NEEDS_CLINICAL_REVIEW",
        "rationale": f"{visits} visits completed with {gain:.0f}% functional gain (< 15% continuation threshold).",
        "policy_citation": f"{ref} — Medical Director Review Trigger",
        "equity_alert": "",
    }


def record_evaluation(
    guideline_id: str,
    member_ref: str,
    inputs: dict[str, Any],
    result: dict[str, str],
) -> dict[str, Any]:
    now = datetime.now(timezone.utc).isoformat()
    with get_conn() as conn:
        cur = conn.execute(
            """
            INSERT INTO pa_evaluations
            (guideline_id, member_ref, inputs_json, decision, rationale, policy_citation, equity_alert, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                guideline_id,
                member_ref,
                json.dumps(inputs, sort_keys=True),
                result["decision"],
                result["rationale"],
                result["policy_citation"],
                result["equity_alert"],
                now,
            ),
        )
        eval_id = cur.lastrowid
    return {
        "evaluation_id": eval_id,
        "guideline_id": guideline_id,
        "member_ref": member_ref,
        "created_at": now,
        **result,
    }


def list_evaluations(limit: int = 50) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM pa_evaluations ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def build_fhir_questionnaire(guideline: dict[str, Any]) -> dict[str, Any]:
    gid = guideline["id"]
    items = []
    if gid == "MNG-OXY-01":
        items = [
            {"linkId": "spo2", "text": "Room-air SpO2 (%)", "type": "decimal", "required": True},
            {"linkId": "hematocrit", "text": "Hematocrit (%)", "type": "decimal", "required": False},
            {"linkId": "lab_age_days", "text": "Oximetry Lab Age (Days)", "type": "integer", "required": True},
        ]
    elif gid == "MNG-MRI-02":
        items = [
            {"linkId": "conservative_weeks", "text": "Conservative Therapy Duration (Weeks)", "type": "integer", "required": True},
            {"linkId": "red_flag", "text": "Neurological Red-Flag Present", "type": "boolean", "required": True},
        ]
    else:
        items = [
            {"linkId": "completed_visits", "text": "Completed Therapy Visits", "type": "integer", "required": True},
            {"linkId": "functional_gain_pct", "text": "Documented Functional Gain (%)", "type": "decimal", "required": True},
        ]
    return {
        "resourceType": "Questionnaire",
        "id": gid.lower(),
        "url": f"https://example.org/fhir/Questionnaire/{gid.lower()}",
        "version": "1.0.0",
        "name": gid.replace("-", "_"),
        "title": guideline["title"],
        "status": "active",
        "date": guideline["effective_date"],
        "publisher": "Beacon State Health Plan (Synthetic Lite Sample)",
        "description": guideline["summary"],
        "item": items,
    }
