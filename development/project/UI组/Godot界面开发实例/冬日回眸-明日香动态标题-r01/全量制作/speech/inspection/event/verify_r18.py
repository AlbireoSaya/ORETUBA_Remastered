"""Read back an independent event inspection package and the installed two-file overlay.
This script does not run the game, inspect unrelated images or write an asset.
"""
from pathlib import Path
from hashlib import sha256
import argparse

HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
INDEX=HERE/'freeze-r18.sha256'
def fingerprint(data):
    return sha256(data).hexdigest()

def plan():
    live=BASE/'project/motion/cg'
    assert {p.name for p in live.iterdir()}=={'surface.gd','paper.gdshader'}
    files=[x for x in HERE.rglob('*') if x.is_file() and x!=INDEX and '__pycache__' not in x.parts]
    files.extend(live.iterdir())
    result=[]
    for f in sorted(files,key=lambda p:p.relative_to(BASE).as_posix()):
        assert f.resolve().is_relative_to(BASE) and not f.is_symlink()
        assert f.suffix in ('.py','.json','.jsonl','.ps1','.md','.gd','.gdshader')
        result.append(fingerprint(f.read_bytes())+'  '+f.relative_to(BASE).as_posix()+'\n')
    return ''.join(result).encode('utf8')

def check(freeze):
    if not freeze:assert INDEX.read_bytes()==plan()
    from close_r16 import archive16
    from final_observations import build
    from recheck import U,H,sha,read
    assert U==HERE
    previous,base=archive16()
    rows,final=build(installed=True)
    assert sha(U/'events-r18.json')=='6e828e8912a6828d17e207777b719b2f36af313ffc433aaf5c84113dde17311d'
    assert sha(U/'events-r18.jsonl')=='2775fc933d43615e473339600ebd19dacb75ce1c56f27c5141fe759d8749624e'
    assert sha(U/'candidate-r18.json')=='ddcd391e618cf310ae99bf4af3111325870b74c26bd97936fbccdfbbc0146969'
    assert sha(H.parent/'fringe/delta-18.json')=='ed44a49ce1d0599d40ce90afc0e7b97044480d6306f86765004d0e6cb562221b'
    assert final['facts']['graded']==dict(ok=145,watch=97)
    assert len(rows)==len(previous)==242
    assert final['runtime']['files']==read(U/'candidate-r18.json')['files']
    assert all(q['final']['verdict']=='ok' or q['final']['rect'] for q in rows)
    assert all(q['final']['note'].strip() and q['old']['note'].strip() for q in rows)
    if freeze and not INDEX.exists():
        with INDEX.open('xb') as stream:
            stream.write(plan())
    assert INDEX.read_bytes()==plan()
    print('r18 scope validated',len(INDEX.read_bytes().splitlines()),sha(INDEX))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--freeze',action='store_true')
    check(p.parse_args().freeze)
