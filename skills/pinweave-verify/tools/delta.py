"""Compare two complete captures against an independently authorized change list."""
import argparse
import json
import sys
from pathlib import Path

import pages
from pages import check, name
from verify import batch, net_name, protected


def fields(obj, *keys):
    check(isinstance(obj, dict) and set(obj) == set(keys), f'expected fields {keys}')


def capture(identity, files, before, issues, reviews):
    fields(identity, 'project', 'board', 'pages', 'capture')
    ids = identity['pages']
    check(isinstance(ids, list) and ids and len({name(p) for p in ids}) == len(ids),
          'expected distinct page IDs')
    data = [pages.read(path) for path in files]
    nets = batch(name(identity['capture']), data, before)
    seen, parts, pins = set(), {}, {}
    for snap in data:
        page = snap['page']
        check(page in ids and page not in seen, f'duplicate or unexpected page {page}')
        seen.add(page)
        for field in ('project', 'board'):
            check(name(identity[field]) == snap[field], f'{page}: unexpected {field}')
        for key, nc in pages.members(snap).items():
            check(key not in pins and key in nets, f'missing or ambiguous netlist pin {key}')
            net = net_name(nets[key], str(key))
            if nc and net:
                issues.append(f'{key}: NC_CONNECTED to {net}')
            if not before and not nc and not net:
                reviews.append(f'{key[0]}.{key[1]}: OPEN')
            pins[key] = [net, nc]
        for part in snap['parts']:
            ref = part['ref']
            check(ref not in parts, f'multi-page designator {ref}')
            parts[ref] = {'page': page, 'attrs': {}}
    check(seen == set(ids) and nets.keys() == pins.keys(), 'missing pages or incomplete pin census')
    for (ref, field), value in protected(data).items():
        parts[ref]['attrs'][field] = value
    return pins, parts


def declared(plan, group):
    items = plan[group]
    check(isinstance(items, list), f'invalid {group}')
    result = {}
    for row in items:
        if group == 'pins':
            fields(row, 'ref', 'pin', 'before', 'after')
            key = name(row['ref']), name(row['pin'])
        else:
            fields(row, 'ref', 'before', 'after')
            key = name(row['ref'])
        check(key not in result, f'duplicate change {key}')
        pair = row['before'], row['after']
        check(not same(*pair), f'no change specified for {key}')
        for state in pair:
            if state is None:
                continue
            if group == 'pins':
                check(isinstance(state, list) and len(state) == 2 and type(state[1]) is bool,
                      f'{key}: expected [net, nc]')
                net = net_name(state[0], str(key))
                check(not (net and state[1]), f'{key}: invalid NC')
            else:
                fields(state, 'page', 'attrs')
                name(state['page'])
                attrs = state['attrs']
                check(isinstance(attrs, dict) and (None not in pair or attrs),
                      f'{key}: specify protected attributes')
                for attr in attrs:
                    name(attr)
        result[key] = pair
    return result


def same(a, b):
    # Python equality considers False equal to 0. Require the same JSON types.
    return json.dumps(a, sort_keys=True, allow_nan=False) == json.dumps(b, sort_keys=True, allow_nan=False)


def selected(state, attributes):
    if state is None:
        return None
    return {'page': state['page'],
            'attrs': {k: v for k, v in state['attrs'].items() if k in attributes}}


def compare(plan, old, new, issues, reviews):
    for group, left, right in zip(('pins', 'parts'), old, new):
        changes = declared(plan, group)
        for key in sorted(left.keys() | right.keys() | changes.keys()):
            a, b = left.get(key), right.get(key)
            if key not in changes:
                if not same(a, b):
                    issues.append(f'{key}: unlisted {group} change {a!r} -> {b!r}')
                continue
            pair = changes[key]
            if group == 'parts':
                keys = {k for state in pair if state for k in state['attrs']}
                if a and b:
                    # Existing parts cannot hide unapproved attribute changes.
                    keys.update(k for k in a['attrs'].keys() | b['attrs'].keys()
                                if k not in a['attrs'] or k not in b['attrs']
                                or not same(a['attrs'][k], b['attrs'][k]))
                elif a or b:
                    extra = sorted((a or b)['attrs'].keys() - keys)
                    if extra:
                        reviews.append(f'{key}: unchecked attributes {extra}')
                a, b = selected(a, keys), selected(b, keys)
            if not same(pair, (a, b)):
                issues.append(f'{key}: expected {pair!r}, found {a!r} -> {b!r}')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('changes', type=Path)
    parser.add_argument('--before', nargs='+', required=True, type=Path)
    parser.add_argument('--after', nargs='+', required=True, type=Path)
    args = parser.parse_args(argv)
    issues, reviews = [], []
    try:
        plan = pages.read(args.changes)
        fields(plan, 'before', 'after', 'parts', 'pins')
        old = capture(plan['before'], args.before, True, issues, reviews)
        new = capture(plan['after'], args.after, False, issues, reviews)
        check(any(plan['before'][k] != plan['after'][k] for k in ('project', 'board', 'capture')),
              'independent capture required')
        compare(plan, old, new, issues, reviews)
    except (ValueError, OSError, RecursionError) as exc:
        print('INCOMPLETE', exc, file=sys.stderr)
        return 2
    for issue in issues:
        print('DIFF', issue)
    for review in reviews:
        print('REVIEW', review)
    print('FAIL' if issues else 'REVIEW' if reviews else 'MATCH',
          len(old[0]), '->', len(new[0]), 'pins; electrical delta and captured protected fields only.')
    return 1 if issues else 3 if reviews else 0


if __name__ == '__main__':
    sys.exit(main())
