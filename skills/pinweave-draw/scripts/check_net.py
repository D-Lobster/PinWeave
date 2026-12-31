"""Compare an independently reviewed CSV with EasyEDA Pro Protel2 export."""
import csv, re, sys
from pathlib import Path
from collections import defaultdict
def need(ok,msg):
    if not ok: raise ValueError(msg)


def endpoint(ref, pin, where):
    # A flattened Protel2 key cannot distinguish J1-A + 1 from J1 + A-1.
    for label, token in (('位号', ref), ('脚号', pin)):
        need(token and token.isprintable() and not any(c.isspace() for c in token)
             and '-' not in token and '?' not in token and token.upper() not in ('待确认', 'UNKNOWN'),
             f'{where} {label}无效或端点有歧义 {token!r}')
    return ref + '-' + pin


def read_pins(csv_path):
    """Both routing and verification must reject ambiguous input before use."""
    pins = {}
    with open(csv_path, encoding='utf-8-sig', newline='') as f:
        rows = csv.reader(f, strict=True)
        header = [s.strip() for s in next(rows, [])]
        for i, name in enumerate(header):
            need(name and name not in header[:i], f'第 1 行第 {i+1} 列表头为空或重复 {name!r}')
        for name in ('位号', '脚号', '核对用网络'):
            need(name in header, f'缺列 {name}')
        for row in rows:
            where = f'CSV 第 {rows.line_num} 行'
            need(len(row) == len(header), f'{where} 列数 {len(row)}，表头 {len(header)}')
            fields = dict(zip(header, (s.strip() for s in row)))
            key = endpoint(fields['位号'], fields['脚号'], where)
            net = fields['核对用网络']
            need(net and net.isprintable() and net.upper() not in ('?', '待确认', 'UNKNOWN'),
                 f'{where} {key} 网络名为空或待确认')
            need(key not in pins, f'{where} 重复端点 {key}')
            pins[key] = net
    need(pins, '无引脚记录')
    return pins


def automatic_change(before, after):
    if not after.startswith('$'):
        return False
    if not before.startswith('$'):
        return True  # Explicit target mapped to an unnamed export still needs review.
    a, b = (re.fullmatch(r'(\$.*?)[0-9]+', n) for n in (before, after))
    return bool(a and b and a.group(1) == b.group(1))


def check(csv_path,net_path):
    want=defaultdict(set)
    pins=read_pins(csv_path)
    for p,n in pins.items():
        if n not in ('NC','OPEN'): want[n].add(p)
    need(want,'无待核对网络')
    lines=[s.strip() for s in Path(net_path).read_text('utf-8-sig').splitlines() if s.strip()]
    need(lines and lines[0].upper()=='PROTEL NETLIST 2.0','要求 Protel2 文本导出')
    seen={}; groups={}; refs=set(); i=1
    while i<len(lines):
        start=lines[i]
        need(start in ('[','('),f'无法解析 {start[:50]}')
        end=lines.index(']' if start=='[' else ')',i+1)
        data=lines[i+1:end];i=end+1
        if start=='[':
            if 'DESIGNATOR' in data:
                ref=data[data.index('DESIGNATOR')+1]
                need(ref not in refs,'重复器件 '+ref);refs.add(ref)
            continue
        need(len(data)>1,'空网络')
        name=data[0];need(name not in groups,'重复网络段 '+name)
        groups[name]=set()
        for line in data[1:]:
            token=line.split()[0]
            ref, _, pin=token.partition('-')
            p=endpoint(ref, pin, f'Protel2 {name}')
            need(p not in seen,'重复或跨网端点 '+p)
            seen[p]=name;groups[name].add(p)
    need(groups,'网表不含网络')
    issues=[]
    review=False
    if refs:
        diff=refs^{p.rsplit('-',1)[0] for p in pins}
        if diff: issues.append('器件清单差异 '+' '.join(sorted(diff)))
    for p,n in seen.items():
        if p not in pins or pins[p] in ('NC','OPEN'):
            issues.append(f'{p} 预期 {pins.get(p,"未登记")} 实际 {n}')
    for n,ps in want.items():
        ns={seen.get(p,'<缺失>') for p in ps}
        if len(ns)!=1 or '<缺失>' in ns:
            issues.append(f'{n} 断开或缺失 '+', '.join(f'{p}={seen.get(p,"缺")}' for p in sorted(ps)))
            continue
        g=next(iter(ns))
        if groups[g]!=ps: issues.append(f'{n} 混入 '+', '.join(sorted(groups[g]-ps)))
        if g!=n:
            if groups[g]==ps and automatic_change(n,g):
                review=True
                print('REVIEW 自动网名',n,'->',g)
            else:
                issues.append(f'网名不同 {n} -> {g}')
        if len(ps)==1:
            review=True
            print('REVIEW 单端网络',n,*ps)
    for s in issues: print('FAIL',s)
    if issues: return 1
    if review: return 3
    print('PASS 端点集合一致',len(want),'网',len(seen),'已连接引脚',len(pins)-len(seen),'未接脚。NC 标志、方向和封装需另查。')
    return 0
if __name__=='__main__':
    if len(sys.argv)!=3:
        print('python check_net.py pins.csv actual.net', file=sys.stderr)
        sys.exit(2)
    try: sys.exit(check(*sys.argv[1:]))
    except (ValueError,IndexError,OSError,csv.Error) as e:
        print('STOP',e,file=sys.stderr)
        sys.exit(2)
