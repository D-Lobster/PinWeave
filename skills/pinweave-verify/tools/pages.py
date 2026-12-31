"""Check independently listed project, pages, pin membership and NC flags."""
import argparse
import json
import sys
from pathlib import Path


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def unique(items):
    result = {}
    for key, value in items:
        check(key not in result, f"duplicate key: {key}")
        result[key] = value
    return result


def name(s):
    check(isinstance(s, str) and s and s == s.strip() and s.isprintable(),
          f"invalid or missing identifier: {s!r}")
    return s


def rows(items):
    check(isinstance(items, list) and items, "empty or missing records")
    for item in items:
        check(isinstance(item, dict), "expected object")
        yield item


def members(page):
    pins, refs = {}, set()
    for part in rows(page.get('parts')):
        ref = name(part.get('ref'))
        check(ref not in refs, f"ambiguous component {ref}")
        refs.add(ref)
        for pin in rows(part.get('pins')):
            idx = (ref, name(pin.get('number')))
            check(idx not in pins, f"repeated pin {idx}")
            check(type(pin.get('nc')) is bool, f"missing boolean nc for {idx}")
            pins[idx] = pin['nc']
    return pins


def read(path):
    data = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=unique)
    check(isinstance(data, dict), f"invalid object in {path}")
    return data


def audit(goal, snapshots):
    project = name(goal.get('project'))
    board = name(goal['board']) if 'board' in goal else None
    pages = {}
    for page in rows(goal.get('pages')):
        key = name(page.get('page'))
        check(key not in pages, f"duplicate target page {key}")
        pages[key] = members(page)
    issues = []
    seen = set()
    for snapshot in snapshots:
        key = name(snapshot.get('page'))
        check(key not in seen, f"duplicate input page {key}")
        seen.add(key)
        if name(snapshot.get('project')) != project:
            issues.append(f"{key}: PROJECT_MISMATCH")
            continue
        if board is not None and snapshot.get('board') != board:
            issues.append(f"{key}: BOARD_MISMATCH")
            continue
        if key not in pages:
            issues.append(f"{key}: EXTRA_PAGE")
            continue
        target, current = pages[key], members(snapshot)
        for ref, pin in sorted(target.keys() | current.keys()):
            a, b = target.get((ref, pin)), current.get((ref, pin))
            if a != b:
                code = 'MISSING_PIN' if b is None else 'EXTRA_PIN' if a is None else 'NC_DIFF'
                issues.append(f"{key} {ref}.{pin}: {code} expected={a}, actual={b}")
    for key in sorted(pages.keys() - seen):
        issues.append(f"{key}: MISSING_PAGE")
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('expected', type=Path)
    parser.add_argument('pages', nargs='+', type=Path)
    args = parser.parse_args()
    try:
        issues = audit(read(args.expected), [read(p) for p in args.pages])
    except (OSError, ValueError, RecursionError) as exc:
        print('INPUT ERROR', exc, file=sys.stderr)
        return 2
    for issue in issues:
        print('DIFF', issue)
    print('FAIL' if issues else 'MATCH', len(args.pages), 'pages (project, pins, NC only)')
    return int(bool(issues))


if __name__ == '__main__':
    sys.exit(main())
