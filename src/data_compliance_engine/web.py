from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from .engine import ComplianceEngine


def _default_paths() -> tuple[Path, Path, Path, Path]:
    repo_root = Path(__file__).resolve().parents[2]
    db_path = repo_root / "data" / "mock_crm.db"
    config_path = repo_root / "config" / "required_fields.json"
    template_dir = repo_root / "src" / "data_compliance_engine" / "templates"
    static_dir = repo_root / "src" / "data_compliance_engine" / "static"
    return db_path, config_path, template_dir, static_dir


def _database_has_rows(db_path: Path) -> bool:
    if not db_path.exists():
        return False

    conn = sqlite3.connect(db_path)
    try:
        count = conn.execute("SELECT COUNT(*) FROM crm_records").fetchone()[0]
        return count > 0
    except sqlite3.Error:
        return False
    finally:
        conn.close()


def _build_dashboard_payload(report: dict[str, Any]) -> dict[str, Any]:
    stage_rows: list[dict[str, Any]] = []
    for stage, summary in report["stage_summary"].items():
        total = summary["total_records"]
        non_compliant = summary["non_compliant_records"]
        compliant = total - non_compliant
        compliance_percent = 0.0
        if total:
            compliance_percent = round((compliant / total) * 100, 2)

        stage_rows.append(
            {
                "stage": stage,
                "total": total,
                "non_compliant": non_compliant,
                "compliance_percent": compliance_percent,
                "missing_fields_frequency": summary["missing_fields_frequency"],
            }
        )

    stage_rows.sort(key=lambda item: item["compliance_percent"])

    field_counts: dict[str, int] = {}
    for violation in report["violations"]:
        for field in violation["missing_fields"]:
            field_counts[field] = field_counts.get(field, 0) + 1

    top_missing_fields = sorted(field_counts.items(), key=lambda item: item[1], reverse=True)[:4]

    return {
        "stage_rows": stage_rows,
        "top_missing_fields": top_missing_fields,
        "recent_violations": report["violations"][:6],
    }


def create_app(db_path: Path | None = None, config_path: Path | None = None) -> FastAPI:
    default_db_path, default_config_path, template_dir, static_dir = _default_paths()
    engine = ComplianceEngine(db_path=db_path or default_db_path, config_path=config_path or default_config_path)

    if not _database_has_rows(engine.db_path):
        engine.seed_mock_database()

    app = FastAPI(title="Data Integrity & Compliance Dashboard")
    templates = Jinja2Templates(directory=str(template_dir))
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/")
    def dashboard(request: Request) -> Any:
        report = engine.generate_report()
        payload = _build_dashboard_payload(report)
        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context={
                "report": report,
                "stage_rows": payload["stage_rows"],
                "top_missing_fields": payload["top_missing_fields"],
                "recent_violations": payload["recent_violations"],
            },
        )

    @app.get("/api/report")
    def api_report() -> JSONResponse:
        return JSONResponse(content=engine.generate_report())

    return app


app = create_app()
