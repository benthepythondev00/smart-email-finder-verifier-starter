import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import fetch_smart_email  # noqa: E402

VERIFIED_ROW = {
    "email": "tim.cook@apple.com",
    "first_name": "Tim",
    "last_name": "Cook",
    "domain": "apple.com",
    "is_valid_format": True,
    "has_mx_records": True,
    "is_verified": True,
    "is_catch_all": False,
    "confidence_score": 90,
    "verification_method": "smtp",
    "smtp_code": 250,
    "smtp_message": "2.1.5 Recipient OK",
    "mx_host": "mx-in.g.apple.com",
    "patterns_tried": 1,
    "verification_time_ms": 1840,
    "error": None,
}

FALLBACK_ROW = {
    "email": "tim.cook@apple.com",
    "first_name": "Tim",
    "last_name": "Cook",
    "domain": "apple.com",
    "is_valid_format": True,
    "has_mx_records": True,
    "is_verified": False,
    "is_catch_all": None,
    "confidence_score": 45,
    "verification_method": "pattern_fallback",
    "smtp_code": None,
    "smtp_message": None,
    "mx_host": "mx-in.g.apple.com",
    "patterns_tried": 8,
    "verification_time_ms": 20073,
    "error": "SMTP verification blocked/timeout - using pattern-based guess",
}


class SmartEmailStarterTests(unittest.TestCase):
    def test_build_contact_validates_and_normalizes(self) -> None:
        contact = fetch_smart_email.build_contact(" Tim ", "Cook", "@Apple.COM")
        self.assertEqual(contact, {"first_name": "Tim", "last_name": "Cook", "domain": "apple.com"})
        with self.assertRaises(ValueError):
            fetch_smart_email.build_contact("", "Cook", "apple.com")
        with self.assertRaises(ValueError):
            fetch_smart_email.build_contact("Tim", "Cook", "https://apple.com")
        with self.assertRaises(ValueError):
            fetch_smart_email.build_contact("Tim", "Cook", "localhost")

    def test_parse_contact_arg(self) -> None:
        contact = fetch_smart_email.parse_contact_arg("Satya,Nadella,Microsoft.com")
        self.assertEqual(contact["domain"], "microsoft.com")
        with self.assertRaises(ValueError):
            fetch_smart_email.parse_contact_arg("Tim Cook apple.com")

    def test_parse_contacts_csv_with_header(self) -> None:
        contacts = fetch_smart_email.parse_contacts_csv(
            "first_name,last_name,domain\nTim,Cook,apple.com\n\nSatya,Nadella,microsoft.com\n"
        )
        self.assertEqual(len(contacts), 2)
        self.assertEqual(contacts[1]["first_name"], "Satya")

    def test_parse_contacts_csv_without_header(self) -> None:
        contacts = fetch_smart_email.parse_contacts_csv("Tim,Cook,apple.com\n")
        self.assertEqual(contacts[0]["domain"], "apple.com")
        with self.assertRaises(ValueError):
            fetch_smart_email.parse_contacts_csv("Tim,Cook\n")

    def test_parse_contacts_json_file(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "contacts.json"
            path.write_text(json.dumps({"contacts": [{"first_name": "Tim", "last_name": "Cook", "domain": "apple.com"}]}))
            contacts = fetch_smart_email.parse_contacts_file(str(path))
        self.assertEqual(contacts, [{"first_name": "Tim", "last_name": "Cook", "domain": "apple.com"}])

    def test_build_input_clamps_and_validates(self) -> None:
        payload = fetch_smart_email.build_input(
            [{"first_name": "Tim", "last_name": "Cook", "domain": "apple.com"}],
            max_patterns=99,
            level="SMTP",
            detect_catch_all=False,
            timeout=1,
        )
        self.assertEqual(payload["maxPatternsToTest"], 14)
        self.assertEqual(payload["timeout"], 3)
        self.assertEqual(payload["verificationLevel"], "smtp")
        self.assertFalse(payload["detectCatchAll"])
        with self.assertRaises(ValueError):
            fetch_smart_email.build_input([], level="smtp")
        with self.assertRaises(ValueError):
            fetch_smart_email.build_input(
                [{"first_name": "Tim", "last_name": "Cook", "domain": "apple.com"}], level="guess"
            )

    def test_build_run_url_encodes_caps(self) -> None:
        url = fetch_smart_email.build_run_url(max_charge_usd=0.05, run_timeout_secs=300)
        self.assertIn("/acts/benthepythondev~smart-email-finder-verifier/run-sync-get-dataset-items?", url)
        self.assertIn("maxTotalChargeUsd=0.0500", url)
        self.assertIn("timeout=300", url)
        self.assertNotIn("?", fetch_smart_email.build_run_url())

    def test_confidence_band_and_needs_review(self) -> None:
        self.assertEqual(fetch_smart_email.confidence_band(90), "high")
        self.assertEqual(fetch_smart_email.confidence_band(50), "medium")
        self.assertEqual(fetch_smart_email.confidence_band(45), "low")
        self.assertEqual(fetch_smart_email.confidence_band(None), "none")
        verified = fetch_smart_email.normalize_row(VERIFIED_ROW)
        self.assertFalse(verified["needs_review"])
        self.assertEqual(verified["confidence_band"], "high")
        fallback = fetch_smart_email.normalize_row(FALLBACK_ROW)
        self.assertTrue(fallback["needs_review"])
        self.assertEqual(fallback["confidence_band"], "low")
        catch_all = fetch_smart_email.normalize_row(dict(VERIFIED_ROW, is_catch_all=True, confidence_score=85))
        self.assertTrue(catch_all["needs_review"])
        missing = fetch_smart_email.normalize_row({"email": None, "confidence_score": 50})
        self.assertFalse(missing["needs_review"])
        self.assertEqual(missing["confidence_band"], "none")

    def test_flatten_and_csv_keep_all_columns(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "found.csv"
            fetch_smart_email.write_csv([FALLBACK_ROW], str(path))
            with path.open(encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["confidence_band"], "low")
        self.assertEqual(rows[0]["needs_review"], "True")
        self.assertEqual(rows[0]["verification_method"], "pattern_fallback")
        self.assertEqual(list(rows[0].keys()), fetch_smart_email.CSV_COLUMNS)

    def test_python_cli_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            contacts = Path(folder) / "contacts.csv"
            contacts.write_text("first_name,last_name,domain\nTim,Cook,apple.com\n")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "python" / "fetch_smart_email.py"),
                    "--contacts-file", str(contacts),
                    "--contact", "Satya,Nadella,microsoft.com",
                    "--level", "MX",
                    "--max-patterns", "20",
                    "--smtp-timeout", "1",
                    "--no-catch-all",
                    "--max-charge", "0.05",
                    "--dry-run",
                ],
                capture_output=True, text=True, check=True,
            )
        preview = json.loads(proc.stdout)
        self.assertEqual(len(preview["input"]["contacts"]), 2)
        self.assertEqual(preview["input"]["verificationLevel"], "mx")
        self.assertEqual(preview["input"]["maxPatternsToTest"], 14)
        self.assertEqual(preview["input"]["timeout"], 3)
        self.assertFalse(preview["input"]["detectCatchAll"])
        self.assertIn("maxTotalChargeUsd=0.0500", preview["url"])

    def test_python_cli_rejects_bad_contact(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(ROOT / "python" / "fetch_smart_email.py"), "--contact", "bad", "--dry-run"],
            capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("Input error", proc.stderr)

    def test_node_cli_dry_run(self) -> None:
        proc = subprocess.run(
            [
                "node",
                str(ROOT / "node" / "fetch_smart_email.mjs"),
                "--contact", "Tim,Cook,apple.com",
                "--level", "mx",
                "--max-patterns", "8",
                "--smtp-timeout", "10",
                "--min-confidence", "50",
                "--max-charge", "0.10",
                "--dry-run",
            ],
            capture_output=True, text=True, check=True,
        )
        preview = json.loads(proc.stdout)
        self.assertEqual(preview["input"]["contacts"][0]["domain"], "apple.com")
        self.assertEqual(preview["input"]["verificationLevel"], "mx")
        self.assertEqual(preview["input"]["timeout"], 10)
        self.assertIn("maxTotalChargeUsd=0.1000", preview["url"])

    def test_node_helpers(self) -> None:
        proc = subprocess.run(
            [
                "node", "--input-type=module", "-e",
                f"import {{normalizeRow, flattenRow, toCsv, parseContactsCsv, buildInput}} from {json.dumps(str(ROOT / 'node' / 'fetch_smart_email.mjs'))};"
                f"const row = {json.dumps(FALLBACK_ROW)};"
                f"const parsed = parseContactsCsv('first_name,last_name,domain\\nTim,Cook,apple.com\\n');"
                f"const built = buildInput({{contacts: parsed, maxPatterns: 99, level: 'SMTP', timeout: 1}});"
                f"console.log(JSON.stringify({{normal: normalizeRow(row), flat: flattenRow(row), csv: toCsv([row]), built}}));",
            ],
            capture_output=True, text=True, check=True, cwd=str(ROOT),
        )
        result = json.loads(proc.stdout)
        self.assertTrue(result["normal"]["needs_review"])
        self.assertEqual(result["normal"]["confidence_band"], "low")
        self.assertEqual(result["flat"]["verification_method"], "pattern_fallback")
        self.assertIn("pattern_fallback", result["csv"])
        self.assertEqual(result["built"]["maxPatternsToTest"], 14)
        self.assertEqual(result["built"]["timeout"], 3)
        self.assertEqual(result["built"]["verificationLevel"], "smtp")


if __name__ == "__main__":
    unittest.main()
