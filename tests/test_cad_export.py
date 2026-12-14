"""Check synthetic plan rows and, optionally, their native AutoCAD export."""

import csv
import os
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from cadmax_check import core


PLAN = (
    ("Check-01", 250, -180, 1200, 600),
    ("Check-01", -1500, 750, 1200, 600),
    ("Check-90", 1850, -180, 600, 1200),
    ("Scale-01", 600, 1250, 1200, 450),
    ("مكتب 01", 2400, 1250, 1500, 650),
    ("Kitchen island", 1700, 2800, 2400, 900),
)


class CadExportTests(unittest.TestCase):
    def test_mirrored_centre_and_rotated_extents(self):
        scene = (
            ("Scale-01", -600, 1250, 1200, 450),  # Mirror about world Y.
            ("Check-90", 1850, -180, 1200, 600),  # Quarter turn about centre.
            *PLAN[4:], PLAN[0],
        )
        with tempfile.TemporaryDirectory() as folder:
            plan_path, scene_path = Path(folder) / "plan.csv", Path(folder) / "scene.csv"
            for path, rows in ((plan_path, PLAN), (scene_path, scene)):
                with path.open("w", newline="", encoding="utf-8") as stream:
                    csv.writer(stream).writerows((core.HEADER, *rows))
            for position in (False, True):
                report = core.compare(plan_path, scene_path, position=position)
                items = {item["name"]: item for item in report["items"]}
                self.assertEqual(items["مكتب 01"]["status"], "ok")
                self.assertEqual(items["Check-01"]["status"], "ambiguous")
                self.assertEqual(items["Scale-01"]["outside"], ["x"] if position else [])
                self.assertEqual(items["Check-90"]["outside"], ["width", "depth"])

    def test_native_autocad_csv(self):
        filename = os.environ.get("CADMAX_AUTOCAD_CSV")
        if not filename:
            self.skipTest("Set CADMAX_AUTOCAD_CSV to the six-block export.")
        groups = core.read_export(Path(filename))
        actual = sorted(tuple(row[key] for key in core.HEADER)
                        for group in groups.values() for row in group)
        self.assertEqual(len(actual), len(PLAN))
        for observed, expected in zip(actual, sorted(PLAN)):
            self.assertEqual(observed[0], expected[0])
            for key, value, target in zip(core.HEADER[1:], observed[1:], expected[1:]):
                with self.subTest(block=expected[0], field=key):
                    self.assertAlmostEqual(value, target, delta=Decimal("0.001"))
