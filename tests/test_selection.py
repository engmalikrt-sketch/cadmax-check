"""The in-app comparison should behave like the standalone comparator."""

import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from cadmax_check import core
from max import compare_selection


class SelectionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.plan = self.root / "plan.csv"
        self.plan.write_text("name,x_mm,y_mm,width_mm,depth_mm\nUnit,0,0,801,600\n",
                             encoding="utf-8")
        self.rt = Mock(selection=[SimpleNamespace(name="Unit")])
        self.rt.isGroupHead.return_value = False
        self.rt.superClassOf.return_value = self.rt.GeometryClass
        self.rt.units.decodeValue.return_value = 100.0
        self.rt.nodeGetBoundingBox.return_value = (
            SimpleNamespace(x=0, y=-30), SimpleNamespace(x=80, y=30))
        self.rt.getOpenFileName.return_value = str(self.plan)
        self.rt.getSaveFileName.return_value = str(self.root / "check.html")
        self.rt.queryBox.return_value = True

    def test_tolerance_and_centres(self):
        initial = sys.path[:]
        for position, status in [(False, "ok"), (True, "mismatch")]:
            report = compare_selection.compare_selection(self.rt, self.plan, position)
            item, = report["items"]
            self.assertEqual(item["status"], status)
            self.assertEqual(item["outside"], ["x"] if position else [])
            self.assertEqual(item["delta_mm"]["width"], -1)
        self.assertEqual(sys.path, initial)

    @patch("max.compare_selection.webbrowser.open")
    def test_interactive_path_opens_only_new_report(self, launch):
        target = self.root / "check.html"
        compare_selection.main(self.rt)
        launch.assert_called_once_with(target.resolve().as_uri())
        self.assertIn("+400", target.read_text(encoding="utf-8"))
        compare_selection.main(self.rt)
        self.assertEqual(launch.call_count, 1)
        self.rt.messageBox.assert_called_once()
        self.assertEqual(len(list(self.root.iterdir())), 2)

    @patch("max.compare_selection.webbrowser.open")
    def test_cancelled_dialog_does_not_create_report(self, launch):
        self.rt.getSaveFileName.return_value = None
        compare_selection.main(self.rt)
        self.rt.getOpenFileName.return_value = None
        compare_selection.main(self.rt)
        self.assertEqual(list(self.root.iterdir()), [self.plan])
        launch.assert_not_called()

    def test_same_file_and_existing_second_output(self):
        with self.assertRaises(ValueError):
            core.compare(self.plan, self.plan)
        report = compare_selection.compare_selection(self.rt, self.plan, False)
        blocked = self.root / "already.json"
        blocked.write_text("keep", encoding="utf-8")
        with self.assertRaises(ValueError):
            core.save_reports(report, self.root / "check.html", blocked)
        self.assertFalse((self.root / "check.html").exists())
        self.assertEqual(blocked.read_text(encoding="utf-8"), "keep")

    def test_normalisation_and_malformed_input(self):
        import io
        header = ",".join(core.HEADER) + "\n"
        valid = header + "Café,0,1,3,2\nCAFE\u0301,0,0,3,2\n"
        self.assertEqual(len(core.read_rows(io.StringIO(valid), "objects")), 1)
        for invalid in ['"broken,0,1,2,3', 'A,1,1,0,4', 'B,0,0,-1,1', 'A\tB,0,0,1,1']:
            with self.subTest(row=invalid), self.assertRaises(ValueError):
                core.read_rows(io.StringIO(header + invalid), "objects")

    def test_example_counts(self):
        examples = Path(__file__).resolve().parents[1] / "examples"
        report = core.compare(examples / "plan.csv", examples / "scene.csv", position=True)
        self.assertEqual(report["counts"], dict(ok=4, mismatch=2, ambiguous=1,
                                               cad_only=1, max_only=1))


if __name__ == "__main__":
    unittest.main()
