"""Exercise the standalone exporter without importing 3ds Max."""

import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

from max.export_selection import collect_rows, main


class MaxExportTests(unittest.TestCase):
    def setUp(self):
        self.node = SimpleNamespace(name='Mesa, "غرب"')
        self.rt = Mock(selection=[self.node])
        self.rt.units.decodeValue.return_value = 100  # 100 cm in one metre.
        self.rt.superClassOf.return_value = self.rt.GeometryClass
        self.rt.isGroupHead.return_value = False
        self.rt.nodeGetBoundingBox.return_value = (
            SimpleNamespace(x=-30, y=25),
            SimpleNamespace(x=10, y=85),
        )

    def test_world_bounds_in_millimetres(self):
        self.assertEqual(collect_rows(self.rt), [(self.node.name, -100, 550, 400, 600)])
        self.rt.units.decodeValue.assert_called_once_with("1000mm")
        self.rt.matrix3.assert_called_once_with(1)
        self.rt.nodeGetBoundingBox.assert_called_once_with(self.node, self.rt.matrix3.return_value)

    def test_invalid_selection_aborts_before_save(self):
        for invalid in ("group", "camera", "target"):
            with self.subTest(kind=invalid):
                self.rt.selection = [self.node, SimpleNamespace(name=invalid)]
                self.rt.isGroupHead.side_effect = lambda n: n.name == "group"
                self.rt.superClassOf.side_effect = lambda n: (
                    self.rt.Camera if n.name == "camera" else self.rt.GeometryClass
                )
                self.rt.classOf.side_effect = lambda n: (
                    self.rt.TargetObject if n.name == "target" else self.rt.Box
                )
                main(self.rt)
                self.rt.getSaveFileName.assert_not_called()
                self.assertIn(invalid, self.rt.messageBox.call_args[0][0])

    def test_empty_or_unnamed_selection(self):
        with self.assertRaises(ValueError):
            collect_rows(self.rt, [])
        with self.assertRaises(ValueError):
            collect_rows(self.rt, [SimpleNamespace(name="  ")])
        with self.assertRaises(ValueError):
            collect_rows(self.rt, [SimpleNamespace(name="Bench\t01")])

    def test_invalid_units_and_bounds(self):
        for scale in (0, -1, float("inf")):
            self.rt.units.decodeValue.return_value = scale
            with self.assertRaises(ValueError):
                collect_rows(self.rt)
        self.rt.units.decodeValue.return_value = 1
        for y in (25, 24, float("nan")):
            self.rt.nodeGetBoundingBox.return_value[1].y = y
            with self.assertRaises(ValueError):
                collect_rows(self.rt)

    def test_cancel_does_nothing(self):
        self.rt.getSaveFileName.return_value = None
        main(self.rt)
        self.rt.messageBox.assert_not_called()

    def test_csv_round_trip_and_refusal_to_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "scene.csv"
            self.rt.getSaveFileName.return_value = str(path.with_suffix(""))
            main(self.rt)
            with path.open(encoding="utf-8", newline="") as stream:
                header, row = csv.reader(stream)
            self.assertEqual(header, ["name", "x_mm", "y_mm", "width_mm", "depth_mm"])
            self.assertEqual(row[0], self.node.name)
            self.assertEqual(list(map(float, row[1:])), [-100, 550, 400, 600])
            original = path.read_bytes()
            self.node.name = "Another object"
            main(self.rt)
            self.assertEqual(path.read_bytes(), original)
            self.assertIn("already exists", self.rt.messageBox.call_args[0][0])
