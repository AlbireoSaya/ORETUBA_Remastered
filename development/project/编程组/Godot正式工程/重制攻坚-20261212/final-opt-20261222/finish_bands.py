"""Retire only this run's own single-strip scratch streams, after coverage,
hash checks and a successful install of the proven multi-strip replacement."""
from bandpack import *
from deploy import idle
from take_evidence import load
from proof_art import SEAL
from audit import assembly

def finish():
    idle()
    assert not (GAME/'private_probe.gd').exists() and not RETIRED.exists()
    lower_priority()
    final=approved()
    assert final and SEAL.name=='paint-approval-bands.json'
    proof=load(SEAL)
    alias=proof['validation']
    directory=QA/'runs'/alias
    verified=load(directory/'result.json')
    assert proof['release']==PIN and verified['image_proof']==proof['evidence']
    assert verified['ok'] and verified['images']['pixels']==5971073863 and not verified['images']['mismatches']
    assert proof['evidence']['receipts']==digest(directory/'images.ndjson')
    rows={r[0]:r for r in map(json.loads,(directory/'images.ndjson').read_bytes().splitlines())}
    assert len(rows)==4852
    info=load(QA/'assembly.json')
    for field,k in [('art','fast/art.gd'),('data','fast/data.gd'),('index','fast/art.idx')]:
        assert info['inputs'][k]==proof['evidence'][field]
    assert info['pack']==digest(GAME/PCK) and info['base']==digest(SRC/PCK)==PIN
    assembly(info['pack'])
    old=current()
    items={}
    intent=BAND/'retiring.json'
    resume=intent.exists()
    for k,row in final.items():
        before=destination(k,'.webp')
        replaced=destination(k,'.wfi')
        assert before!=replaced and before.parent==replaced.parent and replaced.stat().st_size==row[0]
        entry=rows[Path(k).stem]
        assert entry[10]==row[1]==digest(replaced) and entry[5]==row[0]
        assert before.is_relative_to(GAME) and before.suffix=='.webp'
        if before.exists():assert digest(before)==old[k][5] and before.stat().st_size==old[k][4]
        else:assert resume
        items[before.relative_to(GAME).as_posix()]=[old[k][4],old[k][5],row[0],row[1]]
    saved=sum(v[0]-v[2]for v in items.values())
    total=sum(v[0]for v in items.values())
    assert saved>0 and total==load(PROOF)['before']
    record={'release':info['pack'],'catalog':digest(PROOF),'evidence':digest(SEAL),
        'old_scratch':items,'count':len(items),'temporary_bytes':total,'saved':saved}
    if resume:assert load(intent)==record
    else:save_json(intent,record)
    idle()
    for key,checks in items.items():
        target=destination(key[:-5]+'.png','.webp')
        assert target==(GAME/key) and target.resolve()==target
        if not target.exists():continue
        assert target.stat().st_nlink==1 and digest(target)==checks[1]
        assert digest(destination(key[:-5]+'.png','.wfi'))==checks[3]
        target.unlink()
    assert not any((GAME/name).exists()for name in items)
    save_json(RETIRED,{k:v for k,v in record.items()if k!='old_scratch'}|{'log':digest(intent)})
    print('retired',len(items),total,'saved',saved,flush=True)
if __name__=='__main__':finish()
