"""Append-only proof for the signed r01 files that could change in an overlay."""
from pathlib import Path
import hashlib,json
from collections import Counter

def digest(data):return hashlib.sha256(data).hexdigest()
def freeze_r01():
    here=Path(__file__).resolve().parent
    assert here.drive.upper()=='X:' and here.name=='identity'
    history=here/'history/r01'
    seal='seals/r01.json'
    token='ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3'
    selected={'motion/identity/'+name+'.json'for name in ('index','profile-kur','profile-mis','profile-asu')}
    def pin(path,sha):
        target=history/path
        if target.exists():
            assert digest(target.read_bytes())==sha
            return
        source=here/path
        assert source.resolve().is_relative_to(here) and target.resolve().is_relative_to(history)
        data=source.read_bytes()
        assert digest(data)==sha
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb')as f:f.write(data)
        assert digest(target.read_bytes())==sha
    pin(seal,token)
    files=json.loads((history/seal).read_bytes())['files']
    assert len(files)==43 and selected<=files.keys()
    # A revision can additionally preserve a script if the QA launcher reveals a parser issue.
    stats=Counter()
    for p,row in files.items():
        path='project/'+p
        if p in selected:pin(path,row['sha256'])
        archived=(history/path).exists()
        chosen=(history if archived else here)/path
        assert chosen.resolve().is_relative_to(here) and digest(chosen.read_bytes())==row['sha256'],p
        stats['archived' if archived else 'shared']+=1
    print(token,dict(stats))
if __name__=='__main__':freeze_r01()
