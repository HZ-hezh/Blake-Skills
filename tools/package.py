"""Build and validate deterministic, reviewable skill and installation release assets."""
from pathlib import Path
import argparse
import hashlib
import io
import re
import stat
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = 'blake-ui-motion'
BASE = ROOT / 'skills' / NAME
ARCHIVE = ROOT / (NAME + '.zip')
CHECKSUMS = ROOT / 'SHA256SUMS'
BUNDLE = ROOT / 'Blake-Skills-install.zip'

def normalized(p):
    data = p.read_bytes()
    if p.suffix.lower() in {'.md','.yaml','.yml','.svg','.html','.css','.js','.json','.txt','.py','.sh','.ps1'} or p.name == 'VERSION':
        data = data.replace(b'\r\n',b'\n')
    return data

def skill_files():
    allowed = {'.md','.yaml','.yml','.svg','.html','.css','.js','.json','.txt','.py'}
    files = {}
    for p in sorted(BASE.rglob('*')):
        rel = p.relative_to(BASE).as_posix()
        if p.is_symlink() or any(part.startswith('.') or part in {'__pycache__','node_modules','cache'} for part in p.relative_to(BASE).parts):
            raise ValueError('Unsafe skill path: '+rel)
        if not p.is_file():
            continue
        if rel not in {'SKILL.md','VERSION'} and (p.relative_to(BASE).parts[0] not in {'references','agents','assets','scripts','examples'} or p.suffix.lower() not in allowed):
            raise ValueError('Unexpected file: '+rel)
        data = normalized(p)
        if not data or len(data) > 2_000_000:
            raise ValueError('Empty or oversized: '+rel)
        files[rel] = data
    required = {'SKILL.md','VERSION','agents/openai.yaml','assets/icon.svg','references/layout.md','references/motion.md','assets/motion-lab.html'}
    if not required <= files.keys():
        raise ValueError('Missing required members: '+str(required-files.keys()))
    version = files['VERSION'].decode().strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+',version):
        raise ValueError('Invalid version')
    main = files['SKILL.md'].decode()
    if not main.startswith('---\nname: '+NAME+'\ndescription: ') or '\n---\n' not in main:
        raise ValueError('Invalid frontmatter')
    if len(main.splitlines()) > 150:
        raise ValueError('SKILL.md exceeds 150 lines')
    for rel, data in files.items():
        if rel.endswith('.md'):
            for ref in re.findall(r'\]\(([^)\s]+)\)',data.decode()):
                if ref.startswith(('https://','http://','#','mailto:')):
                    continue
                ref=ref.split('#',1)[0]
                resolved = (BASE/rel).parent.joinpath(ref).resolve()
                if not resolved.is_relative_to(BASE.resolve()) or not resolved.exists():
                    raise ValueError(f'Missing or out-of-skill link: {rel}: {ref}')
    return files

def zip_bytes(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out,'w',compression=zipfile.ZIP_STORED) as z:
        for p,b in sorted(files.items()):
            entry=zipfile.ZipInfo(p)
            entry.create_system=3
            entry.external_attr=(stat.S_IFREG|0o644)<<16
            entry.compress_type=zipfile.ZIP_STORED
            z.writestr(entry,b)
    return out.getvalue()

def write_or_check(path,data,check):
    if check:
        if not path.is_file() or path.read_bytes()!=data:
            raise ValueError(f'{path.name} is stale; run python tools/package.py')
    else:
        t=path.with_suffix(path.suffix+'.tmp')
        t.write_bytes(data)
        t.replace(path)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--check',action='store_true')
    ap.add_argument('--bundle',action='store_true',help='build standalone installer bundle (not committed)')
    opts=ap.parse_args()
    files=skill_files()
    payload=zip_bytes({NAME+'/'+p:b for p,b in files.items()})
    digest=hashlib.sha256(payload).hexdigest()
    sums=(digest+'  '+ARCHIVE.name+'\n').encode()
    write_or_check(ARCHIVE,payload,opts.check)
    write_or_check(CHECKSUMS,sums,opts.check)
    if opts.bundle:
        names=['README.md','INSTALL.md','Install.cmd','Update.cmd','install.ps1','install.sh','tools/install.py']
        bundle={p:normalized(ROOT/p) for p in names}
        # Windows launchers require CRLF.
        for p in ('Install.cmd','Update.cmd'):
            bundle[p]=bundle[p].replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
        bundle[ARCHIVE.name]=payload
        bundle[CHECKSUMS.name]=sums
        bundle_bytes=zip_bytes(bundle)
        BUNDLE.write_bytes(bundle_bytes)
        print('Bundle',BUNDLE.name,hashlib.sha256(bundle_bytes).hexdigest())
    print('Validated',NAME,files['VERSION'].decode().strip(),len(files),'files',digest)

if __name__=='__main__':
    try: main()
    except (ValueError,OSError) as e: sys.exit(str(e))
