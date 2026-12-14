"""Black-box checks for cadmax.py using synthetic CSV exports."""

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


CLI = Path(__file__).resolve().parents[1] / "cadmax.py"
HEADER = ("name", "x_mm", "y_mm", "width_mm", "depth_mm")
TABLE = ("Table", -10, 0, 800, 600)


class CliTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.cad = self.root / "CAD plan.csv"
        self.max_file = self.root / "Max scene.csv"
        self.report = self.root / "result.json"
        self.html = self.root / "result.html"
        self.write_csv(self.cad, [TABLE])
        self.write_csv(self.max_file, [TABLE])

    @staticmethod
    def write_csv(path, rows, header=HEADER, encoding="utf-8"):
        with path.open("w", encoding=encoding, newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(header)
            writer.writerows(rows)

    def invoke(self, expected, *options):
        result = subprocess.run(
            [sys.executable, str(CLI), str(self.cad), str(self.max_file),
             *map(str, options)],
            cwd=self.root,
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, expected, (result.stdout, result.stderr))
        self.assertNotIn(b"Traceback", result.stderr)

    def items(self):
        return json.loads(self.report.read_text(encoding="utf-8"))["items"]

    def test_unicode_bom_quoted_names_and_both_reports(self):
        name = 'Straße, "مكتب" <script>alert(1)</script>'
        self.write_csv(self.cad, [(name, *TABLE[1:])], encoding="utf-8-sig")
        self.write_csv(self.max_file, [("  " + name.replace("ß", "SS") + " ", *TABLE[1:])])
        self.invoke(0, "--html", self.html, "--json", self.report)
        item, = self.items()
        self.assertEqual(item["name"].strip().casefold(), name.casefold())
        self.assertEqual(item["status"], "ok")
        page = self.html.read_text(encoding="utf-8").lower()
        self.assertIn("مكتب", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script>alert(1)</script>", page)

    def test_default_tolerance_includes_one_mm_and_ignores_position(self):
        self.write_csv(self.max_file, [("Table", -24, 30, 801, 599)])
        self.invoke(0, "--json", self.report)
        item, = self.items()
        self.assertEqual(item["status"], "ok")
        self.assertEqual(item["delta_mm"], {"width": 1, "depth": -1, "x": -14, "y": 30})

    def test_position_checks_each_axis_independently(self):
        for x, y, expected in [(-8, -2, 0), (-12.01, 0, 1), (-10, 2.01, 1)]:
            with self.subTest(x=x, y=y):
                self.write_csv(self.max_file, [("Table", x, y, 800, 600)])
                self.invoke(expected, "--position", "--tolerance", "2")

    def test_fractional_tolerance_includes_decimal_boundary(self):
        self.write_csv(self.cad, [("Table", -10, 0, "800.1", "600.2")])
        self.write_csv(self.max_file, [("Table", -10, 0, "800.2", "600.1")])
        self.invoke(0, "--tolerance", "0.1")
        self.invoke(1, "--tolerance", "0.099")

    def test_mismatch_and_unpaired_items(self):
        self.write_csv(self.cad, [TABLE, ("Chair", 0, 0, 420, 420)])
        self.write_csv(self.max_file, [
            ("Desk", 5, 0, 1200, 500),
            ("table", -10, 0, 800, 598),
        ])
        self.invoke(1, "--json", self.report)
        items = self.items()
        self.assertEqual(len(items), 3)
        by_name = {row["name"].casefold(): row for row in items}
        self.assertEqual(by_name["table"]["status"], "mismatch")
        self.assertEqual(by_name["table"]["delta_mm"]["depth"], -2)
        for name, status, counts in [("chair", "cad_only", (1, 0)), ("desk", "max_only", (0, 1))]:
            item = by_name[name]
            self.assertEqual(item["status"], status)
            self.assertEqual((len(item["cad"]), len(item["max"])), counts)
            self.assertIsNone(item["delta_mm"])

    def test_duplicate_names_are_reported_once_with_every_source_row(self):
        chair = ("Chair", 0, 0, 420, 420)
        self.write_csv(self.cad, [TABLE, TABLE, chair])
        self.write_csv(self.max_file, [TABLE, chair, ("  CHAIR ", 1, 2, 424, 423)])
        self.invoke(1, "--json", self.report)
        items = self.items()
        self.assertEqual(len(items), 2)
        self.assertCountEqual([item["name"].strip().casefold() for item in items], ["table", "chair"])
        for item in items:
            self.assertEqual(item["status"], "ambiguous")
            self.assertIsNone(item["delta_mm"])
            counts = (2, 1) if item["name"].strip().casefold() == "table" else (1, 2)
            self.assertEqual((len(item["cad"]), len(item["max"])), counts)

    def test_invalid_headers_and_empty_exports(self):
        for header in [HEADER[:-1], (*HEADER[:-1], "height_mm")]:
            with self.subTest(header=header):
                self.write_csv(self.cad, [TABLE[:len(header)]], header=header)
                self.invoke(2)
        self.write_csv(self.cad, [])
        self.invoke(2)
        self.cad.write_bytes(b"")
        self.invoke(2)

    def test_invalid_rows_fail_even_when_position_is_not_compared(self):
        for row in [
            ("  ", 0, 0, 400, 500),
            ("Chair", "nan", 0, 400, 500),
            ("Chair", 0, 0, "inf", 500),
            ("Chair", 0, 0, 400, "-Infinity"),
            ("Chair", 0, 0, "wide", 500),
            ("Chair", 0, 0, 400),
            ("Chair", 0, 0, 400, 500, "extra"),
        ]:
            with self.subTest(row=row):
                self.write_csv(self.max_file, [TABLE, row])
                self.invoke(2)

    def test_invalid_options_and_missing_input(self):
        for value in ["-1", "NaN", "Inf", "invalid"]:
            with self.subTest(tolerance=value):
                self.invoke(2, "--tolerance", value)
        self.invoke(2, "--unknown-option")
        self.max_file = self.root / "missing.csv"
        self.invoke(2)

    def test_existing_reports_and_source_files_are_never_overwritten(self):
        for flag, path in [("--html", self.html), ("--json", self.report)]:
            with self.subTest(flag=flag):
                path.write_bytes(b"previous report")
                self.invoke(2, flag, path)
                self.assertEqual(path.read_bytes(), b"previous report")
        original = self.cad.read_bytes()
        self.invoke(2, "--html", self.cad)
        self.assertEqual(self.cad.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
