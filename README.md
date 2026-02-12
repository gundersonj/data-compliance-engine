# Data Compliance Engine

A config-driven app that demonstrates ownership of CRM data integrity and cleanup.

## What it does

- Uses a mock CRM SQLite database.
- Applies required field rules by stage from a JSON config file.
- Flags incomplete records and identifies exactly which fields are missing.
- Generates a compliance report with stage-level and overall metrics.
- Optionally emails a compliance summary via SMTP.
- Includes a web dashboard for portfolio-ready visibility into compliance health.

## Install (Poetry)

```bash
poetry install
```

## Quick start

1. Seed the mock CRM database:

```bash
poetry run dce seed
```

2. Generate a report:

```bash
poetry run dce report
```

3. List non-compliant records:

```bash
poetry run dce violations
```

4. Preview email summary (dry run):

```bash
poetry run dce email-summary --to manager@example.com
```

5. Start the dashboard:

```bash
poetry run dce serve --reload
```

Open `http://127.0.0.1:8000`.

6. Optional report API endpoint:

```bash
curl http://127.0.0.1:8000/api/report
```

## Web URL reference

- `http://127.0.0.1:8000/` - Main dashboard UI.
- `http://127.0.0.1:8000/api/report` - JSON compliance report.
- `http://127.0.0.1:8000/docs` - Swagger UI for API endpoints.
- `http://127.0.0.1:8000/redoc` - ReDoc API documentation.
- `http://127.0.0.1:8000/openapi.json` - OpenAPI schema.
- `http://127.0.0.1:8000/static/dashboard.css` - Dashboard stylesheet.

## Optional without script alias

```bash
poetry run python -m data_compliance_engine.cli report
```

## Optional SMTP send

```bash
poetry run dce email-summary \
  --to manager@example.com \
  --from compliance-bot@example.com \
  --smtp-host smtp.example.com \
  --smtp-port 587 \
  --smtp-username your_user \
  --smtp-password your_password \
  --no-dry-run
```

## Config

Required fields are defined in `config/required_fields.json`. Update this file to enforce stage-specific policy without code changes.
