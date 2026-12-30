"""Build a portable Windows folder from a dedicated CPython 3.13 environment."""
import importlib.metadata
import shutil
import subprocess
import sys
from pathlib import Path

root=Path(__file__).resolve().parent
dest=(Path(sys.argv[1]) if len(sys.argv)>1 else root/'dist').resolve()
out=dest/'OrbitStudio'
if out.exists():
    raise SystemExit('Choose an empty output path. Existing workspaces must be preserved.')
vendor=root/'engine/vendor'
if not (vendor/'moderngl').is_dir():
    raise SystemExit('Install engine/requirements.txt into engine/vendor first.')
subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--onedir','--windowed',
    '--name','OrbitStudio','--icon','assets/orbit.ico','--distpath',str(dest),
    '--workpath',str(dest/'build'),'--specpath',str(root),
    '--collect-data','UnityPy','--collect-data','archspec','--hidden-import','PySide6.QtSvg',
    '--exclude-module','fmod_toolkit','--exclude-module','pyfmodex',
    '--add-data','assets;assets','--add-data','mod/characters.json;mod',
    '--add-data','mod/templates;mod/templates','studio.py'],cwd=root,check=True)
engine=out/'_internal/engine'
engine.mkdir(exist_ok=True)
for name in ('worker.py','draw.py'):
    shutil.copyfile(root/'engine'/name, engine/name)
shutil.copytree(vendor,engine/'vendor',ignore=shutil.ignore_patterns('__pycache__','*.pyc','direct_url.json','*.dist-info','bin'))
notices=out/'licenses'
notices.mkdir(exist_ok=True)
for dist in list(importlib.metadata.distributions())+list(importlib.metadata.distributions(path=[str(vendor)])):
    name=dist.metadata['Name']
    if name in ('fmod_toolkit','pyfmodex'):
        continue
    for f in dist.files or []:
        if any(term in f.name.upper() for term in ('LICENSE','COPYING','NOTICE','COPYRIGHT')) and f.suffix not in ('.py','.pyc'):
            path=dist.locate_file(f)
            if path.is_file():
                target=notices/name/f.name
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(path,target)
for file in ('THIRD_PARTY.md','README.md','CREDITS.md'):
    if (root/file).exists():
        shutil.copyfile(root/file,out/file)
if (root/'licenses').is_dir():
    shutil.copytree(root/'licenses',notices,dirs_exist_ok=True)
print('Portable tool:',out)
