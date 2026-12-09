import unittest
from datetime import date

from finance_mcp.ledger import Ledger, ValidationError
from finance_mcp.seed import DEMO_MONTH

TODAY = date(2026, 12, 9)


def new_ledger():
    return Ledger(":memory:", today=lambda: TODAY)


class RecordTest(unittest.TestCase):
    def test_records_and_normalizes(self):
        row = new_ledger().record("2026-12-01", 42.9, "groceries", "  Weekly   groceries ")
        self.assertEqual(row, {"id": 1, "date": "2026-12-01", "amount": "42.90", "category": "groceries",
                               "kind": "expense", "description": "Weekly groceries"})

    def test_rejects_bad_amounts(self):
        ledger = new_ledger()
        for bad in (0, -10, "abc", 12.345, 100000.01, float("nan"), float("inf")):
            with self.subTest(amount=bad), self.assertRaises(ValidationError):
                ledger.record("2026-12-01", bad, "groceries", "x")

    def test_rejects_bad_dates(self):
        ledger = new_ledger()
        for bad in ("2026-02-30", "01/12/2026", "2026-12-10", ""):
            with self.subTest(date=bad), self.assertRaises(ValidationError):
                ledger.record(bad, 10, "groceries", "x")

    def test_rejects_unknown_category_and_lists_valid_ones(self):
        with self.assertRaises(ValidationError) as ctx:
            new_ledger().record("2026-12-01", 10, "Groceries", "x")
        self.assertIn("groceries, rent", str(ctx.exception))

    def test_rejects_empty_or_long_description(self):
        ledger = new_ledger()
        for bad in ("   ", "x" * 121):
            with self.assertRaises(ValidationError):
                ledger.record("2026-12-01", 10, "groceries", bad)

    def test_duplicate_needs_confirmation(self):
        ledger = new_ledger()
        ledger.record("2026-12-01", 10, "transport", "Bus card")
        with self.assertRaises(ValidationError) as ctx:
            ledger.record("2026-12-01", 10, "transport", "Bus card")
        self.assertIn("confirm_duplicate", str(ctx.exception))
        self.assertEqual(ledger.record("2026-12-01", 10, "transport", "Bus card", confirm_duplicate=True)["id"], 2)

    def test_nothing_is_stored_when_validation_fails(self):
        ledger = new_ledger()
        with self.assertRaises(ValidationError):
            ledger.record("2026-12-01", -5, "groceries", "x")
        self.assertEqual(ledger.month_summary("2026-12")["transactions"], 0)


class SummaryTest(unittest.TestCase):
    def test_demo_month_totals_are_exact_to_the_cent(self):
        ledger = new_ledger()
        for row in DEMO_MONTH:
            ledger.record(*row)
        summary = ledger.month_summary("2026-11")
        self.assertEqual((summary["income"], summary["expenses"], summary["net"]), ("6000.00", "2333.82", "3666.18"))
        self.assertEqual(summary["transactions"], 8)
        groceries = next(c for c in summary["by_category"] if c["category"] == "groceries")
        self.assertEqual((groceries["total"], groceries["count"]), ("609.62", 2))

    def test_float_sum_that_drifts_stays_exact(self):
        ledger = new_ledger()
        for i in range(10):
            ledger.record("2026-12-01", 0.1, "leisure", f"Coffee {i}")
        self.assertEqual(ledger.month_summary("2026-12")["expenses"], "1.00")  # adding 0.1 ten times with += in float gives 0.9999999999999999

    def test_month_is_validated(self):
        with self.assertRaises(ValidationError):
            new_ledger().month_summary("2026-13")

    def test_negative_net_is_formatted(self):
        ledger = new_ledger()
        ledger.record("2026-12-01", 10.05, "health", "Pharmacy")
        self.assertEqual(ledger.month_summary("2026-12")["net"], "-10.05")


if __name__ == "__main__":
    unittest.main()
