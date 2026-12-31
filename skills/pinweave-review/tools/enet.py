"""Read-only, single-board JLCEDA .enet evidence and connectivity checks."""
import argparse
import csv
import json
import re
import sys
from collections import defaultdict
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def text(value, field, blank=False):
    require(isinstance(value, str) and (blank or value)
            and value == value.strip() and (not value or value.isprintable()),
            f"invalid {field}: {value!r}")
    return value


def unique_object(items):
    obj = {}
    for key, value in items:
        require(key not in obj, f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def reject_constant(value):
    raise ValueError(f"invalid JSON constant {value}")


def load(path):
    raw = json.loads(path.read_text(encoding="utf-8-sig"),
                     object_pairs_hook=unique_object, parse_constant=reject_constant)
    return parse(raw)


def parse(raw):
    """Read the same netlist shape from a file or a bound page snapshot."""
    require(isinstance(raw, dict), "expected a JSON object")
    parts = raw.get("components")
    require(isinstance(parts, dict) and parts, "missing or empty components")
    refs, pins = {}, {}
    for uid, comp in parts.items():
        text(uid, "component UID")
        require(isinstance(comp, dict) and isinstance(comp.get("props"), dict),
                f"{uid}: missing component props")
        ref = text(comp["props"].get("Designator"), f"{uid} Designator")
        require(ref not in refs, f"ambiguous Designator {ref}")
        refs[ref] = uid
        pin_map = comp.get("pinInfoMap")
        require(isinstance(pin_map, dict) and pin_map, f"{ref}: missing or empty pinInfoMap")
        for pin, entry in pin_map.items():
            text(pin, f"{ref} pin")
            require(isinstance(entry, dict), f"{ref}.{pin}: invalid pin record")
            pins[ref, pin] = text(entry.get("net"), f"{ref}.{pin} net", blank=True)
    require(any(pins.values()), "no named net on any pin")
    return refs, pins


def read_claims(path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, strict=True)
        fields = ["uid", "ref", "pin", "net"]
        require(next(reader, None) == fields, "expected CSV header uid,ref,pin,net")
        claims = {}
        for row in reader:
            require(len(row) == 4, f"CSV line {reader.line_num}: expected 4 fields")
            uid, ref, pin, net = [text(v, f"CSV line {reader.line_num} {f}")
                                  for f, v in zip(fields, row)]
            require((ref, pin) not in claims, f"duplicate claim for {ref}.{pin}")
            claims[ref, pin] = (uid, net)
        require(claims, "no claims")
        return claims


def verify(refs, pins, claims):
    for (ref, pin), (uid, net) in claims.items():
        if refs.get(ref) != uid:
            yield f"{ref}.{pin}: expected UID {uid!r}, found {refs.get(ref)!r}"
        if pins.get((ref, pin)) != net:
            yield f"{ref}.{pin}: expected net {net!r}, found {pins.get((ref, pin))!r}"


def groups(pins):
    by_net = defaultdict(set)
    for endpoint, net in pins.items():
        by_net[net].add(endpoint)
    return by_net


def compare(before, after, reviews=None):
    """A possible auto-number change needs review, never a silent pass."""
    old, new = groups(before), groups(after)
    reported = set()
    for ref, pin in sorted(before.keys() | after.keys()):
        a = before.get((ref, pin))
        b = after.get((ref, pin))
        if a == b:
            continue
        ma = re.fullmatch(r'(\$.*?)[0-9]+', a or '')
        mb = re.fullmatch(r'(\$.*?)[0-9]+', b or '')
        if (reviews is not None and ma and mb and ma[1] == mb[1]
                and old[a] == new[b]):
            if a not in reported:
                reviews.append(f"possible auto-name change {a!r} -> {b!r} ({len(old[a])} pins)")
                reported.add(a)
            continue
        yield f"{ref}.{pin}: {a!r} -> {b!r}"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("netlist", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--claims", type=Path, help="CSV evidence, columns uid,ref,pin,net")
    mode.add_argument("--compare", type=Path, help="second single-board .enet")
    args = parser.parse_args(argv)
    reviews = []
    try:
        refs, pins = load(args.netlist)
        if args.claims:
            claims = read_claims(args.claims)
            errors = list(verify(refs, pins, claims))
            scope = f"{len(claims)} claims / {len(pins)} exported pins"
            if len(claims) < len(pins):
                scope += " (partial)"
        else:
            _, other = load(args.compare)
            errors = list(compare(pins, other, reviews))
            scope = f"ref/pin/net only, {len(pins)} -> {len(other)} exported pins"
            if args.netlist.samefile(args.compare):
                scope += " (same file, self-check only)"
    except (ValueError, OSError, csv.Error, RecursionError) as exc:
        print(f"INPUT ERROR: {exc}", file=sys.stderr)
        return 2
    for error in errors:
        print("DIFF", error)
    for review in reviews:
        print("REVIEW", review)
    print("FAIL" if errors else "REVIEW" if reviews else "MATCH", scope)
    return 1 if errors else 3 if reviews else 0


if __name__ == "__main__":
    sys.exit(main())
