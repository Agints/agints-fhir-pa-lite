# Agints FHIR PA Lite

**Open-source deterministic clinical prior authorization & HL7 FHIR R4 Questionnaire sandbox (Apache 2.0)** by GESHA LLC (d/b/a [Agints.com](https://agints.com)).

Agints FHIR PA Lite provides a lightweight, self-hosted FastAPI + SQLite clinical policy rule evaluator, HL7 FHIR R4 `Questionnaire` exporter, and sanitized CSV audit ledger seeded with synthetic sample guidelines for the fictional **Beacon State Health Plan**.

It is designed for small health plans, clinical IT teams, and public-sector evaluators to spin up in 60 seconds, inspect deterministic clinical rule architecture, and test FHIR R4 payload generation locally.

---

## Core Capabilities (Lite Edition)

1. **Deterministic Clinical Rule Evaluation**: Evaluate synthetic Medical Necessity Guidelines (`MNG-OXY-01`, `MNG-MRI-02`, `MNG-PT-03`) with explicit policy citations and pulse-oximetry equity alerts.
2. **Live HL7 FHIR R4 `Questionnaire` Export**: Generate valid `application/fhir+json` `Questionnaire` resources directly from guideline definitions.
3. **Append-Only Evaluation Audit Ledger**: Persist every determination in SQLite with UTC timestamps and verbatim synthetic citations.
4. **Sanitized CSV Audit Export**: Download evaluation logs in RFC 4180 CSV format with spreadsheet formula-injection neutralization.
5. **REST API & OpenAPI Docs**: Built-in `GET /health` readiness probe and interactive OpenAPI documentation at `/docs`.

---

## Quickstart

### Run with Docker Compose (Recommended)

```bash
docker compose up --build
```

Open [http://localhost:8000](http://localhost:8000) for the web sandbox and [http://localhost:8000/docs](http://localhost:8000/docs) for OpenAPI docs.

### Run Locally with Python 3.11+

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn server:app --host 127.0.0.1 --port 8000 --reload
```

### Run Automated Tests

```bash
pytest -v
```

---

## API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Service liveness and SQLite readiness check |
| `GET` | `/docs` | Interactive OpenAPI / Swagger UI |
| `GET` | `/api/guidelines` | List or search clinical guidelines (`?q=` filter) |
| `POST` | `/api/evaluate` | Run deterministic rule evaluation & record audit entry |
| `GET` | `/api/fhir/Questionnaire/{id}` | Export valid HL7 FHIR R4 `Questionnaire` JSON |
| `GET` | `/api/audit` | List recent evaluation determinations |
| `GET` | `/api/export/audit.csv` | Export audit log as formula-safe CSV |

---

## FHIR PA Lite vs. Agints Clinical Enterprise Sovereign Edition

| Capability | FHIR PA Lite (Apache 2.0) | Agints Clinical Enterprise Sovereign Edition |
| :--- | :--- | :--- |
| Deterministic Rule Evaluation Sandbox | Included (3 synthetic rules) | Included (100+ state MNGs, effective-dated DOS versioning) |
| HL7 FHIR R4 `Questionnaire` Export | Included (basic schema) | Full CMS-0057-F Da Vinci DTR, CRD, PAS & CQL library export |
| Verbatim Regulatory Clause Provenance | Synthetic citation text | Click-to-highlight verbatim statutory/CMR provenance & diffing |
| Append-Only Audit & CSV Export | SQLite + formula-safe CSV | PostgreSQL 16 + SHA-256 hash-chained immutable audit ledger |
| Agency SSO, RBAC & Claims Integration | Local sandbox only | Microsoft Entra ID / Okta SAML 2.0, MMIS / POSC / LTMS adapters |
| Closed-Loop Enclave AI Policy Assistant | Not included | Included (0% egress default + Admin web-grounding toggle) |
| Deployment & High-Availability SLA | Self-managed single node | Sovereign GovCloud / On-Prem dual-region failover & 24/7 SLA |

Need full state-scale CMS-0057-F interoperability, MMIS/POSC integration, or an agency pilot? Visit [https://agints.com/products/](https://agints.com/products/) or email **info@agints.com**.

---

## License

Licensed under the **Apache License, Version 2.0**. See [LICENSE](./LICENSE) for full terms.
