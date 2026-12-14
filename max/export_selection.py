"""Export selected geometry with Scripting > Run Script in 3ds Max."""

import csv
import math
import unicodedata
from pathlib import Path


HEADER = ("name", "x_mm", "y_mm", "width_mm", "depth_mm")


def collect_rows(rt, nodes=None):
    """Measure every selected node at the current time, or fail the whole export."""
    selection = list(rt.selection if nodes is None else nodes)
    if not selection:
        raise ValueError("Select one or more geometry objects first.")

    # Decode one metre first. In a centimetre scene 100 is exact in float32
    # but decoding a single millimetre directly can return 0.10000000149.
    units_per_mm = float(rt.units.decodeValue("1000mm")) / 1000
    if not math.isfinite(units_per_mm) or units_per_mm <= 0:
        raise ValueError("Check the scene's system unit scale.")

    world = rt.matrix3(1)
    rows = []
    for node in selection:
        name = node.name
        if not name.strip() or any(unicodedata.category(c) == "Cc" for c in name):
            raise ValueError("Each object needs a nonempty, single-line name.")
        if rt.isGroupHead(node):
            raise ValueError(f"{name!r} is a group. Select individual geometry members.")
        if rt.superClassOf(node) != rt.GeometryClass or rt.classOf(node) == rt.TargetObject:
            raise ValueError(f"{name!r} has no exportable geometry.")

        # Use world extents rather than a pivot or the current reference coordinate system.
        low, high = rt.nodeGetBoundingBox(node, world)
        x = (low.x + high.x) / 2 / units_per_mm
        y = (low.y + high.y) / 2 / units_per_mm
        width = (high.x - low.x) / units_per_mm
        depth = (high.y - low.y) / units_per_mm
        values = (x, y, width, depth)
        if not all(map(math.isfinite, values)) or round(min(width, depth), 6) <= 0:
            raise ValueError(f"{name!r} has invalid or zero-area XY bounds.")
        rows.append((name, *values))
    return rows


def write_rows(stream, rows):
    writer = csv.writer(stream)
    writer.writerow(HEADER)
    for name, *values in rows:
        writer.writerow([name, *(f"{v:.6f}" for v in values)])


def write_csv(path, rows):
    """Create a new UTF-8 file. Never replace an existing export."""
    with open(path, "x", encoding="utf-8", newline="") as stream:
        write_rows(stream, rows)


def main(rt):
    title = "CadMax Check"
    try:
        rows = collect_rows(rt)
        filename = rt.getSaveFileName(
            caption="Export to a new CSV file", types="CSV (*.csv)|*.csv|"
        )
        if not filename:
            return
        path = Path(filename)
        if not path.suffix:
            path = path.with_suffix(".csv")
        if path.suffix.lower() != ".csv":
            raise ValueError("Choose a filename ending in .csv.")
        write_csv(path, rows)
    except FileExistsError:
        rt.messageBox("That file already exists. Choose a new filename.", title=title)
    except (OSError, RuntimeError, ValueError, TypeError) as exc:
        rt.messageBox(f"Export failed. {exc}", title=title)
    else:
        rt.messageBox(f"Exported {len(rows)} object(s) to {path}", title=title)


if __name__ == "__main__":
    from pymxs import runtime

    main(runtime)
