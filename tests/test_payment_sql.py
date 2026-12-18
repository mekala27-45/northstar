"""Exercise the offline scorer, including the deliberately misleading controls."""

import json
import unittest
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts import evaluate_payment_sql as lab


class PaymentSQLTests(unittest.TestCase):
    def test_reference_counts_each_eligible_payment_once(self) -> None:
        totals = {key: lab.reference(case) for key, case in lab.CASES.items()}
        self.assertEqual(
            totals,
            {
                "fanout": Decimal("110.00"),
                "equal": Decimal("100.00"),
                "split": Decimal("50.00"),
                "status": Decimal("60.00"),
                "empty": Decimal("0.00"),
                "cents": Decimal("0.30"),
            },
        )

    def test_join_inflates_total_and_distinct_loses_real_payments(self) -> None:
        output = lab.evaluate()
        cases = {case["id"]: case["results"] for case in output["cases"]}
        self.assertEqual(cases["fanout"]["Q1"], {"actual": "170.00", "delta": "60.00", "passed": False})
        self.assertTrue(cases["fanout"]["Q2"]["passed"])
        self.assertEqual(cases["equal"]["Q2"]["delta"], "-50.00")
        self.assertEqual(cases["split"]["Q1"]["actual"], "100.00")
        self.assertEqual(cases["split"]["Q2"]["actual"], "25.00")
        self.assertEqual(cases["empty"]["Q1"], {"actual": None, "delta": None, "passed": False})
        self.assertEqual(
            {q["id"]: (q["passed"], q["total"]) for q in output["queries"]},
            {"Q1": (3, 6), "Q2": (4, 6), "Q3": (6, 6), "Q4": (6, 6)},
        )
        self.assertEqual({q["id"] for q in output["quality"]}, set(lab.INVALID))

    def test_item_multiplicity_should_never_change_payments(self) -> None:
        base = lab.CASES["cents"]
        more_items = replace(base, items=((101, "0.10"), (101, "0.15"), (101, "0.05")))
        self.assertEqual(lab.reference(base), lab.reference(more_items))
        results = lab.score("three-items", more_items)["results"]
        self.assertEqual(results["Q1"]["actual"], "0.90")
        for key in ("Q3", "Q4"):
            self.assertEqual(results[key]["actual"], "0.30")

    def test_invalid_data_never_reaches_duckdb(self) -> None:
        with patch.object(lab.duckdb, "connect") as connect:
            for name, case in lab.INVALID.items():
                with self.subTest(name=name), self.assertRaises(ValueError):
                    lab.score(name, case)
            connect.assert_not_called()

    def test_rejects_bad_amounts_before_rounding(self) -> None:
        for value in ("NaN", "Infinity", "unknown", "10000000000000000.00", "0.001"):
            case = replace(lab.CASES["cents"], payments=((101, value),))
            with self.subTest(value=value), self.assertRaises(ValueError):
                lab.reference(case)

    def test_published_report_matches_current_execution(self) -> None:
        report = lab.OUTPUT.read_text(encoding="utf-8")
        self.assertEqual(report, lab.render())
        self.assertEqual(json.loads(report)["version"], 1)

    def test_check_rejects_missing_or_stale_evidence_without_writing(self) -> None:
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "report.json"
            with patch.object(lab, "OUTPUT", path), patch("sys.argv", ["evaluate_payment_sql", "--check"]):
                with self.assertRaises(SystemExit):
                    lab.main()
                self.assertFalse(path.exists())
                path.write_text("{}", encoding="utf-8")
                with self.assertRaises(SystemExit):
                    lab.main()
                self.assertEqual(path.read_text(encoding="utf-8"), "{}")
