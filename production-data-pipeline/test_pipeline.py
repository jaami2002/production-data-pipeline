import sqlite3
import tempfile
import unittest
from pathlib import Path

from generate_data import generate
from pipeline import clean_row, run

GOOD = {"order_id": "1", "material_code": " mat001 ", "order_date": "05/09/2026",
        "planned_qty": "10", "produced_qty": "9", "plant": "p001"}


class CleaningTests(unittest.TestCase):
    def test_standardises_text_and_date(self):
        self.assertEqual(clean_row(GOOD, {"MAT001"}), ("1", "MAT001", "2026-09-05", 10, 9, "P001"))

    def test_rejects_bad_values(self):
        cases = {"material_code": ("", "missing_material"), "order_date": ("31/31/2026", "invalid_date"),
                 "planned_qty": ("-5", "invalid_quantity"),
                 "plant": (" ", "missing_plant")}
        for field, (value, reason) in cases.items():
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, reason):
                clean_row({**GOOD, field: value}, {"MAT001"})


class PipelineTests(unittest.TestCase):
    def test_rerun_does_not_duplicate_orders(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            generate(root / "raw", rows_per_month=200)
            args = (root / "raw", root / "w.db", root / "reports")
            first, second = run(*args), run(*args)
            db = sqlite3.connect(root / "w.db")
            count = db.execute("SELECT COUNT(*) FROM fact_production").fetchone()[0]
            db.close()
            self.assertEqual(first["loaded"], second["loaded"])
            self.assertEqual(count, first["loaded"])

    def test_missing_column_stops_the_run(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            generate(root / "raw", rows_per_month=10)
            (root / "raw" / "production_orders_2026_12.csv").write_text("order_id\n1\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "missing columns"):
                run(root / "raw", root / "w.db", root / "reports")
            self.assertFalse((root / "w.db").exists())


if __name__ == "__main__":
    unittest.main()
