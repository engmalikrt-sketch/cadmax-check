"""Run in 3ds Max to check a selection directly against an AutoCAD CSV."""

import io
from pathlib import Path
import runpy
import sys
import webbrowser


def compare_selection(rt, plan, position):
    # Keep this script runnable in place without a package installation.
    folder = Path(__file__).resolve().parent
    export = runpy.run_path(str(folder / "export_selection.py"))
    rows = export["collect_rows"](rt)
    buffer = io.StringIO(newline="")
    export["write_rows"](buffer, rows)
    buffer.seek(0)
    sys.path.insert(0, str(folder.parent))
    try:
        from cadmax_check import core
    finally:
        sys.path.pop(0)
    label = "Current selection"
    return core.compare_groups(core.read_export(plan), core.read_rows(buffer, label),
                               plan.name, label, position=position)


def main(rt):
    title = "CadMax Check"
    try:
        if not list(rt.selection):
            raise ValueError("Select one or more geometry objects first.")
        filename = rt.getOpenFileName(caption="Select the AutoCAD export", types="CSV (*.csv)|*.csv|")
        if not filename:
            return
        position = rt.queryBox(
            "Do the drawing and scene share the same origin and axes?\n\n"
            "Yes checks size and XY position. No checks size only.\n"
            "Tolerance is 1 mm per axis.", title=title)
        report = compare_selection(rt, Path(filename), position)
        filename = rt.getSaveFileName(caption="Create a new report", types="HTML (*.html)|*.html|")
        if not filename:
            return
        target = Path(filename)
        if not target.suffix:
            target = target.with_suffix(".html")
        from cadmax_check.core import save_reports
        save_reports(report, html_path=target)
    except (OSError, RuntimeError, TypeError, ValueError, ImportError) as exc:
        rt.messageBox(f"Could not compare the selection. {exc}", title=title)
        return
    try:
        if webbrowser.open(target.resolve().as_uri()):
            return
    except (OSError, webbrowser.Error):
        pass
    rt.messageBox(f"Open the report at {target}", title=title)


if __name__ == "__main__":
    from pymxs import runtime

    main(runtime)
