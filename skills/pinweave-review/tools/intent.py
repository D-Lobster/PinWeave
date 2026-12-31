"""Check declared functions and IO assignments against optional .enet or pin CSV evidence."""
import argparse
import csv
import json
import sys
from pathlib import Path

import enet
from enet import require, text


def fields(record, allowed, where):
    require(isinstance(record, dict), f'{where}: expected an object')
    extra = record.keys() - set(allowed.split())
    require(not extra, f'{where}: unexpected fields {sorted(extra)}')


def endpoint(pair):
    require(isinstance(pair, list) and len(pair) == 2, 'expected [ref, pin]')
    return text(pair[0], 'ref'), text(pair[1], 'pin')


def evidence(record, key, label, reviews):
    value = record.get(key)
    if value is not None and text(value, key, blank=True).upper() not in (
            '', '?', 'TBD', 'UNKNOWN', '待确认', '待核'):
        return value
    reviews.append(f'{label}: pending {key}')
    return None


def audit(plan, board=None):
    fields(plan, 'requirements signals', 'intent')
    requirements, signals = plan.get('requirements'), plan.get('signals')
    require(isinstance(requirements, dict) and requirements, 'expected non-empty requirements')
    require(isinstance(signals, dict), 'expected signals object')
    errors, reviews, needed = [], [], set()
    for function, names in requirements.items():
        text(function, 'function')
        require(isinstance(names, list), f'{function}: expected a list of signal IDs')
        if not names:
            errors.append(f'{function}: no signals assigned')
        for name in names:
            needed.add(text(name, 'signal ID'))
            if name not in signals:
                errors.append(f'{function}: missing signal {name}')

    wiring, owners, gpios = {}, {}, {}
    for name, spec in signals.items():
        text(name, 'signal ID')
        if name not in needed:
            reviews.append(f'{name}: not linked to a requirement')
        if spec is None:
            reviews.append(f'{name}: assignment pending')
            continue
        fields(spec, 'net pins source io gpio mode share active firmware', name)
        evidence(spec, 'source', name, reviews)
        net = evidence(spec, 'net', name, reviews)
        pins = spec.get('pins', [])
        require(isinstance(pins, list), f'{name}: expected a pin list')
        points = {endpoint(pair) for pair in pins}
        require(len(points) == len(pins), f'{name}: duplicate pin')
        if not points:
            errors.append(f'{name}: missing endpoints')
        for pin in sorted(points):
            if net and wiring.setdefault(pin, net) != net:
                errors.append(f'{name}: {pin} assigned to both {wiring[pin]} and {net}')
            if board is not None and (pin not in board or (net and board[pin] != net)):
                errors.append(f'{name}: {pin} expected {net!r}, found {board.get(pin)!r}')

        if 'io' not in spec:
            require(not spec.keys() & {'gpio', 'firmware', 'mode', 'share'},
                    f'{name}: IO settings require an io pin')
            if 'active' in spec:
                evidence(spec, 'active', name, reviews)
            continue
        io = endpoint(spec['io'])
        if io not in points:
            errors.append(f'{name}: IO {io} missing from endpoints')
        gpio = evidence(spec, 'gpio', name, reviews)
        if gpio and gpios.setdefault((io[0], gpio), io) != io:
            errors.append(f'{name}: {io[0]} {gpio} mapped to multiple physical pins')
        mode = evidence(spec, 'mode', name, reviews) if 'mode' in spec else None
        share = evidence(spec, 'share', name, reviews) if 'share' in spec else None
        for other, other_gpio, other_mode, other_share in owners.get(io, []):
            if gpio and other_gpio and gpio != other_gpio:
                errors.append(f'{name}: {io} GPIO name differs from {other}')
            overlap = mode in (None, '*') or other_mode in (None, '*') or mode == other_mode
            if overlap and not (share and share == other_share):
                errors.append(f'{name}: IO collision on {io} with {other}')
        owners.setdefault(io, []).append((name, gpio, mode, share))

        fw = spec.get('firmware')
        active = evidence(spec, 'active', name, reviews) if 'active' in spec else None
        if fw is None:
            reviews.append(f'{name}: firmware mapping pending')
            continue
        fields(fw, 'gpio active source', f'{name} firmware')
        evidence(fw, 'source', f'{name} firmware', reviews)
        actual = evidence(fw, 'gpio', f'{name} firmware', reviews)
        if gpio and actual and gpio != actual:
            errors.append(f'{name}: expected {gpio}, firmware uses {actual}')
        if 'active' in spec or 'active' in fw:
            level = evidence(fw, 'active', f'{name} firmware', reviews)
            if 'active' not in spec:
                reviews.append(f'{name}: hardware active level unspecified')
            if level and active and level != active:
                errors.append(f'{name}: active {active}, firmware uses {level}')
    return errors, reviews


def read_board(path):
    if path.suffix.lower() != '.csv':
        return enet.load(path)[1]
    pins = {}
    with path.open('r', encoding='utf-8-sig', newline='') as src:
        reader = csv.reader(src, strict=True)
        require(next(reader, None) == ['ref','pin','net'], 'expected CSV header ref,pin,net')
        for row in reader:
            require(len(row) == 3, f'CSV line {reader.line_num}: expected three fields')
            pin = endpoint(row[:2])
            require(pin not in pins, f'duplicate pin {pin}')
            pins[pin] = text(row[2], 'net', blank=True)
    require(pins, 'empty CSV')
    return pins


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('intent', type=Path)
    parser.add_argument('netlist', nargs='?', type=Path)
    args = parser.parse_args(argv)
    try:
        plan = json.loads(args.intent.read_text(encoding='utf-8-sig'),
                          object_pairs_hook=enet.unique_object, parse_constant=enet.reject_constant)
        board = read_board(args.netlist) if args.netlist else None
        errors, reviews = audit(plan, board)
    except (ValueError, OSError, RecursionError, csv.Error) as exc:
        print('INPUT ERROR:', exc, file=sys.stderr)
        return 2
    for issue in errors:
        print('DIFF', issue)
    for issue in reviews:
        print('REVIEW', issue)
    scope = 'declared endpoints only' if args.netlist else 'plan only, no netlist'
    print('FAIL' if errors else 'REVIEW' if reviews else 'MATCH',
          f"{len(plan['requirements'])} functions, {len(plan['signals'])} signals ({scope})")
    return 1 if errors else 3 if reviews else 0


if __name__ == '__main__':
    sys.exit(main())
