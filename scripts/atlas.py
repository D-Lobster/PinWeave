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
    return enrich([cases[i] for i in sorted(cases)])
def render():
    return (ROOT/'scripts/atlas.html.in').read_text('utf8').replace('/*DATA*/',json.dumps(collect(),ensure_ascii=False,separators=(',',':')).replace('</','<\\/'))
import ast,hashlib

def enrich(data):
    groups=[
        ([1,2,31,32,56,57,112,113],'GND 参考层 回流'),
        ([7,12,111,125],'差分 USB'),
        ([18,78,91],'ESD TVS 静电 TI-ESD'),
        ([40,67,68,70,71,88],'Buck DCDC 电源'),
        ([4,65,69,72,76,122],'去耦 旁路'),
        ([85,86,88],'MOSFET 功率桥臂'),
        ([87],'Kelvin 四线 分流器'),
        ([5,106],'晶振 XTAL'),
        ([6,62,107,115,116],'天线 ANT'),
        ([3,52,54,55,66,103,104,105,109,110],'RF 射频 匹配'),
        ([19,98,99],'温度 热源'),
        ([95],'单端端接'),
        ([67,68,103,108],'QFN'),
        ([73,74,75,76,77],'模拟 采集')]
    raw=(ROOT/'scripts/atlas.html.in').read_text('utf8')
    rules=ast.literal_eval(raw.split('const extra=')[1].split(';')[0])
    for x in data:
        n=x['n']
        x['tags']=' '.join(t for ids,t in groups if n in ids)
        x['special']=[[name,url] for ids,name,url in rules if n in ids]
        if n<=50:
            lut={'电源':'ADI|ST','射频':'Nordic|乐鑫','信号完整性':'TI |NXP','制造装配':'JLC|QFN','器件布局':'Microchip|WE'}
            pat='JLC' if 'JLC' in x['d'] else lut.get(x['g'],'Altium|TI |ST')
            x['l']=[r for r in x['l'][:12] if re.search(pat,r[0])]
        if n in [63,64]:x['l']=[]
        if n==65:x['l']=x['l'][:1]
        if n==66:x['l']=x['l'][1:]
    for x in data:
        x['links']=[y['n'] for y in sorted(data,key=lambda y: -len(set(y['tags'].split())&set(x['tags'].split()))) if y!=x and (y['g']==x['g'] or set(y['tags'].split())&set(x['tags'].split()))][:3]
    return data

def build_index(html):
    raw=html.encode('utf8')
    out=[]
    start=0
    for x in collect():
        blob=x['img'].encode('ascii')
        pos=raw.index(blob,start)
        start=pos+len(blob)
        out.append(dict(id=x['n'],skill=x['h'],title=x['t'],group=x['g'],rule=x['d'],tags=x['tags'],
                        sources=' '.join(v[0] for v in x['special']+x['l']),
                        offset=pos,size=len(blob),sha256=hashlib.sha256(base64.b64decode(blob)).hexdigest()))
    return json.dumps(out,ensure_ascii=False,separators=(',',':')).encode()

if __name__=='__main__':
    html=render()
    DEST.write_bytes(html.encode())
    DEST.with_name('atlas-index.json').write_bytes(build_index(html))
