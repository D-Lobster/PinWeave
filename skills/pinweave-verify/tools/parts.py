"""Read-only, identifier-based EDA Pro V4 package audit. Standard library only."""
import argparse
import json
import re
import sys
import zipfile
import zlib
from collections import Counter, defaultdict
from decimal import Decimal

LIMIT = 64 * 1024 * 1024
PREFIX = {'': 0, 'p': -12, 'n': -9, 'u': -6, 'm': -3, 'k': 3, 'K': 3, 'M': 6, 'G': 9}
UNIT = {'R': r'(?:Ω|[Rr]|[Oo][Hh][Mm][Ss]?)', 'C': '[Ff]', 'L': '[Hh]'}


def nominal(text, kind):
    """Compare explicit quantities only. Case matters for SI prefixes."""
    text = str(text).replace('µ', 'u').replace('μ', 'u').replace('Ω', 'Ω')
    if kind == 'R':
        text = re.sub(r'(?<![\w.])(\d+)([RrKkMm])(\d+)(?![\w.])',
                      lambda m: f'{m[1]}.{m[3]}{m[2]}', text)
    unit = UNIT[kind] + ('|[kKMG]' if kind == 'R' else '')
    hits = set()
    for m in re.finditer(rf'(?<![\w./-])(\d+(?:\.\d+)?)\s*([pnumkKMG]?)({unit})(?![a-zA-Z0-9])', text):
        prefix = m[2]
        if m[3] in PREFIX:
            if prefix:
                continue
            prefix = m[3]
        hits.add(Decimal(m[1]).scaleb(PREFIX[prefix]))
    return next(iter(hits)) if len(hits) == 1 else None


def documents(path):
    """Read a single project stream without extracting any archive entries."""
    docs = defaultdict(dict)
    with zipfile.ZipFile(path) as z:
        entries = [e for e in z.infolist() if e.filename.lower().endswith('.epru')]
        if len(entries) != 1 or not 0 < entries[0].file_size <= LIMIT:
            raise ValueError('expected one non-empty .epru (up to 64 MiB)')
        with z.open(entries[0]) as src:
            current = None
            for line in src:
                line = line.decode('utf-8-sig').strip()
                if not line:
                    continue
                h, body = line.removesuffix('|').split('||', 1)
                h = json.loads(h)
                # An erased wire may leave an empty LINE body in a page export.
                if (not body and line.endswith('|||') and current is not None
                        and isinstance(h, dict) and h.get('type') == 'LINE'
                        and isinstance(h.get('id'), str) and h['id'].strip()):
                    continue
                b = json.loads(body)
                if not isinstance(h, dict) or not isinstance(b, dict):
                    raise ValueError('unsupported record')
                if h['type'] == 'DOCHEAD':
                    kind, uid = b['docType'], b['uuid']
                    if not uid or uid in docs[kind]:
                        raise ValueError('missing or duplicate document identifier')
                    current = docs[kind][uid] = []
                elif current is None:
                    raise ValueError('missing document header')
                elif h['type'] in ('PIN', 'PAD', 'PART', 'COMPONENT', 'META', 'ATTR'):
                    current.append((h, b))
    return docs


def fields(rows):
    table = defaultdict(dict)
    for h, b in rows:
        if h['type'] == 'ATTR':
            target, key = table[b['parentId']], b['key']
            if key in target:
                raise ValueError('ambiguous duplicate attribute: ' + key)
            target[key] = b.get('value')
    return table


def link(attrs, key):
    raw = attrs.get(key + 'Name') or {}
    if isinstance(raw, str) and not raw.lstrip().startswith('{'):
        return {'name': raw}
    result = json.loads(raw) if isinstance(raw, str) else raw
    if not isinstance(result, dict):
        raise ValueError('invalid ' + key + 'Name')
    return result


def select_pages(docs, board=None, page=None, all_pages=False):
    """Use explicit ownership, never titles, revision numbers or page order."""
    pages = docs['SCH_PAGE']
    boards = docs.get('BOARD', {})
    if sum((board is not None, page is not None, all_pages)) > 1:
        raise ValueError('choose one scope')
    if page is not None:
        if page not in pages:
            raise ValueError('unknown page UUID')
        return 'page', [page]
    if all_pages:
        return 'all', list(pages)
    if board is None:
        if not boards:
            return 'unscoped', list(pages)
        if len(boards) != 1:
            raise ValueError('multiple boards: specify --board UUID, --page UUID or --all-pages')
        board = next(iter(boards))
    if board not in boards:
        raise ValueError('unknown board UUID')

    def owner(rows, key):
        values = [b.get(key) for h, b in rows if h['type'] == 'META']
        if len(values) != 1 or not isinstance(values[0], str):
            raise ValueError('ambiguous ownership: specify --page or --all-pages')
        return values[0]

    owners = {uid: owner(rows, 'board') for uid, rows in docs.get('SCH', {}).items()}
    selected = []
    for uid, rows in pages.items():
        parent = owner(rows, 'schematic')
        if parent not in owners or (owners[parent] and owners[parent] not in boards):
            raise ValueError('broken page reference: specify --page or --all-pages')
        if owners[parent] == board:
            selected.append(uid)
    if not selected:
        raise ValueError('board has no linked schematic pages')
    return 'board:' + board, selected


def audit(path, spec_field='LCSC Part Name', *, board=None, page=None, all_pages=False):
    if not spec_field.strip() or spec_field.strip() != spec_field or spec_field.casefold() == 'value':
        raise ValueError('expected an independent part specification field')
    docs = documents(path)
    issues, seen = [], set()
    counts = dict(parts=0, pad_sets_checked=0, values_checked=0, values_unavailable=0)
    devices = {k: b.get('attributes', {}) for k, rows in docs['DEVICE'].items()
               for h, b in rows if h['type'] == 'META'}
    scope, pages = select_pages(docs, board, page, all_pages)
    for page in pages:
        rows = docs['SCH_PAGE'][page]
        table = fields(rows)
        for h, b in rows:
            if h['type'] != 'COMPONENT':
                continue
            local = table[h['id']]
            ref = local.get('Designator')
            if not ref and ('Page Size' in local or 'Global Net Name' in local):
                continue
            counts['parts'] += 1
            ref = ref or '?'

            def report(code, detail='', status='REVIEW'):
                issues.append(dict(status=status, code=code, page=page, ref=ref, detail=detail))

            if '?' in ref or ref in seen:
                report('UNRESOLVED_DESIGNATOR', h['id'])
            seen.add(ref)
            attrs = b.get('attrs') or {}
            device = local.get('Device') or link(attrs, 'Device').get('uuid')
            if device not in devices:
                report('UNRESOLVED_DEVICE')
            inherited = devices.get(device, {})
            # A placed instance can override the device defaults. Never resolve by title.
            record = {**inherited, **{k: v for k, v in local.items() if v not in ('', None)}}
            conflicts = []
            for name in ('Device', 'Symbol', 'Footprint'):
                hint = link(attrs, name).get('uuid')
                if len(set(filter(None, (local.get(name), hint, inherited.get(name))))) > 1:
                    conflicts.append(name)
                record[name] = local.get(name) or hint or inherited.get(name)
            for key in dict.fromkeys(('Convert to PCB', 'Add into BOM', 'Manufacturer Part', 'Value', spec_field)):
                if local.get(key) and inherited.get(key) and local[key] != inherited[key]:
                    conflicts.append(key)
            if conflicts:
                report('INSTANCE_OVERRIDE', ', '.join(conflicts))
            pcb, bom = [str(record.get(k, '')).strip().lower() for k in ('Convert to PCB', 'Add into BOM')]
            flags = f'PCB={pcb or "?"} BOM={bom or "?"}'
            if {pcb, bom} - {'yes', 'no'}:
                report('UNKNOWN_FLAGS', flags)
            elif 'no' in (pcb, bom):
                report('EXCLUDED', flags, 'INFO')
            if any(re.search(r'(?<![A-Za-z0-9])TBD(?![A-Za-z0-9])|待选|待定', str(record.get(k)), re.I)
                   for k in ('Name', 'Value', 'Manufacturer Part', 'Supplier Part')):
                report('PENDING_PART', flags)
            kind = ref[0].upper()
            value, spec = record.get('Value'), record.get(spec_field)
            candidate = bom != 'no' and re.fullmatch(r'[RCL][0-9]+', ref, re.I)
            if candidate and (not value or not spec or str(value).upper().strip() in ('DNP', 'NC', 'DNI')):
                counts['values_unavailable'] += 1
            elif candidate:
                v, w = nominal(value, kind), nominal(spec, kind)
                if v is None or w is None:
                    report('VALUE_AMBIGUOUS', str(value))
                else:
                    counts['values_checked'] += 1
                    if v != w:
                        report('BOM_VALUE_MISMATCH', f'{value} vs {spec}', 'ERROR')
            symbol = docs['SYMBOL'].get(record['Symbol'])
            if not symbol:
                report('UNRESOLVED_SYMBOL')
            if pcb == 'no':
                continue
            fid = record['Footprint']
            fp = docs['FOOTPRINT'].get(fid)
            if not fp:
                hinted = (link(attrs, 'Footprint').get('name') or link(local, 'Footprint').get('name')
                          or link(inherited, 'Footprint').get('name'))
                if fid or hinted or pcb != 'yes':
                    report('UNRESOLVED_FOOTPRINT', fid or hinted or '')
                else:
                    report('MISSING_FOOTPRINT', flags, 'ERROR')
                continue
            if not symbol:
                continue
            props = fields(symbol)
            pins = [props[i['id']].get('Pin Number') for i, _ in symbol if i['type'] == 'PIN']
            pads = [p.get('num') for i, p in fp if i['type'] == 'PAD']
            if sum(i['type'] == 'PART' for i, _ in symbol) > 1:
                report('MULTI_UNIT')
            elif not pins or not pads or any(not isinstance(n, str) or not n.strip() for n in pins + pads):
                report('UNRESOLVED_PIN_PAD')
            else:
                counts['pad_sets_checked'] += 1
                missing, extra = sorted(set(pins) - set(pads)), sorted(set(pads) - set(pins))
                if missing:
                    report('PIN_WITHOUT_PAD', missing, 'ERROR')
                if extra:
                    report('PAD_WITHOUT_PIN', extra)
    if not counts['parts']:
        raise ValueError('no schematic components')
    return dict(counts=counts, issues=issues, scope=scope, pages=pages,
                excluded_pages=sorted(set(docs['SCH_PAGE']) - set(pages)))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project')
    parser.add_argument('--json', action='store_true')
    parser.add_argument('--spec-field', default='LCSC Part Name', help='independent nominal-value source')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--board', metavar='UUID', help='all pages linked to this board')
    group.add_argument('--page', metavar='UUID', help='one explicit page')
    group.add_argument('--all-pages', action='store_true', help='include detached pages')
    args = parser.parse_args(argv)
    try:
        result = audit(args.project, args.spec_field, board=args.board,
                       page=args.page, all_pages=args.all_pages)
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, AttributeError,
            IndexError, zipfile.BadZipFile, zlib.error, EOFError) as exc:
        print('INVALID:', exc, file=sys.stderr)
        return 2
    levels = Counter(i['status'] for i in result['issues'])
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(result['scope'], 'pages:', result['pages'], 'excluded:', result['excluded_pages'])
        for i in result['issues']:
            print(i['status'], i['ref'], i['code'], i['detail'], 'page=' + i['page'])
        print(result['counts'], dict(levels), 'No geometry, electrical or production approval.')
    return 1 if levels['ERROR'] else 3 if levels['REVIEW'] else 0


if __name__ == '__main__':
    sys.exit(main())
