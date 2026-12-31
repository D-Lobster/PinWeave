"""Rebuild the offline atlas from the canonical SVGs and review notes."""
from pathlib import Path
import json,re,base64,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'scripts/atlas-source'
DEST=ROOT/'skills'/'pinweave-pcb/references/PinWeave_Atlas.html'
def collect():
    cases={}
    for tag,key in [('H06','pcb'),('H07','rf-pcb'),('H08','placement')]:
        root=S/('pinweave-'+key)/'references'
        for f in sorted(root.rglob('*.md')):
            raw=f.read_text('utf8')
            head=re.split(r'(?m)^## ',raw)[0]
            group=head.splitlines()[0].strip('# ') if head.strip() else ''
            links=lambda txt:re.findall(r'\[([^\]]+)\]\((https://[^)\s]+)\)',txt)
            src=links(head)
            if tag=='H06':src=links((root/'visual-reference.md').read_text('utf8'))
            if f.name=='atlas.md' and tag=='H08':src=links(raw)
            for sec in re.split(r'(?m)^## ',raw)[1:]:
                m=re.match(r'(\d+)\s*·\s*([^\n]+)',sec)
                if not m:continue
                num=int(m[1])
                pic=re.search(r'\[([^\]]*)\]\(([^)]+\.svg)\)',sec)
                if not pic: continue
                data=(f.parent/pic[2]).read_bytes()
                svg=ET.fromstring(data)
                note=sec[pic.end():].strip().split('\n\n')[0]
                if note.startswith('['):note=''
                if num in cases and not note:continue
                obs=''
                if num>=67:obs='\n\n'.join(head.split('\n\n')[2:4])
                cases[num]=dict(n=num,t=m[2],h=tag,g=group,a=pic[1],d=note or head.split('\n\n')[1],o=obs,l=src,img=base64.b64encode(data).decode())
    if set(cases)!=set(range(1,127)):raise ValueError(sorted(set(range(1,127))-set(cases)))
    return [cases[i] for i in sorted(cases)]
def render():
    return (ROOT/'scripts/atlas.html.in').read_text('utf8').replace('/*DATA*/',json.dumps(collect(),ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
if __name__=='__main__':
    DEST.write_bytes(render().encode())
