"""Cross-check a complete H00 capture against independent page / pin / net targets."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import pages
from pages import check, name, rows

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'pinweave-review' / 'tools'))
import enet

FIELDS = ('project', 'board', 'page', 'capture', 'stage', 'parts', 'enet')
PROTECTED = {'value', 'name', 'model', 'device', 'manufacturer', 'manufacturerpart',
             'manufacturerpartnumber', 'supplierpart', 'partnumber', 'mpn',
             'footprint', 'footprintname', 'package', 'dnp', 'dnf', 'bom', 'addintobom',
             'lcscpartname', 'supplier', 'supplierpartnumber', 'symbol',
             'converttopcb', 'locked', 'lock', '型号', '封装', '不贴装'}


def revision(snapshot):
    check(all(k in snapshot for k in FIELDS), 'incomplete snapshot')
    data = {k: snapshot[k] for k in FIELDS}
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def full(data):
    check(isinstance(data, dict), 'missing or invalid record')
    check(data.get('scope', 'full') in ('full', 'board'), 'partial or unknown scope')


def net_name(value, where):
    net = enet.text(value, where, blank=True)
    check(net.upper() not in ('?', 'UNKNOWN', '待确认', 'OPEN', 'NC'), f'{where}: unknown or reserved net')
    return net


def targets(goal):
    full(goal)
    name(goal.get('board'))
    result = {}
    refs = set()
    for page in rows(goal.get('pages')):
        full(page)
        pages.members(page)
        for part in page['parts']:
            ref = part['ref']
            check(ref not in refs, f'multi-page designator {ref} requires manual review')
            refs.add(ref)
            for pin in part['pins']:
                num = pin['number']
                net = net_name(pin.get('net'), f'{ref}.{num} target net')
                check(not (pin['nc'] and net), f'{ref}.{num}: target net inconsistent with NC')
                result[ref, num] = net
    return result


def protected(snapshots):
    result = {}

    def collect(ref, fields, prefix):
        for key, value in fields.items():
            if ''.join(c for c in key.lower() if c.isalnum()) in PROTECTED:
                result[ref, prefix + key] = value

    for snap in snapshots:
        for part in snap['parts']:
            if 'locked' in part:
                check(type(part['locked']) is bool, f"{part['ref']}: missing lock state")
            collect(part['ref'], part, 'part.')
    for comp in snapshots[0]['enet']['components'].values():
        props = comp['props']
        collect(props['Designator'], props, 'props.')
    return result


def batch(capture, snapshots, before=False):
    """Check provenance shared by whole-target and engineering-change comparisons."""
    check(bool(snapshots), 'missing capture')
    stage = name(snapshots[0].get('stage'))
    check(stage == 'reopened' or (before and stage == 'live'), 'expected a reopened capture')
    board_net = snapshots[0].get('enet')
    full(board_net)
    for snap in snapshots:
        full(snap)
        page = name(snap.get('page'))
        check(snap.get('capture') == capture and snap.get('stage') == stage,
              f'{page}: wrong batch or mixed stages')
        check(snap.get('revision') == revision(snap), f'{page}: invalid snapshot digest')
        check(board_net.get('projectId', snap['project']) == snap['project'],
              f'{page}: inconsistent netlist project ID')
        check(snap['enet'] == board_net, f'{page}: inconsistent board netlist')
    return enet.parse(board_net)[1]


def inspect(goal, pins, capture, snapshots, reviews, before=False):
    actual = batch(capture, snapshots, before)
    issues = pages.audit(goal, snapshots)
    target_pages = {p['page']: p for p in goal['pages']}
    for snap in snapshots:
        page = snap['page']
        target = target_pages.get(page, {})
        if not before and 'revision' in target:
            check(snap['revision'] == target['revision'], f'{page}: unexpected revision')
        for (ref, pin), nc in pages.members(snap).items():
            if nc and actual.get((ref, pin)):
                issues.append(f'{ref}.{pin}: NC_CONNECTED to {actual[ref, pin]}')
            if not before and not nc and actual.get((ref, pin)) == '':
                reviews.append(f'{ref}.{pin}: OPEN (no net or NC marker)')
    issues.extend(enet.compare(pins, actual, reviews))
    return issues


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('expected', type=Path)
    parser.add_argument('snapshots', nargs='+', type=Path)
    parser.add_argument('--capture', help='independent current H00 capture ID')
    parser.add_argument('--before', nargs='+', type=Path, help='pre-layout snapshots')
    opts = parser.parse_args(argv)
    reviews = []
    try:
        goal = pages.read(opts.expected)
        capture = name(opts.capture if opts.capture is not None else goal.get('capture'))
        check(goal.get('capture', capture) == capture, 'expected capture mismatch')
        pins = targets(goal)
        snapshots = [pages.read(path) for path in opts.snapshots]
        issues = inspect(goal, pins, capture, snapshots, reviews)
        if opts.before:
            before = [pages.read(path) for path in opts.before]
            prior = name(before[0].get('capture'))
            check(capture != prior, 'layout baseline must be an independent capture')
            issues.extend(inspect(goal, pins, prior, before, reviews, before=True))
            old, new = protected(before), protected(snapshots)
            for key in sorted(old.keys() | new.keys()):
                if key not in old or key not in new or type(old[key]) is not type(new[key]) or old[key] != new[key]:
                    issues.append(f'{key[0]}: {key[1]} changed {old.get(key)!r} -> {new.get(key)!r}')
            print('Layout attributes checked when present:', len(new))
    except (ValueError, OSError, RecursionError) as exc:
        print('INCOMPLETE', exc, file=sys.stderr)
        return 2
    for issue in issues:
        print('DIFF', issue)
    for review in reviews:
        print('REVIEW', review)
    print('FAIL' if issues else 'REVIEW' if reviews else 'MATCH',
          len(snapshots), 'pages,', len(pins), 'target pins; endpoints and NC only.',
          'No DRC, visual review or production approval.')
    return 1 if issues else 3 if reviews else 0


if __name__ == '__main__':
    sys.exit(main())
