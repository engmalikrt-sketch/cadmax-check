"""Create a single offline report. All exported strings are untrusted text."""

from decimal import Decimal
from html import escape
from pathlib import Path
from string import Template

LABEL = {"ok": "Matched", "mismatch": "Difference", "ambiguous": "Duplicate",
         "cad_only": "CAD only", "max_only": "Max only"}
MEASURES = {"width": "Width", "depth": "Depth", "x": "Centre X", "y": "Centre Y"}


def format_mm(number, signed=False):
    if not number:
        return "0"
    result = format(number, "+f" if signed else "f")
    return result.rstrip("0").rstrip(".") if "." in result else result


def outline(rows, position):
    """Use a common scale and project positive world Y up in the diagram."""
    boxes = []
    for kind, records in rows:
        for row in records:
            w, h = row["width_mm"], row["depth_mm"]
            x = row["x_mm"] if position else Decimal(0)
            y = row["y_mm"] if position else Decimal(0)
            boxes.append((kind, x - w / 2, -y - h / 2, w, h))
    left = min(x for _, x, _, _, _ in boxes)
    top = min(y for _, _, y, _, _ in boxes)
    width = max(x + w for _, x, _, w, _ in boxes) - left
    height = max(y + h for _, _, y, _, h in boxes) - top
    scale = min(520 / width, 178 / height)
    svg = ['<svg viewBox="0 0 660 258" role="img" aria-label="XY footprint comparison">']
    for kind, x, y, w, h in boxes:
        px = 330 + (x - left - width / 2) * scale
        py = 129 + (y - top - height / 2) * scale
        a, b = w * scale, h * scale
        cx, cy = px + a / 2, py + b / 2
        svg.append(f'<g class="{kind}"><rect x="{px:.5f}" y="{py:.5f}" '
                   f'width="{a:.5f}" height="{b:.5f}"/>'
                   f'<path d="M{cx-6:.3f},{cy:.3f}h12 M{cx:.3f},{cy-6:.3f}v12"/></g>')
    svg.append('<g class="axis"><path d="M23 214v21h21 M20 218l3-4 3 4 M40 232l4 3-4 3"/>'
               '<text x="19" y="209">Y</text><text x="49" y="239">X</text></g></svg>')
    return "".join(svg)


def detail(item, index, position):
    status = item["status"]
    name = escape(item["name"])
    rows = [("cad", item["cad"]), ("max", item["max"])]
    delta = item["delta_mm"]
    parts = [f'<article id="row-{index}" data-status="{status}">',
             f'<div class="title"><h2 dir="auto">{name}</h2><span class="badge {status}">'
             f'{LABEL[status]}</span></div>']
    if status == "ambiguous" and not position:
        parts.append('<p>Several objects share this name. Compare one pair at a time.</p>')
    else:
        parts.append('<div class="canvas">' + outline(rows, position) + '</div>')
        parts.append('<div class="key"><span>AutoCAD</span><span>3ds Max</span>'
                     + ('World XY' if position else 'Centres aligned') + '</div>')
    parts.append('<div class="scroll"><table><thead><tr>')
    if delta is not None:
        parts.append('<th>Measure · mm</th><th>AutoCAD</th><th>3ds Max</th><th>Max − CAD</th>'
                     '</tr></thead><tbody>')
        for axis, label in MEASURES.items():
            if not position and axis in ("x", "y"):
                continue
            a, b = (format_mm(records[0][axis + "_mm"]) for _, records in rows)
            change = format_mm(delta[axis], True)
            css = ' class="alert"' if axis in item["outside"] else ""
            parts.append(f'<tr><th>{label}</th><td>{a}</td><td>{b}</td>'
                         f'<td{css}>{change}</td></tr>')
        explanation = "Highlighted differences exceed the tolerance on that axis." if item["outside"] else (
            "All checked measurements are within tolerance.")
    else:
        parts.append('<th>Source · mm</th><th>Width</th><th>Depth</th><th>Centre X</th>'
                     '<th>Centre Y</th></tr></thead><tbody>')
        for source, records in rows:
            for i, record in enumerate(records, start=1):
                label = "AutoCAD" if source == "cad" else "3ds Max"
                if len(records) > 1:
                    label += f" {i}"
                parts.append(f"<tr><th>{label}</th>")
                parts.extend(f'<td>{format_mm(record[axis + "_mm"])}</td>' for axis in MEASURES)
                parts.append("</tr>")
        explanation = {
            "ambiguous": "No pair chosen. Export one instance per name from each app to compare them.",
            "max_only": "No AutoCAD block in this export has the same name.",
            "cad_only": "No 3ds Max object in this export has the same name.",
        }[status]
    parts.append(f'</tbody></table></div><p>{explanation}</p></article>')
    return "".join(parts)


def render(report):
    template = Template(Path(__file__).with_name("viewer.html").read_text(encoding="utf-8"))
    items = report["items"]
    passed = report["counts"]["ok"]
    choices, panels = [], []
    # Keep dimensional differences ahead of position-only findings.
    ordered = sorted(items, key=lambda i: not bool({"width", "depth"}.intersection(i["outside"])))
    for index, item in enumerate(ordered):
        status = item["status"]
        text = LABEL[status]
        if status == "mismatch":
            size = bool({"width", "depth"}.intersection(item["outside"]))
            moved = bool({"x", "y"}.intersection(item["outside"]))
            text = "Size + XY" if size and moved else ("Size" if size else "Position")
        choices.append(f'<a href="#row-{index}" data-status="{status}"><bdi>{escape(item["name"])}</bdi>'
                       f'<span class="badge {status}">{text}</span></a>')
        panels.append(detail(item, index, report["position"]))
    return template.substitute(
        cad_file=escape(report["cad_file"]), max_file=escape(report["max_file"]),
        total=len(items), review=len(items) - passed, matched=passed,
        tolerance=format_mm(report["tolerance_mm"]),
        mode="Size + position" if report["position"] else "Size only",
        choices="".join(choices), panels="".join(panels))
