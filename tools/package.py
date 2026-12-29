"""Build a reproducible skill-only ZIP. No third-party dependencies."""
from pathlib import Path
import re, zipfile, sys
root = Path(__file__).resolve().parents[1]
name = 'blake-ui-motion'
base = root / 'skills' / name
paths = ['SKILL.md','agents/openai.yaml','assets/icon.svg','references/layout.md','references/motion.md']
files = {p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file()}
if files != set(paths) or any(p.is_symlink() for p in base.rglob('*')):
    sys.exit(f'Unexpected skill contents. Check {files ^ set(paths)} and symlinks.')
data = {p:(base/p).read_bytes().replace(b'\r\n',b'\n') for p in paths}
main = data['SKILL.md'].decode()
if not main.startswith('---\nname: '+name+'\ndescription: ') or '\n---\n' not in main:
    sys.exit('Invalid frontmatter')
for p,content in data.items():
    if p.endswith('.md'):
        for ref in re.findall(r'\]\(([^)]+)\)',content.decode()):
            if not ref.startswith(('https://','http://')) and not (base/p).parent.joinpath(ref).is_file():
                sys.exit('Missing reference '+ref)
out = root / (name+'.zip')
with zipfile.ZipFile(out.with_suffix('.zip.tmp'),'w') as z:
    for p,b in data.items():
        entry=zipfile.ZipInfo(name+'/'+p)
        entry.create_system=3
        entry.external_attr=0o100644 << 16
        z.writestr(entry,b)
out.with_suffix('.zip.tmp').replace(out)
print('Built',out.name,len(paths),'files')
