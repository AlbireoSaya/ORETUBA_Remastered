"""Read-only proof for the r10 study overlay and immutable local trial archives."""
from pathlib import Path
from hashlib import sha256
import json
import sys

V=Path(__file__).resolve().parent
U=V.parents[2]
S=U.parents[1]
ARCH=V/'history-r10'
TITLE='routes/eyes/lid.gdshader'
ROOM='actor/face/portrait.gdshader'
MANIFEST='e38c7082a1d8c1de8dbcbc4d3eaacda11b19d2b441d4e4c61b6b39a87c69267a'
VERIFIED='77a984930b80b8fc03f5ed8c4148e2ba878bd7979b24b8fceb24739aa5a4c9f7'
FINAL={'title':'701d40cf1c37f144b00a82171b0da621a311f953d2598f7e89bb256e16186672',
       'room':'60f8dd83ccdb4bfda25d153cb881d6999eeafc45a8f67954de63aa746c2b9952'}

def digest(path):
    return sha256(path.read_bytes()).hexdigest()

def verify():
    if not __debug__:
        raise RuntimeError("verification requires assertions")
    assert digest(ARCH/'manifest.json')==MANIFEST
    contents=json.loads((ARCH/'manifest.json').read_text('utf8'))
    assert digest(ARCH/'verified.json')==contents['sealed']==VERIFIED
    verified=json.loads((ARCH/'verified.json').read_text('utf8'))
    assert verified['sources']==FINAL
    assert len(contents['versions'])==12
    for key,row in contents['versions'].items():
        dest=ARCH/key
        assert dest.resolve().is_relative_to(ARCH)
        assert dest.stat().st_size==row['bytes'] and digest(dest)==row['sha256'],key
    for path,name in [(TITLE,'title'),(ROOM,'room')]:
        assert digest(U/'project'/path)==digest(ARCH/('r10/'+path+'.txt'))==FINAL[name]
        assert digest(S/'project'/path)==digest(ARCH/('S/'+path+'.txt'))
        for rev in ('r07','r09','r10'):
            item=contents['versions'][rev+'/'+path+'.txt']
            assert verified['artifacts'][item['origin']]==item['sha256']
    assert digest(ARCH/('prior-U/'+TITLE+'.txt'))==contents['revert-to-trial-overlay'][TITLE]
    assert contents['revert-to-trial-overlay'][ROOM] is None
    for run in ('stageblink01','stageblink10'):
        rows=list(map(json.loads,(ARCH/run/'observations.jsonl').read_text('utf8').splitlines()))
        assert len(rows)==len({x['id'] for x in rows})==24
    assert verified['viewed_files']==sum(len(r['files']) for r in rows)==341
    assert verified['runs']==['stageblink%02d'%i for i in range(1,11)]
    for run in verified['runs']:
        assert verified['receipts'][run]['files']==1501
    assert verified['receipts']['stageblink10']['forelock'][:3]==[77,0,0]
    assert verified['receipts']['stageblink10']['receipts']['result.json']=='c14765c30af9cbf77b620a42483d9920dd3439e75b9e2873a990ec6f8c46c349'
    assert verified['localized'][-1]['changed']=={'kob27':40}
    print('r10 overlay and archives OK. 12 archived entries, 24 subjects, 341 linked visual checks.')
    for name,value in FINAL.items():
        print(name,value)

if __name__=='__main__':
    verify()
