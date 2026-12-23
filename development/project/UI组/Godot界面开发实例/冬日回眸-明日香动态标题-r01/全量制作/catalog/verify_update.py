"""Compare approved stage paths and the 24 portrait edits; allow CG eyes-only metadata updates."""
import zipfile
from inventory import *
from check_cg import check,APPROVED
from lock_portraits_r3 import LOCK,build as verify_portraits
from publish import STAGE,RUNTIME
HISTORY=ROOT/'临时/Wingless-FullMotion-20261219/cg/cg-r4-source-review.zip'
def reviews():
    a=HERE/'phase01';b=HERE/'phase02'
    assert digest(a/'assembly.json')=='839468335fde77b2f70f50f7de2aeaa1de383899c2bbdc1b478984625e23bd84'
    assert digest(b/'assembly.json')=='83f3b37900bbb2a562b437bed79bc20f0f324bbd5b0afe724ee4cf572b1dd89c'
    for folder in [a,b]:
        origin=read(folder/'assembly.json')
        for f in ['index.json','pack.jsonl','aliases.jsonl']:
            assert origin['pins'][rel(folder/f)]==digest(folder/f)
    for name in ('index.json','pack.jsonl'):assert (a/name).read_bytes()==(b/name).read_bytes()
    old={x['id']:x for x in lines(a/'aliases.jsonl')}
    new={x['id']:x for x in lines(b/'aliases.jsonl')}
    assert old.keys()==new.keys()
    affected=[]
    for k in old:
        fields={f for f in set(old[k])|set(new[k])if old[k].get(f)!=new[k].get(f)}
        if fields:
            assert fields=={'geometry_key'} and k.startswith('portrait:')
            affected.append(k)
    assert sorted(affected)==read(LOCK)['changed']
    verify_portraits(False)
    assert digest(APPROVED)=='cfee0ce3d25fd08371147dd4274ac17812e016bd35e752471428e5f9cd833b7a'
    permissions=check(list(lines(APPROVED)),STAGE/'entries.jsonl',new.values(),read(b/'index.json'))
    index=RUNTIME/'cg/index.json'
    assert digest(HISTORY)=='45ceeeb2274ee4dd411dbda3d6cb2d856f7ea89695b3daf25d6a7a04f59d74a5'
    with zipfile.ZipFile(HISTORY) as z:
        prior=z.read('project/motion/cg/index.json')
        assert sha(prior)==origin['pins'][rel(index)]
        assert sha(z.read('cg/coverage.jsonl'))==origin['pins'][rel(P/'cg/coverage.jsonl')]
    before=json.loads(prior);after=read(index)
    old_eyes={};new_eyes={}
    for data,eyes in [(before,old_eyes),(after,new_eyes)]:
        for k,card in data['items'].items():
            eyes[k]=[person.pop('eyes',None)for person in card.get('people',[])]
    assert before==after,'Non-eye changes need a separate review'
    cg_ids=sorted(k for k in new_eyes if old_eyes[k]!=new_eyes[k])
    return dict(stage='phase02',manifest_sha256=digest(b/'assembly.json'),same_index_and_files=True,
                changed_portrait_geometry_keys=sorted(affected),approved=permissions,r4_archive=rel(HISTORY),
                r4_sha256=sha(prior),current_cg_sha256=digest(index),changed_cg_eye_keys=cg_ids,
                active_cg_edits=sorted(set(cg_ids)&set(new)),current_pose_sha256=digest(LOCK))
if __name__=='__main__':
    assert __debug__
    print(js(reviews()))
