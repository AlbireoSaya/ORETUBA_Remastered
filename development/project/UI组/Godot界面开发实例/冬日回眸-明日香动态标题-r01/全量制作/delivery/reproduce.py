"""Verify an archived build as a path mapping. Never write through the live project or duplicate original art."""
from compose import *

def resolve(root,version):
    assert version in ['verify01','verify02','verify03']
    folder=E/('候选-'+root)
    assert re.fullmatch(r'[a-z0-9_-]+',root) and folder.resolve()==folder
    archive=folder/'前序'
    ref=read(folder/'交付.json')
    assert ref['tag']==root
    manifest=folder/'运行清单.sha256'
    assert sha(manifest)==ref['manifest']
    items=lambda f:{k:h for h,k in (line.split('  ',1) for line in f.read_text('utf8').splitlines())}
    normalized={k[8:]:v for k,v in items(manifest).items() if k.startswith('project/')}
    wanted=items(archive/(version+'.sha256'))
    assert normalized.keys()==wanted.keys() and len(wanted)==339
    base=SRC if (SRC/'motion').is_dir() else PROJ
    plan={}
    for key,digest in wanted.items():
        p=base/key
        if digest!=normalized[key]:
            if key=='motion/catalog/index.json':
                assert version=='verify01'
                p=P/'catalog/phase03/index.json'
            elif key=='motion/faces/voice.gd':
                assert version in ('verify01','verify02')
                p=archive/'faces/history/r1k/voice.gd.txt'
            else:raise ValueError(key)
        assert physical(p) and sha(p)==digest,key
        plan[key]=p
    backup=E/'更新前文本/project/main.tscn.txt'
    assert sha(backup)==read(archive/'gateway/freeze-ui05.json')['originals']['project/main.tscn']
    original=read(folder/'运行'/(version+'.json'))
    assert original['inputs']==hashlib.sha256(obj(wanted)).hexdigest()
    print(version,len(plan),original['inputs'],[k for k,v in plan.items() if v!=base/k])
    return plan

if __name__=='__main__':
    for key in ('verify01','verify02','verify03'):resolve(sys.argv[1],key)
