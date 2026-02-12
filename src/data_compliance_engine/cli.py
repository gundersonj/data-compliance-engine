import argparse
import json
from pathlib import Path

from .engine import ComplianceEngine


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Data Compliance Engine CLI")
    parser.add_argument("--db-path", default="data/mock_crm.db", help="Path to SQLite DB")
    parser.add_argument(
        "--config-path",
        default="config/required_fields.json",
        help="Path to required-field config JSON",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("seed", help="Create and seed mock CRM database")

    report_parser = subparsers.add_parser("report", help="Generate compliance report")
    report_parser.add_argument("--format", choices=["text", "json"], default="text")

    subparsers.add_parser("violations", help="List non-compliant records")

    email_parser = subparsers.add_parser("email-summary", help="Email compliance summary")
    email_parser.add_argument("--to", required=True, help="Recipient email")
    email_parser.add_argument("--from", dest="from_email", default="compliance-bot@example.com")
    email_parser.add_argument("--smtp-host", default="localhost")
    email_parser.add_argument("--smtp-port", type=int, default=25)
    email_parser.add_argument("--smtp-username", default=None)
    email_parser.add_argument("--smtp-password", default=None)
    email_parser.add_argument("--no-dry-run", action="store_true", help="Actually send email")

    serve_parser = subparsers.add_parser("serve", help="Run the dashboard web app")
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)
    serve_parser.add_argument("--reload", action="store_true")

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    engine = ComplianceEngine(db_path=Path(args.db_path), config_path=Path(args.config_path))

    if args.command == "seed":
        engine.seed_mock_database()
        print(f"Seeded mock CRM database at {args.db_path}")
        return

    if args.command == "report":
        report = engine.generate_report()
        if args.format == "json":
            print(json.dumps(report, indent=2))
            return
        print(engine.format_report(report))
        return

    if args.command == "violations":
        violations = engine.find_violations()
        if not violations:
            print("No compliance violations found.")
            return
        for item in violations:
            missing = ", ".join(item["missing_fields"])
            print(
                f"id={item['id']} stage={item['stage']} company={item['company_name'] or 'N/A'} missing=[{missing}]"
            )
        return

    if args.command == "email-summary":
        report = engine.generate_report()
        result = engine.email_summary(
            report=report,
            to_email=args.to,
            from_email=args.from_email,
            smtp_host=args.smtp_host,
            smtp_port=args.smtp_port,
            smtp_username=args.smtp_username,
            smtp_password=args.smtp_password,
            dry_run=not args.no_dry_run,
        )
        print(result)
        return

    if args.command == "serve":
        import uvicorn

        uvicorn.run(
            "data_compliance_engine.web:app",
            host=args.host,
            port=args.port,
            reload=args.reload,
        )
        return


if __name__ == "__main__":
    main()
