"""PinWeave: audit a normalized schematic geometry snapshot. No EDA or net access."""
import argparse
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def fields(obj, keys, where):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise ValueError(f"{where}: expected fields {', '.join(keys)}")


def add_id(value, seen, where):
    if not isinstance(value, str) or not value.strip() or value != value.strip():
        raise ValueError(f"{where}: expected a non-empty trimmed string ID")
    if value in seen:
        raise ValueError(f"{where}: duplicate ID {value}")
    seen.add(value)


def shapes(page, kind):
    key = "line" if kind == "wires" else "box"
    label = f"{page['id']}.{kind}"
    if not isinstance(page[kind], list):
        raise ValueError(f"{label}: expected array")
    seen = set()
    result = []
    for obj in page[kind]:
        fields(obj, ("id", key), label)
        add_id(obj["id"], seen, label)
        xy = obj[key]
        if not (isinstance(xy, list) and len(xy) == 4
                and all(type(n) in (int, Fraction) for n in xy)):
            raise ValueError(f"{label}.{obj['id']}: expected four finite numbers")
        x, y, u, v = xy
        if (x == u and y == v) or (key == "box" and (x == u or y == v)):
            raise ValueError(f"{label}.{obj['id']}: degenerate {key}")
        geom = xy if key == "line" else (min(x, u), min(y, v), max(x, u), max(y, v))
        result.append((f"{kind}/{obj['id']}", geom))
    return result


def overlaps(a, b):
    return all(max(a[k], b[k]) < min(a[k + 2], b[k + 2]) for k in (0, 1))


def enters(line, box):
    """Intersect the segment parameter interval with both open coordinate slabs."""
    lo, hi = 0, 1
    for k in (0, 1):
        p, delta = line[k], line[k + 2] - line[k]
        if delta == 0:
            if not box[k] < p < box[k + 2]:
                return False
            continue
        a = Fraction(box[k] - p, delta)
        b = Fraction(box[k + 2] - p, delta)
        lo, hi = max(lo, min(a, b)), min(hi, max(a, b))
        if lo >= hi:
            return False
    return True


def shares_length(a, b):
    """A point, including a T junction, is not a shared segment."""
    dx, dy = a[2] - a[0], a[3] - a[1]
    for j in (0, 2):
        if dx * (b[j + 1] - a[1]) != dy * (b[j] - a[0]):
            return False
    axis = 0 if dx else 1
    p, q = sorted(a[axis::2])
    r, s = sorted(b[axis::2])
    return max(p, r) < min(q, s)


def audit(data):
    fields(data, ("expected_pages", "pages"), "snapshot")
    if not isinstance(data["expected_pages"], list) or not data["expected_pages"]:
        raise ValueError("expected_pages: supply an independent non-empty page list")
    if not isinstance(data["pages"], list):
        raise ValueError("pages: expected array")
    expected, seen, issues = set(), set(), []
    for name in data["expected_pages"]:
        add_id(name, expected, "expected_pages")

    def flag(code, page_id, *objects):
        issues.append({"code": code, "page": page_id, "objects": list(objects)})

    for page in data["pages"]:
        if isinstance(page, dict):
            page = {"markers": [], **page}
        fields(page, ("id", "bodies", "texts", "wires", "markers"), "page")
        name = page["id"]
        add_id(name, seen, "pages")
        if name not in expected:
            flag("EXTRA_PAGE", name)
        bodies, texts, wires = (shapes(page, k) for k in ("bodies", "texts", "wires"))
        markers = shapes(page, "markers")
        if not (bodies or texts or wires):
            flag("EMPTY_PAGE", name)
        for boxes, code in ((bodies, "BODY_OVERLAP"), (texts, "TEXT_OVERLAP")):
            for (a, box), (b, other) in combinations(boxes, 2):
                if overlaps(box, other):
                    flag(code, name, a, b)
        for tid, text in texts:
            for mid, marker in markers:
                if overlaps(text, marker):
                    flag("TEXT_ON_MARKER", name, tid, mid)
            for bid, body in bodies:
                if overlaps(text, body):
                    flag("TEXT_ON_BODY", name, tid, bid)
        for wid, line in wires:
            if line[0] != line[2] and line[1] != line[3]:
                flag("DIAGONAL", name, wid)
            for boxes, code in ((bodies, "WIRE_IN_BODY"), (texts, "WIRE_IN_TEXT")):
                for ident, box in boxes:
                    if enters(line, box):
                        flag(code, name, wid, ident)
        for (a, line), (b, other) in combinations(wires, 2):
            if shares_length(line, other):
                flag("WIRE_OVERLAP", name, a, b)
    for name in sorted(expected - seen):
        flag("MISSING_PAGE", name)
    return {"scope": "geometry_only", "pages_checked": len(seen), "issues": issues}


def focus(snapshot, net):
    """Locate actual wire endpoints and visible annotations, without guessing text size."""
    ids, lines, points = set(), [], {}
    for wire in snapshot["wires"]:
        if wire["net"] != net:
            continue
        add_id(wire["id"], ids, "wires")
        raw = wire["line"]
        for row in (raw if raw and isinstance(raw[0], list) else [raw]):
            if not row or len(row) % 4 or not all(type(v) in (int, Fraction) for v in row):
                raise ValueError("expected native segment tuples")
            for i in range(0, len(row), 4):
                a, b = tuple(row[i:i+2]), tuple(row[i+2:i+4])
                lines.append((a,b))
                points.setdefault(a,set()).add(b)
                points.setdefault(b,set()).add(a)
    if not lines:
        raise ValueError("no wires for this net on the requested page")
    attrs = [{k:attr[k] for k in ("id","value","x","y")} for attr in snapshot["attributes"]
             if attr["parent"] in ids]
    return {"scope":"anchors_only", "page":snapshot["page"], "net":net, "segments":len(lines),
            "branch_candidates":sorted(p for p,ends in points.items() if len(ends)>=3),
            "attributes":attrs}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--net", help="locate split branches and label anchors in a native snapshot")
    args = parser.parse_args()
    try:
        data = json.loads(args.snapshot.read_text(encoding="utf-8-sig"),
                          object_pairs_hook=unique_keys, parse_float=Fraction)
        if args.net is not None:
            print(json.dumps(focus(data, args.net), default=float, allow_nan=False))
            return 0
        report = audit(data)
    except (ValueError, TypeError, IndexError, KeyError, OSError, RecursionError, OverflowError) as exc:
        print(json.dumps({"status": "invalid", "error": str(exc)}))
        return 2
    report["status"] = "review" if report["issues"] else "pass"
    print(json.dumps(report))
    return int(bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
