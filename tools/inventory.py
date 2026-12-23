"""Reference existing development sources without mirroring a working tree."""
from pathlib import Path
import os,json,argparse,collections
ROOT=Path(__file__).resolve().parents[1]
EXT=set('gd gdpart gdshader py pyw c h inc cpp hpp cs rs zig js ts tjs ks ps1 cmd bat sh lua go gdextension godot tscn tres gdshaderinc pyx rb java cc glsl'.split())
SKIP={'.git','__pycache__','.godot','node_modules','.venv','private'}
def scan(path,base):
    for item in sorted(os.scandir(path),key=lambda x:x.name):
        if item.name in SKIP or item.stat(follow_symlinks=False).st_file_attributes & 1024:continue
        p=Path(item.path)
        if p==ROOT:continue
        if item.is_dir():
            yield from scan(p,base)
        elif p.suffix[1:].lower() in EXT:
            yield [p.relative_to(base).as_posix(),item.stat().st_size]

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',required=True,type=Path)
    parser.add_argument('--lab',required=True,type=Path)
    a=parser.parse_args()
    target=ROOT/'assets/local'
    target.mkdir(exist_ok=True,parents=True)
    groups=collections.Counter()
    with (target/'sources.jsonl').open('w',encoding='utf8') as out:
        for tag,folder in [('project',a.project),('voice',a.lab/'男主配音接口'),('index',a.project.parents[1]/'工具/五源素材索引')]:
            if not folder.is_dir():continue
            for name,size in scan(folder.resolve(),folder.resolve()):
                groups[tag]+=1
                out.write(json.dumps([tag,name,size],ensure_ascii=False)+'\n')
        for key,(size,pin) in json.loads((ROOT/'assets/install.json').read_bytes()).items():
            if key.endswith(('.gd','.cmd')):
                groups['installed']+=1
                out.write(json.dumps(['installed',key,size,pin],ensure_ascii=False)+'\n')
    print(dict(groups))
