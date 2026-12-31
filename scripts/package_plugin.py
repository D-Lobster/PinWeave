"""Build the portable PinWeave package from tracked runtime files only."""
import json
import hashlib
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def build():
    subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'scripts/atlas.py')],check=True)
    subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'scripts/selftest.py')],check=True)
    cfg = json.loads((ROOT/'plugin.json').read_text(encoding='utf-8'))
    paths = (ROOT/'scripts/runtime-files.txt').read_text(encoding='utf-8').splitlines()
    if not paths or len(set(paths))!=len(paths):
        raise ValueError('empty or duplicate manifest')
    content = {}
    for relative in sorted(paths):
        p = ROOT/relative
        if not p.is_file() or p.is_symlink() or p.resolve() != p or not p.is_relative_to(ROOT):
            raise ValueError(relative)
        if relative not in ['plugin.json','NOTICES.md','assets/pinweave.svg'] and not relative.startswith('skills/'):
            raise ValueError(relative)
        content[relative] = p.read_bytes()
    if sum(k.endswith('/SKILL.md') for k in content) != 8 or 'plugin.json' not in content:
        raise ValueError('missing required components')
    dest = ROOT/'dist'
    dest.mkdir(exist_ok=True)
    archive = dest/(cfg['name']+'-'+cfg['version']+'.zip')
    with tempfile.TemporaryDirectory(dir=dest) as tmp:
        path = Path(tmp)/archive.name
        with zipfile.ZipFile(path,'w') as z:
            for name, data in content.items():
                info = zipfile.ZipInfo(name)
                info.create_system=3
                info.external_attr=0o100644<<16
                z.writestr(info,data,compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(path) as z:
            if z.testzip() or z.namelist()!=sorted(content) or any(z.read(k)!=v for k,v in content.items()):
                raise ValueError('archive verification failed')
        digest=hashlib.sha256(path.read_bytes()).hexdigest()
        os.replace(path, archive)
    print(archive, len(content), digest)

if __name__=='__main__':
    build()
