"""Compare world XY footprints from AutoCAD and 3ds Max. Python 3.10+."""

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from .report import format_mm, render

HEADER = ("name", "x_mm", "y_mm", "width_mm", "depth_mm")
AXES = ("width", "depth", "x", "y")
STATES = ("mismatch", "ambiguous", "cad_only", "max_only", "ok")
NUMBER = re.compile(r"[+-]?(?:[0-9]{1,12}(?:\.[0-9]{0,8})?|\.[0-9]{1,8})")


def measurement(value):
    """Match the exporters' fixed-point precision. Avoid binary tolerance drift."""
    value = value.strip()
    if not NUMBER.fullmatch(value):
        raise ValueError("use a decimal in mm with up to 12 integer and 8 decimal digits")
    return Decimal(value)


def parse_tolerance(value):
    tolerance = measurement(value)
    if tolerance < 0:
        raise ValueError("tolerance must be non-negative")
    return tolerance


def read_export(path):
    """Index all rows, including repeated block names. Reject broken exports."""
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return read_rows(stream, path.name)


def read_rows(stream, source):
    groups = defaultdict(list)
    reader = csv.reader(stream, strict=True)
    try:
        if next(reader, None) != list(HEADER):
            raise ValueError(f"expected header {','.join(HEADER)}")
        for row in reader:
            if len(row) != len(HEADER):
                raise ValueError(f"expected five columns, found {len(row)}")
            name = row[0].strip()
            if not name or any(unicodedata.category(c) == "Cc" for c in row[0]):
                raise ValueError("expected a nonempty name without control characters")
            record = {"name": name}
            for field, raw in zip(HEADER[1:], row[1:]):
                try:
                    record[field] = measurement(raw)
                except ValueError as error:
                    raise ValueError(f"{field} must be a number. {error}") from error
            if min(record["width_mm"], record["depth_mm"]) <= 0:
                raise ValueError("width and depth must both be positive")
            key = unicodedata.normalize("NFC", name.casefold())
            groups[key].append(record)
        if not groups:
            raise ValueError("the export contains no objects")
    except (csv.Error, ValueError) as error:
        raise ValueError(f"{source}, line {max(1, reader.line_num)}: {error}") from error
    return groups


def compare(cad_path, max_path, tolerance=Decimal("1"), position=False):
    """Return a report with exact signed differences, in mm, for unique pairs."""
    if cad_path.samefile(max_path):
        raise ValueError("Choose two different files for AutoCAD and 3ds Max.")
    return compare_groups(read_export(cad_path), read_export(max_path), cad_path.name,
                          max_path.name, tolerance=tolerance, position=position)


def compare_groups(cad, scene, cad_name, max_name, *, tolerance=Decimal("1"), position=False):
    items = []
    checked = AXES if position else AXES[:2]
    for key in sorted(cad.keys() | scene.keys()):
        a, b = cad.get(key, []), scene.get(key, [])
        delta, outside = None, []
        if len(a) > 1 or len(b) > 1:
            status = "ambiguous"
        elif not a:
            status = "max_only"
        elif not b:
            status = "cad_only"
        else:
            delta = {k: b[0][k + "_mm"] - a[0][k + "_mm"] for k in AXES}
            outside = [k for k in checked if abs(delta[k]) > tolerance]
            status = "mismatch" if outside else "ok"
        items.append(dict(name=(a or b)[0]["name"], status=status, cad=a, max=b,
                          delta_mm=delta, outside=outside))
    items.sort(key=lambda item: STATES.index(item["status"]))
    counts = Counter(item["status"] for item in items)
    return dict(schema=1, cad_file=cad_name, max_file=max_name,
                tolerance_mm=tolerance, position=position,
                counts={s: counts[s] for s in STATES}, items=items)


def print_summary(report):
    for item in report["items"]:
        info = [f"{k} {format_mm(item['delta_mm'][k], True)} mm" for k in item["outside"]]
        if item["status"] == "ambiguous":
            info.append(f"{len(item['cad'])} CAD / {len(item['max'])} Max")
        print(f"{item['status']:10}  {item['name']}", *info, sep="  |  ")
    total = len(report["items"])
    print(f"{total} names, {total - report['counts']['ok']} to review")


def json_number(value):
    if isinstance(value, Decimal):
        return int(value) if value == int(value) else float(value)
    raise TypeError(f"Cannot encode {type(value).__name__}")


def save_reports(report, html_path=None, json_path=None):
    """Validate all destinations before creating any. Never truncate a file."""
    outputs = []
    for path, suffix in ((html_path, ".html"), (json_path, ".json")):
        if path is None:
            continue
        if path.suffix.lower() != suffix:
            raise ValueError(f"Use a {suffix} file for the {suffix[1:].upper()} report.")
        if path.exists() or path.is_symlink():
            raise ValueError(f"{path} already exists. Choose a new report name.")
        if not path.parent.is_dir():
            raise ValueError(f"Missing output directory {path.parent}")
    if html_path:
        outputs.append((html_path, render(report)))
    if json_path:
        outputs.append((json_path, json.dumps(report, ensure_ascii=False, indent=2,
                                              default=json_number, allow_nan=False) + "\n"))
    for path, data in outputs:
        with path.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(data)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cad", type=Path, help="AutoCAD CSV")
    parser.add_argument("scene", type=Path, help="3ds Max CSV")
    parser.add_argument("--tolerance", default="1", metavar="MM",
                        help="maximum absolute difference on each axis (default 1 mm)")
    parser.add_argument("--position", action="store_true", help="also compare centre X and Y")
    parser.add_argument("--html", type=Path, help="new self-contained HTML report")
    parser.add_argument("--json", type=Path, help="new JSON report")
    args = parser.parse_args(argv)
    try:
        report = compare(args.cad, args.scene, parse_tolerance(args.tolerance), args.position)
        save_reports(report, args.html, args.json)
        print_summary(report)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    return int(report["counts"]["ok"] != len(report["items"]))
