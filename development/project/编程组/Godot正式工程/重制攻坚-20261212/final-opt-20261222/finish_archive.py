"""Replace only the current run's loose, byte-exact copies after a Godot seek audit."""
from archive import *
from deploy import idle
def retire(label):
    idle()
    names=chosen()
    rows=json.loads((QA/'archive.json').read_bytes())
    run=json.loads((QA/'runs'/label/'result.json').read_bytes())
    installed=json.loads((QA/'assembly.json').read_bytes())
    assert installed['pack']==digest(GAME/PCK) and run['ok'] and run['mode']=='archive'
    assert run['delta']==digest(QA/'runtime.delta.pck')
    assert run['archive']['count']==len(rows)==814 and run['archive']['windows']>=5000
    assert sum(r[0] for r in rows.values())==run['archive']['original'] and set(rows)==set(names)
    evidence={'pack':installed['pack'],'test':label,'files':rows}
    for k,r in rows.items():
        path=GAME/k
        assert path.is_relative_to(GAME/'formal_data') and '..' not in path.parts and path.suffix in ('.json','.jsonl')
        assert names[k]==r[1] and digest(SRC/k)==r[1] and digest(GAME/(k+'.wfc'))==r[3]
        if not path.exists() and (QA/'retired-archive.json').is_file():continue
        assert path.resolve()==path and path.stat().st_nlink==1 and digest(path)==r[1]
    idle()
    save_json(QA/'retired-archive.json',evidence)
    for k,r in rows.items():
        path=GAME/k
        if not path.exists():continue
        assert path.resolve(strict=True)==path and path.stat().st_nlink==1 and digest(path)==r[1]
        path.unlink()
    print('Retired loose scratch only',len(rows),sum(r[0] for r in rows.values()))
if __name__=='__main__':retire(sys.argv[1])
