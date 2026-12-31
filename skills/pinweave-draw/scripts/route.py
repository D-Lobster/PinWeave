"""Compile local orthogonal routes into V4 fragments or an H00 wire plan. Offline only."""
import argparse, csv, json, sys, uuid
from collections import defaultdict
from fractions import Fraction
from pathlib import Path
from itertools import combinations
from check_net import need, read_pins


def unique_keys(items):
    obj = {}
    for key, value in items:
        need(key not in obj, f'重复 JSON 键 {key!r}')
        obj[key] = value
    return obj


def preflight(groups, geometry, page):
    """Merge planned API-coordinate segments with an existing H03 snapshot."""
    import runpy
    layout = Path(__file__).resolve().parents[2] / 'pinweave-layout/tools/layout.py'
    audit = runpy.run_path(str(layout))['audit']
    data = json.loads(Path(geometry).read_text('utf-8-sig'),
                      object_pairs_hook=unique_keys, parse_float=Fraction)
    target = next((p for p in data['pages'] if p['id'] == page), None)
    need(target is not None, f'几何快照缺少目标页 {page}')
    need(target['bodies'] or target['texts'] or target['wires'], '目标页几何为空')
    need(isinstance(target['wires'], list), '目标页 wires 必须为数组')
    for net, edges in groups.items():
        for i, (a, b) in enumerate(edges):
            target['wires'].append({'id': f'candidate/{net}/{i}', 'line': [*a, *b]})
    issues = audit(data)['issues']
    if issues:
        raise ValueError('几何预检有冲突 ' + json.dumps(issues, ensure_ascii=False))


def on(p,a,b):return all(min(x,y)<=v<=max(x,y) for x,y,v in zip(a,b,p))
def point(v):
    need(isinstance(v,list) and len(v)==2 and all(type(i)==int for i in v),'需要二维整数坐标 '+str(v))
    return tuple(v)
def build(table,recipe,geometry=None,page=None):
    need((geometry is None and page is None) or (geometry and page),
         '--geometry 和 --page 须同时提供')
    names=read_pins(table)
    spec=json.loads(Path(recipe).read_text('utf-8-sig'),object_pairs_hook=unique_keys)
    need(isinstance(spec,dict) and isinstance(spec.get('pins'),dict)
         and isinstance(spec.get('paths'),dict), '缺少 pins 或 paths 对象')
    pins={k:point(v) for k,v in spec['pins'].items()}
    need(names.keys()==pins.keys() and len(set(pins.values()))==len(pins),'引脚清单不同或坐标重合')
    need(bool(spec['paths']) and set(spec['paths'])==set(names.values())-{'NC','OPEN'},'网络清单不同')
    lines=[]
    for n,paths in spec['paths'].items():
        need(isinstance(paths,list) and paths, f'{n} 缺少路径')
        for path in paths:
            need(isinstance(path,list) and len(path)>=2,f'{n} 路径至少需要两个端点')
            pts=[pins[p] if isinstance(p,str) else point(p) for p in path]
            for a,b in zip(pts,pts[1:]):
                need((a[0]==b[0])!=(a[1]==b[1]),f'{n} 斜线或零长 {a} {b}')
                lines.append((n,a,b))
    for (n,a,b),(m,c,d) in combinations(lines,2):
        if n==m: continue
        hit=all(max(min(x,y),min(z,w))<=min(max(x,y),max(z,w)) for x,y,z,w in zip(a,b,c,d))
        need(not hit,f'异网交叉 {n} {a}-{b} 与 {m} {c}-{d}')
    for p,v in pins.items():
        ns={n for n,a,b in lines if on(v,a,b)}
        need(ns=={names[p]}-{'NC','OPEN'},f'{p} 预期 {names[p]} 实际 {ns}')
    result={}
    for n in spec['paths']:
        seg=[(a,b) for m,a,b in lines if m==n]
        terminals={pins[p] for p in names if names[p]==n}
        dots=terminals|{pt for ab in seg for pt in ab}
        for (a,b),(c,d) in combinations(seg,2):
            for pt in [(a[0],c[1]),(c[0],a[1])]:
                if on(pt,a,b) and on(pt,c,d):dots.add(pt)
        edges=set()
        for a,b in seg:
            pts=sorted(pt for pt in dots if on(pt,a,b))
            edges.update(zip(pts,pts[1:]))
        need(bool(edges),n+' 无导线')
        connected={min(dots)}
        while True:
            more=connected|{p for e in edges if connected.intersection(e) for p in e}
            if more==connected:break
            connected=more
        need(connected==dots,n+' 支路未接上主干')
        for pt in dots-terminals:
            need(sum(pt in e for e in edges)>1,n+' 孤立线端 '+str(pt))
        result[n]=sorted(edges)
    if geometry is not None:
        preflight(result, geometry, page)
    return result


def native_plan(groups):
    """Follow each edge once, retaining all vertices and splitting at junctions."""
    plan = []
    for net, edges in groups.items():
        links = defaultdict(set)
        for a, b in edges:
            links[a].add(b)
            links[b].add(a)
        ends = {p for p in links if len(links[p]) != 2}
        # A connected loop without junctions can start at any vertex.
        for start in sorted(ends or links):
            while links[start]:
                p, line = start, list(start)
                while links[p]:
                    q = min(links[p])
                    links[p].remove(q)
                    links[q].remove(p)
                    line.extend(q)
                    if q in ends:
                        break
                    p = q
                plan.append({'op': 'wire', 'net': net, 'line': line})
    return plan


def fragment(groups):
    rows=[]
    def add(t,b):
        k=uuid.uuid4().hex[:16]
        rows.append([dict(type=t,id=k,ticket=len(rows)),b])
        return k
    for n,edges in groups.items():
        w=add('WIRE',dict(locked=False,zIndex=len(rows)))
        for (x,y),(xx,yy) in edges:
            add('LINE',dict(startX=x,startY=-y,endX=xx,endY=-yy,lineGroup=w,strokeColor=None,strokeWidth=None,strokeStyle=None,fillColor=None,fillStyle=None))
        x,y=edges[0][0]
        for key,value in [('Relevance','[]'),('NET',n)]:
            show=key=='NET'
            add('ATTR',dict(parentId=w,key=key,value=value,x=x if show else None,y=-y if show else None,
                rotation=0,keyVisible=False,valueVisible=show,align='LEFT_BOTTOM' if show else None,
                color='#00766D' if show else None,fontFamily=None,fontSize=9 if show else None,
                fontWeight=False,italic=False,underline=False,strikeout=False,fillColor=None,zIndex=len(rows),locked=False))
    return rows
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('table')
    parser.add_argument('recipe')
    parser.add_argument('output')
    parser.add_argument('--native', action='store_true', help='输出 H00 --plan 导线数组，保留 API 坐标')
    parser.add_argument('--geometry', help='H03 现状快照，API 坐标，含保留的线和障碍物')
    parser.add_argument('--page', help='快照内目标页 ID')
    args=parser.parse_args()
    try:
        result=build(args.table,args.recipe,args.geometry,args.page)
        rows=native_plan(result) if args.native else fragment(result)
        with open(args.output,'x',encoding='utf8') as f:json.dump(rows,f,ensure_ascii=False,indent=2)
        for n,edges in result.items():print('OK',n,len(edges),'段')
        print('H03 几何预检通过' if args.geometry else '未执行 H03 几何预检')
        print('仅生成 H00 导线计划。未写入 EDA。' if args.native else '仅生成离线导线片段。未写入 EDA。')
    except (ValueError,OSError,KeyError,TypeError,csv.Error,RecursionError,OverflowError) as e:sys.exit('STOP '+str(e))
