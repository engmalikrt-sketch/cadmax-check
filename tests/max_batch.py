"""Only for 3dsmaxbatch.exe in a fresh empty process. No scene file needed."""

import runpy
import tempfile
from pathlib import Path

from pymxs import runtime as rt


def check():
    if not rt.maxOps.isInNonInteractiveMode() or rt.objects.count:
        raise RuntimeError("Use 3ds Max Batch with an empty scene.")
    root = Path(__file__).resolve().parents[1]
    compare = runpy.run_path(str(root / "max" / "compare_selection.py"))["compare_selection"]
    plan = root / "examples" / "plan.csv"
    mm = float(rt.units.decodeValue("1000mm")) / 1000
    box = rt.box(name="Kitchen island", width=2400*mm, length=900*mm, height=900*mm,
                 pos=rt.point3(2400*mm, 1650*mm, 0))
    rt.select(box)
    for rotated, expected in ((False, "ok"), (True, "mismatch")):
        if rotated:
            rt.rotate(box, rt.angleaxis(90, rt.point3(0, 0, 1)))
        result = compare(rt, plan, True)
        item = next(i for i in result["items"] if i["name"] == "Kitchen island")
        if item["status"] != expected:
            raise AssertionError(item)
        delta = item["delta_mm"]
        target = -1500 if rotated else 0
        if max(abs(delta["width"] - target), abs(delta["depth"] + target),
               abs(delta["x"]), abs(delta["y"])) > 0.01:
            raise AssertionError(delta)
    from cadmax_check.core import save_reports
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "check.html"
        save_reports(result, html_path=path)
        if "Kitchen island" not in path.read_text(encoding="utf-8"):
            raise AssertionError("Missing item in report.")
    print("CadMax Check passed the 3ds Max Batch test.")


if __name__ == "__main__":
    check()
