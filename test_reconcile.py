import csv
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path
from reconcile import reconcile

BASE = dict(stable_opportunity_id="private-id", source_record_version="v1",
            crm_state="closed_won", crm_amount="0.10", crm_currency="USD",
            report_membership="included", report_amount="0.10", report_currency="USD",
            report_surface="attribution", report_reference="2026-10", memo="private,note")


def build(*changes):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=BASE.keys())
    writer.writeheader()
    writer.writerows(BASE | x for x in changes)
    return stream.getvalue()


def audit(*changes):
    return reconcile(io.StringIO(build(*changes)))


class Check(unittest.TestCase):
    def test_duplicate(self):
        result = audit({}, dict(memo="other\nactivity", crm_amount="0.1"))
        self.assertEqual(result["totals"]["USD"]["won"], "0.10")
        self.assertEqual(result["additional_rows"], 1)
        self.assertNotIn("private", json.dumps(result))

    def test_separate_deals(self):
        r = audit({}, dict(stable_opportunity_id="b", crm_amount="0.20", report_amount="0.20"))
        self.assertEqual(r["totals"]["USD"]["won"], "0.30")

    def test_conflict(self):
        for change in (dict(source_record_version="v2"), dict(crm_state="open"),
                       dict(crm_amount="2.00"), dict(report_membership="unknown")):
            r = audit({}, change, {})
            self.assertEqual(r["totals"], {})
            self.assertEqual(r["review"], [{"records": [1, 2, 3], "reason": "conflicting_records"}])

    def test_open(self):
        self.assertEqual(audit(dict(crm_state="open"))["totals"]["USD"]["open"], "0.10")

    def test_unknown(self):
        self.assertEqual(audit(dict(report_membership="unknown", report_amount=""))["outcomes"],
                         {"membership_unknown": 1})

    def test_excluded(self):
        self.assertFalse(audit(dict(report_membership="excluded", report_amount="0"))["review"])
        self.assertTrue(audit(dict(report_membership="excluded"))["review"])

    def test_missing(self):
        self.assertEqual(audit(dict(report_amount=""))["outcomes"], {"missing_report_amount": 1})

    def test_lost(self):
        self.assertEqual(audit(dict(crm_state="closed_lost"))["outcomes"], {"included_lost": 1})

    def test_mismatch(self):
        self.assertEqual(audit(dict(report_amount="215"))["outcomes"], {"amount_mismatch": 1})

    def test_currency(self):
        self.assertEqual(audit(dict(report_currency="EUR"))["outcomes"], {"currency_mismatch": 1})
        self.assertEqual(len(audit({}, dict(stable_opportunity_id="2", crm_currency="EUR",
                                            report_currency="EUR"))["totals"]), 2)

    def test_invalid(self):
        for value in ("NaN", "1E12", "1,000", "-1", "", "2.0000001", "0.01usd"):
            with self.assertRaises(ValueError):
                audit(dict(crm_amount=value))

    def test_scope(self):
        for change in (dict(report_reference="Nov"), dict(report_surface="another"),
                       dict(stable_opportunity_id=" "), dict(source_record_version="")):
            with self.assertRaises(ValueError):
                audit({}, change)

    def test_bad_shape(self):
        for text in ("", build(), build({}) + "x,y", build({}).replace("memo", "crm_state")):
            with self.assertRaises(ValueError):
                reconcile(io.StringIO(text))

    def test_cli(self):
        for data, code in [(build({}), 0), (build(dict(report_amount="")), 1),
                           (build(dict(crm_amount="private-bad-value")), 2)]:
            p = subprocess.run([sys.executable, str(Path(__file__).with_name("reconcile.py")),
                                "--fail-on-review", "-"], input="\ufeff"+data,
                               text=True, capture_output=True)
            self.assertEqual(p.returncode, code)
            self.assertNotIn("private", p.stdout + p.stderr)
