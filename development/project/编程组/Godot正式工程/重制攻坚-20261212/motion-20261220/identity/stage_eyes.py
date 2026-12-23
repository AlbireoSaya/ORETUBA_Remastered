"""Shadow-build a four-file candidate only under the formal scratch path."""
from selection import *

def make():
    assert sha(FI/'seals/r01.json')=='ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3'
    input_dir=FI/'project/motion/identity'
    output=II/'kur03-preview'
    old=load(II/'dependencies.json')
    new=load(II/'kur03-dependencies.preview.json')
    assert new['roots']==old['roots'] and sha(II/'kur03-dependencies.preview.json')=='4192f3e76d9f5e840555f089b71d704c2ae33f6e686ecb13be7e23d2799c911b'
    field=load(II/'kur03-impact.json')['rows']
    sample=I.parent/'speech/renderer/eyes/kur03/index.json'
    assert sha(sample)=='697bcac065933804bc2553fe16e13e0be2552aca6ee574e6a7555beb5648b568'
    refined={v['id']:v for v in load(sample)['portraits']}
    heads=load(input_dir/'index.json')
    roots=set(old['roots'])
    before=set(heads['actors'])
    after=roots|set(new['support'])
    assert before-after=={'portrait:extra_asu_041_v358'} and after-before=={'portrait:mis01a_altota','portrait:asu_d02x'}
    expected={}
    for actor in ('asu','mis','kur'):
        name='profile-'+actor+'.json'
        doc=load(input_dir/name)
        for i in before-after:
            if i in doc:
                assert i not in roots
                del doc[i]
        for i in after-before:
            a=catalog[i]
            if a['actor_id']==actor:
                doc[i]=take(a,'actor','actor_id','character_id','size','file','bytes','sha256','parts','recipe_id','outfit','pose','pose_id','variant','camera','face','id','eligible','quality','source','asset_key')
        for i in field:
            if i not in doc or i not in roots:continue
            assert actor=='kur' and field[i]['active']
            assert doc[i]['body']==refined[i]['body'] and doc[i]['facial']==reg[i]['facial']
            assert doc[i]['facial']['mouth']==refined[i]['facial']['mouth']
            doc[i]['facial']=refined[i]['facial']
        expected[name]=doc
    heads['actors']={i:catalog[i]['actor_id']for i in after}
    expected['index.json']=heads
    changes={}
    for name,data in sorted(expected.items()):
        before_file=input_dir/name
        path=output/name
        write(path,data)
        a=load(before_file)
        if name=='index.json':
            assert [k for k in a if a[k]!=data[k]]==['actors']
            delta=sorted(before^after)
        else:
            delta=sorted(k for k in a.keys()|data.keys() if data.get(k)!=a.get(k))
            for k in delta:
                if k in a and k in data:
                    assert [key for key in a[k] if a[k][key]!=data[k][key]]==['facial']
        changes[name]=dict(before=sha(before_file),candidate=sha(path),changed=delta)
    assert len(changes['profile-kur.json']['changed'])==24
    write(output/'plan.json',dict(schema=1,changes=changes,eligible_changed=0,profiles_before=len(before),profiles_after=len(after),
        source=sha(FI/'seals/r01.json'),runtime_applied=False))
    print(sha(output/'plan.json'))
if __name__=='__main__':make()
