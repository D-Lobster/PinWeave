"""Capture an EasyEDA Pro page, apply a bounded plan, or save and reopen it."""
import argparse
import base64
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import uuid
import zipfile
import zlib

HERE = Path(__file__).resolve().parent
GROUPS = {'part': 'parts', 'text': 'texts', 'wire': 'wires', 'attribute': 'attributes'}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def unique(items):
    result = {}
    for k, v in items:
        need(k not in result, 'duplicate key ' + k)
        result[k] = v
    return result


def load(text):
    def invalid(x):
        raise ValueError('invalid number ' + x)
    return json.loads(text.lstrip('\ufeff'), object_pairs_hook=unique, parse_constant=invalid)


def read(p):
    return load(p.read_text('utf-8'))


def dump(p, obj):
    p.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, indent=2), 'utf-8')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(snap):
    names = ('project', 'board', 'page', 'capture', 'stage', 'parts', 'enet')
    return sha(json.dumps({k: snap[k] for k in names}, ensure_ascii=False, allow_nan=False,
                          sort_keys=True, separators=(',', ':')).encode())


def validate_png(data):
    need(data.startswith(b'\x89PNG\r\n\x1a\n') and data[12:16] == b'IHDR', 'not PNG')
    pos, pixels = 8, False
    while pos+12 <= len(data):
        size = int.from_bytes(data[pos:pos+4], 'big')
        start, end = pos+4, pos+8+size
        need(end+4 <= len(data) and zlib.crc32(data[start:end]) ==
             int.from_bytes(data[end:end+4], 'big'), 'bad PNG chunk')
        kind = data[start:start+4]
        pixels |= kind == b'IDAT' and size > 0
        pos = end+4
        if kind == b'IEND':
            need(pixels and size == 0 and pos == len(data), 'incomplete PNG')
            width, height = struct.unpack('>II', data[16:24])
            need(width and height, 'empty PNG')
            return [width, height]
    raise ValueError('missing PNG end')


def check_backup(path):
    with zipfile.ZipFile(path) as z:
        need(any(p.file_size and p.filename.lower().endswith('.epru') for p in z.infolist())
             and z.testzip() is None, 'unverified epro2 backup')


def number(x):
    return type(x) in (int, float) and math.isfinite(x)


def label(x):
    return isinstance(x, str) and x.strip() == x and x and x.isprintable()


def locked_ids(raw):
    locked = set()
    for row in raw.splitlines():
        if not row:
            continue
        head, body = row.removesuffix('|').split('||', 1)
        header = load(head)
        if (not body and row.endswith('|||') and isinstance(header, dict)
                and header.get('type') == 'LINE' and isinstance(header.get('id'), str)
                and header['id'].strip()):
            continue
        attrs = load(body)
        if any(d.get(k) for k in ('locked','isLocked','lock') for d in (header,attrs)):
            locked.update((header.get('id'), attrs.get('parentId')))
    locked.discard(None)
    return locked


def validate(plan, snap, raw):
    need(isinstance(plan, list) and plan, 'nonempty operation list required')
    blocked, used = locked_ids(raw), set()
    for op in plan:
        need(isinstance(op, dict), 'invalid operation')
        typ = op.get('op')
        fields = {'op', 'x', 'y'}
        if typ == 'wire':
            fields = {'op', 'line', 'id' if 'id' in op else 'net'}
            line = op.get('line')
            need(isinstance(line, list) and len(line) >= 4 and len(line) % 2 == 0
                 and all(map(number, line)), 'invalid polyline')
            for i in range(0, len(line)-2, 2):
                need((line[i] == line[i+2]) != (line[i+1] == line[i+3]), 'diagonal or zero segment')
            need('id' in op or label(op.get('net')), 'missing wire net')
        elif typ == 'text':
            fields.add('text')
            need(isinstance(op.get('text'), str) and op['text'].strip(), 'empty text')
            if 'size' in op:
                fields.add('size')
                need(number(op['size']) and op['size'] > 0, 'bad text size')
        elif typ == 'place':
            fields.update(('libraryUuid', 'uuid'))
            need(all(label(op.get(k)) for k in ('libraryUuid','uuid')), 'missing device reference')
            if 'subPartName' in op:
                fields.add('subPartName')
                need(label(op['subPartName']), 'invalid subpart')
            if 'rotation' in op:
                fields.add('rotation')
                need(number(op['rotation']), 'invalid rotation')
        elif typ == 'move':
            fields.update(('kind','id'))
            need(op.get('kind') in ('text','attribute','part'), 'unknown move target')
        else:
            raise ValueError('unsupported operation')
        need(set(op) == fields, 'unexpected or missing fields in ' + typ)
        if typ != 'wire':
            need(number(op['x']) and number(op['y']), 'missing coordinates')
        if 'id' in op:
            pid = op['id']
            need(label(pid) and pid not in used, 'missing or repeated target')
            used.add(pid)
            candidates = [a for a in snap[GROUPS[op.get('kind',typ)]] if a['id'] == pid]
            need(len(candidates) == 1 and pid not in blocked and candidates[0].get('parent') not in blocked,
                 'unknown or locked target ' + pid)


def baseline(path, session):
    s = read(path)
    need(s['session'] == session and s['revision'] == digest(s), 'session or snapshot mismatch')
    folder = path.parent
    for name in ('source.txt','page.png','backup.epro2','source.key') + (('detail.png',) if 'detail' in s else ()):
        need(sha((folder/name).read_bytes()) == s['files'][name], 'changed or missing ' + name)
    check_backup(folder/'backup.epro2')
    base = {k:s[k] for k in ('project','board','page','tab','parts')}
    base['key'] = (folder/'source.key').read_bytes().decode()
    return base, s


def invoke(cli, session, request):
    # Use stdin. Text and imported design data are never interpreted as commands.
    payload = json.dumps(request, ensure_ascii=True, allow_nan=False)
    code = 'const request=JSON.parse(' + json.dumps(payload) + ');\n'
    code += 'const readPage=async(captureOptions)=>{\n' + (HERE/'read_page.js').read_text('utf8') + '\n};\n'
    code += ((HERE/'apply.js').read_text('utf8') if request.get('base')
             else 'return {after:await readPage(request.options),done:[]};')
    # Keep the CLI transport ASCII even when a chunk ends inside a UTF-8 character.
    code = ('const value=await (async()=>{\n' + code + '\n})();' +
            r'return JSON.stringify(value).replace(/[^\x00-\x7f]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));')
    r = subprocess.run([cli, 'invoke','--session',session,'--code-file','-','--timeout','90000'],
                       input=code, capture_output=True, encoding='utf8', timeout=100)
    result = load(r.stdout)
    need(not r.returncode and result.get('ok') is True, str(result.get('error', r.stderr))[:600])
    return load(result['value'])


def page_png(data, info):
    """Some clients return all pages. Never pick the first image by default."""
    if not data.startswith(b'PK'):
        return data
    need(info and type(info['index']) is int and info['index'] > 0 and
         label(info['name']), 'missing page identity')
    token = '_%d-%s_' % (info['index'], info['name'])
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        hits = [entry for entry in z.infolist() if token in entry.filename.rsplit('/',1)[-1]
                and entry.filename.lower().endswith('.png')]
        need(len(hits) == 1 and 0 < hits[0].file_size <= 128*1024*1024, 'ambiguous or invalid page image')
        return z.read(hits[0])


def segments(line, *, native=False):
    """The 4.1 client reads independent x1,y1,x2,y2 segments, often reversed."""
    edges = []
    for row in (line if line and isinstance(line[0], list) else [line]):
        need(len(row) >= 4 and len(row) % 2 == 0 and all(map(number, row)), 'bad segment data')
        step = 4 if native and len(row) % 4 == 0 else 2
        for i in range(0, len(row)-2, step):
            edges.append(sorted((tuple(row[i:i+2]),tuple(row[i+2:i+4]))))
    return sorted(edges)


def persist(folder, result, args, plan):
    s = result['after']
    s['session'] = args.session
    s['stage'] = 'reopened' if args.save_reopen else 'live'
    s['capture'] = args.capture or uuid.uuid4().hex
    s['files'] = {}
    def write(name, data):
        (folder/name).write_bytes(data)
        s['files'][name] = sha(data)
    for key, name in [('png','page.png'),('detail','detail.png'),('backup','backup.epro2')]:
        if key in s:
            data = base64.b64decode(s.pop(key), validate=True)
            if key == 'png':
                data = page_png(data, s.get('pageImage'))
            write(name, data)
            if key == 'backup':
                check_backup(folder/name)
            else:
                s[key] = validate_png(data)
    need('png' in s and (not args.region or 'detail' in s), 'missing screenshot')
    if args.drc:
        report = s.pop('drc', None)
        need(isinstance(report, list) and all(isinstance(x,dict) and x.get('rule') for x in report),
             'incomplete DRC report')
        write('drc.json', json.dumps(report, ensure_ascii=False, indent=2).encode())
        s['drcGroups'] = len(report)
    write('source.txt', s.pop('source').encode())
    write('source.key', s.pop('key').encode())
    enet = s.pop('enetText')
    write('board.enet', enet.encode())
    s['enet'] = load(enet)
    need(s['enet'].get('projectId',s['project']) == s['project'], 'netlist project mismatch')
    need(isinstance(s['enet'].get('components'),dict), 'invalid JLCEDA netlist')
    s['revision'] = digest(s)
    s['applied'] = result['done']
    s['review'] = args.review
    need(len(plan) == len(result['done']), 'partial receipt')
    for op, pid in zip(plan, result['done']):
        kind = op.get('kind',op['op'])
        group = GROUPS['part' if kind == 'place' else kind]
        objs = [a for a in s[group] if a['id'] == pid]
        need(len(objs) == 1, 'missing object ' + pid)
        obj = objs[0]
        if kind == 'wire':
            line = obj['line']
            need(segments(line, native=True) == segments(op['line']) and
                 ('net' not in op or obj['net'] == op['net']),
                 'check native wire ' + pid)
        else:
            need(all(obj[k] == op[k] for k in ('x','y')) and
                 ('text' not in op or obj['text'] == op['text']), 'check coordinates/text ' + pid)
    return s


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--session', required=True)
    p.add_argument('--out', type=Path, required=True)
    p.add_argument('--baseline', type=Path, help='previous snapshot.json with backup')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--plan', type=Path)
    mode.add_argument('--save-reopen', action='store_true')
    p.add_argument('--backup', action='store_true', help='export a project copy for a later edit')
    p.add_argument('--drc', action='store_true', help='collect native DRC findings separately')
    p.add_argument('--review', help='visual observations on the baseline PNG')
    p.add_argument('--width', type=int, default=2400)
    p.add_argument('--region', type=float, nargs=4, metavar=('X1','Y1','X2','Y2'))
    p.add_argument('--capture', help='shared ID for pages in a single batch')
    p.add_argument('--cli', default='lceda-pro.exe')
    a = p.parse_args()
    editing = bool(a.plan or a.save_reopen)
    if editing != bool(a.baseline) or (a.review and not editing):
        p.error('specify --baseline with either --plan or --save-reopen')
    try:
        cli = shutil.which(a.cli)
        need(cli and label(a.session) and a.width > 0, 'check CLI, session and width')
        opts = dict(full=True, key=True, backup=bool(a.backup or editing), width=a.width, drc=a.drc)
        if a.region:
            x,y,u,v = a.region
            need(all(map(number,a.region)) and x<u and y<v, 'invalid region')
            opts['region'] = dict(minX=x,minY=y,maxX=u,maxY=v)
        plan = read(a.plan) if a.plan else []
        req = dict(plan=plan, save=a.save_reopen, options=opts)
        if editing:
            req['base'], old = baseline(a.baseline, a.session)
            need(not a.capture or a.capture != old['capture'], 'new capture ID required')
            if a.plan:
                validate(plan, old, (a.baseline.parent/'source.txt').read_text('utf8'))
        a.out.mkdir(parents=True,exist_ok=False)
        if editing:
            dump(a.out/'intent.json',dict(baseline=old['capture'],plan=plan,save=a.save_reopen,review=a.review))
        s = persist(a.out, invoke(cli,a.session,req), a, plan)
        if a.save_reopen:
            for key in ('parts','texts','wires','attributes','enet'):
                need(old[key] == s[key], 'reopened '+key+' changed; compare captures')
        dump(a.out/'snapshot.json', s)
        print(s['stage'], s['project'], s['board'], s['page'], 'capture', s['capture'],
              'parts', len(s['parts']), 'wires', len(s['wires']), 'applied', s['applied'])
        print(a.out/'page.png', 'Inspect images and verify nets separately.')
        if a.drc:
            print(a.out/'drc.json', 'DRC groups:', s['drcGroups'], '(capture status only)')
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, IndexError,
            RecursionError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        print('INCOMPLETE', str(exc)[:700], file=sys.stderr)
        if editing:
            print('Inspect current page before any retry. Do not replay a partial plan.',file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
