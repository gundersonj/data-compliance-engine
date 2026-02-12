import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from data_compliance_engine.engine import ComplianceEngine


class ComplianceEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        base = Path(self.tmpdir.name)
        self.db_path = base / "mock.db"
        self.config_path = base / "required_fields.json"

        config = {
            "required_fields_by_stage": {
                "Lead": ["company_name", "owner_email"],
                "Customer": [
                    "company_name",
                    "owner_email",
                    "close_date",
                    "contract_value",
                    "legal_approval",
                    "data_privacy_signed",
                ],
            }
        }
        self.config_path.write_text(json.dumps(config), encoding="utf-8")

        self.engine = ComplianceEngine(db_path=self.db_path, config_path=self.config_path)
        self.engine.seed_mock_database()

    def tearDown(self) -> None:
        self.tmpdir.cleanup()

    def test_finds_expected_violations(self) -> None:
        violations = self.engine.find_violations()
        self.assertGreaterEqual(len(violations), 1)
        violation_ids = {item["id"] for item in violations}
        self.assertIn(6, violation_ids)

    def test_generates_report_with_totals(self) -> None:
        report = self.engine.generate_report()
        self.assertEqual(report["total_records"], 7)
        self.assertIn("overall_compliance_percent", report)


if __name__ == "__main__":
    unittest.main()
