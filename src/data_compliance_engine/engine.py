from __future__ import annotations

import json
import smtplib
import sqlite3
from datetime import datetime, timezone
from email.message import EmailMessage
from pathlib import Path
from typing import Any


class ComplianceEngine:
    def __init__(self, db_path: Path, config_path: Path) -> None:
        self.db_path = db_path
        self.config_path = config_path

    def seed_mock_database(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS crm_records (
                    id INTEGER PRIMARY KEY,
                    company_name TEXT,
                    owner_email TEXT,
                    stage TEXT NOT NULL,
                    close_date TEXT,
                    contract_value REAL,
                    legal_approval TEXT,
                    data_privacy_signed TEXT,
                    notes TEXT,
                    updated_at TEXT NOT NULL
                )
                """
            )
            cursor.execute("DELETE FROM crm_records")

            now = datetime.now(timezone.utc).isoformat()
            rows = [
                (1, "Acme Corp", "owner1@example.com", "Lead", None, None, None, None, "new", now),
                (2, "Beta Health", None, "Qualified", "2026-03-01", 22000, None, None, "missing owner", now),
                (3, "Capstone AI", "owner3@example.com", "Qualified", None, 18000, None, None, "missing date", now),
                (4, "Delta Retail", "owner4@example.com", "Proposal", "2026-02-20", 45000, "approved", None, "ok", now),
                (5, "Edge Security", "owner5@example.com", "Customer", "2026-02-10", 80000, "approved", "signed", "clean", now),
                (6, "Flux Logistics", "owner6@example.com", "Customer", "2026-02-09", 76000, "approved", None, "missing DPA", now),
                (7, None, "owner7@example.com", "Lead", None, None, None, None, "missing company", now),
            ]
            cursor.executemany(
                """
                INSERT INTO crm_records (
                    id, company_name, owner_email, stage, close_date, contract_value,
                    legal_approval, data_privacy_signed, notes, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            conn.commit()
        finally:
            conn.close()

    def _load_required_fields(self) -> dict[str, list[str]]:
        with self.config_path.open("r", encoding="utf-8") as fh:
            payload = json.load(fh)

        rules = payload.get("required_fields_by_stage")
        if not isinstance(rules, dict):
            raise ValueError("Config must contain required_fields_by_stage object")

        normalized: dict[str, list[str]] = {}
        for stage, fields in rules.items():
            if not isinstance(stage, str) or not isinstance(fields, list) or not all(isinstance(f, str) for f in fields):
                raise ValueError("Invalid required_fields_by_stage entry")
            normalized[stage] = fields
        return normalized

    def _fetch_records(self) -> list[dict[str, Any]]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute("SELECT * FROM crm_records ORDER BY id").fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    @staticmethod
    def _is_missing(value: Any) -> bool:
        if value is None:
            return True
        if isinstance(value, str) and not value.strip():
            return True
        return False

    def find_violations(self) -> list[dict[str, Any]]:
        rules = self._load_required_fields()
        violations: list[dict[str, Any]] = []

        for record in self._fetch_records():
            required_fields = rules.get(record["stage"], [])
            missing = [field for field in required_fields if self._is_missing(record.get(field))]
            if missing:
                violations.append(
                    {
                        "id": record["id"],
                        "stage": record["stage"],
                        "company_name": record.get("company_name"),
                        "missing_fields": missing,
                    }
                )

        return violations

    def generate_report(self) -> dict[str, Any]:
        records = self._fetch_records()
        violations = self.find_violations()
        violation_by_id = {v["id"]: v for v in violations}

        stage_summary: dict[str, dict[str, Any]] = {}
        for record in records:
            stage = record["stage"]
            stage_summary.setdefault(
                stage,
                {
                    "total_records": 0,
                    "non_compliant_records": 0,
                    "missing_fields_frequency": {},
                },
            )
            stage_summary[stage]["total_records"] += 1

            violation = violation_by_id.get(record["id"])
            if violation:
                stage_summary[stage]["non_compliant_records"] += 1
                freq = stage_summary[stage]["missing_fields_frequency"]
                for field in violation["missing_fields"]:
                    freq[field] = freq.get(field, 0) + 1

        total_records = len(records)
        total_non_compliant = len(violations)
        compliance_pct = 0.0
        if total_records:
            compliance_pct = ((total_records - total_non_compliant) / total_records) * 100

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "total_records": total_records,
            "total_non_compliant_records": total_non_compliant,
            "overall_compliance_percent": round(compliance_pct, 2),
            "stage_summary": stage_summary,
            "violations": violations,
        }

    def format_report(self, report: dict[str, Any]) -> str:
        lines = [
            "Data Integrity & Compliance Report",
            f"Generated at: {report['generated_at']}",
            f"Total records: {report['total_records']}",
            f"Non-compliant records: {report['total_non_compliant_records']}",
            f"Overall compliance: {report['overall_compliance_percent']}%",
            "",
            "By stage:",
        ]

        for stage, summary in report["stage_summary"].items():
            lines.append(
                f"- {stage}: {summary['non_compliant_records']}/{summary['total_records']} non-compliant"
            )
            freq = summary["missing_fields_frequency"]
            if freq:
                parts = [f"{field}={count}" for field, count in sorted(freq.items())]
                lines.append(f"  Missing fields: {', '.join(parts)}")

        return "\n".join(lines)

    def email_summary(
        self,
        report: dict[str, Any],
        to_email: str,
        from_email: str,
        smtp_host: str,
        smtp_port: int,
        smtp_username: str | None = None,
        smtp_password: str | None = None,
        dry_run: bool = True,
    ) -> str:
        subject = "CRM Data Compliance Summary"
        body = self.format_report(report)

        if dry_run:
            return (
                "Dry run enabled. Email not sent.\n"
                f"To: {to_email}\nFrom: {from_email}\nSubject: {subject}\n\n{body}"
            )

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = from_email
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as smtp:
            if smtp_username and smtp_password:
                smtp.starttls()
                smtp.login(smtp_username, smtp_password)
            smtp.send_message(msg)

        return f"Email sent to {to_email}"
