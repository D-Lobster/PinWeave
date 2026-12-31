"""Search the short index; seek directly to one embedded SVG without loading the atlas."""
import argparse,base64,json,hashlib,re,sys
from pathlib import Path
DIR=Path(__file__).resolve().parent

def search(query, sources=False):
    words=query.casefold().split()
    rows=json.loads((DIR/'atlas-index.json').read_text('utf8'))
    for row in rows:
        text=' '.join(row[k] for k in ('skill','group','title','tags','rule')).casefold()
        if sources:
            text+=' '+row['sources'].casefold()
        if all((int(w.lstrip('#'))==row['id'] if re.fullmatch(r'#?[0-9]+',w) else w in text) for w in words):
            yield row

def extract(row):
    with (DIR/'PinWeave_Atlas.html').open('rb') as f:
        f.seek(row['offset'])
        svg=base64.b64decode(f.read(row['size']),validate=True)
    if hashlib.sha256(svg).hexdigest()!=row['sha256']:
        raise ValueError('Atlas/index mismatch. Rebuild both before extracting.')
    return svg

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('query')
    p.add_argument('--sources',action='store_true')
    p.add_argument('--svg',type=Path,help='New output file, requires exactly one match')
    a=p.parse_args()
    rows=list(search(a.query,a.sources))
    if a.svg:
        if len(rows)!=1:p.error('Use a single figure number')
        raw=extract(rows[0])
        with a.svg.open('xb') as f:f.write(raw)
    for r in rows:
        print(r['id'],r['title'],r['rule'],sep='\t')
    if not rows:sys.exit(1)
