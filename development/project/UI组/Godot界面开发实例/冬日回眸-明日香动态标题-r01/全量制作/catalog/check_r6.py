"""Check a single CG near-eye correction against the independently frozen r5 archive."""
import zipfile
from inventory import *
from assemble import RUNTIME
from verify_update import reviews
R5=ROOT/'临时/Wingless-FullMotion-20261219/cg/cg-r5-source-review.zip'
STAMP=HERE/'phase03-r6.json'
FOLDER=HERE/'phase03'
def verify(write=False):
    assembly=FOLDER/'assembly.json'
    assert digest(assembly)=='2866bc7258c22f5327910d4e10ec0cea4a92be7ccf7c1b2220d6414438d87bf1'
    pins=read(assembly)['pins']
    source=RUNTIME/'cg/index.json'
    assert digest(R5)=='75a690ded099a441db6d95088246fb2516994093bd0b66d92c0fc5bf7fef9061'
    with zipfile.ZipFile(R5)as z:
        data=z.read('project/motion/cg/index.json')
        assert sha(data)==pins[rel(source)]
        coverage=sha(z.read('cg/coverage.jsonl'))
        assert coverage==pins[rel(P/'cg/coverage.jsonl')]==digest(P/'cg/coverage.jsonl')
    prior=json.loads(data); end=read(source)
    affected=[k for k,r in prior['items'].items() if r!=end['items'][k]]
    assert affected==['cg:mis72'],affected
    changed=[]
    for i,(a,b)in enumerate(zip(prior['items']['cg:mis72']['people'],end['items']['cg:mis72']['people'],strict=True)):
        left=a.pop('eyes',[]);right=b.pop('eyes',[])
        if left!=right:
            assert i==0 and len(left)==len(right)==1
            changed.append(dict(person=i,before=sha(js(left).encode()),after=sha(js(right).encode())))
    assert prior==end and len(changed)==1
    assert digest(source)=='7e6370d6c03b6cc27ba12ebe30fff3663c46972b94f399a6061aeadb3893258b'
    active=read(FOLDER/'index.json')
    assert sum(x['id']=='cg:mis72' for x in active['cg'])==1
    assert digest(source)==reviews()['current_cg_sha256']
    subset={rel(p):digest(p) for p in (FOLDER/'index.json',FOLDER/'pack.jsonl',FOLDER/'aliases.jsonl',RUNTIME/'portraits/index.json',RUNTIME/'faces/lids.json')}
    assert all(pins[k]==v for k,v in subset.items())
    info=dict(schema='wings-cg-eye-update/1',phase='phase03',assembly=digest(assembly),changed_ids=affected,changed_eye_parameters=changed,
              archive=rel(R5),archive_sha256=digest(R5),source=rel(source),prior=sha(data),current=digest(source),
              coverage_sha256=coverage,preserved=subset,generator=digest(HERE/'check_r6.py'))
    if write:
        assert not STAMP.exists()
        save(STAMP,(js(info)+'\n').encode())
    else:assert read(STAMP)==info
    return info
if __name__=='__main__':
    assert __debug__
    state=verify('--write'in sys.argv)
    print('verified',state['changed_ids'],state['current'],'signature',digest(STAMP))
