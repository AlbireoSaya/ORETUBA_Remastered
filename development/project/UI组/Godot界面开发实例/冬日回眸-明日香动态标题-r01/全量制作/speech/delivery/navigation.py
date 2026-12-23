"""Keep r2's checks, update only the expected visible pose of three approved portraits."""
from review import *
EXPECT={"portrait:hiy_c14x":"hiy03b","portrait:hiy_c15x":"hiy03","portrait:hiy_e14x":"hiy05b"}
REFERENCES={"portrait:hiy_c14x":"portrait:hiy_c03x","portrait:hiy_c15x":"portrait:hiy_c01x","portrait:hiy_e14x":"portrait:hiy_e10x"}
def navigation(d):
    profiles={r['id']:r for r in read(SRC/'motion/catalog/index.json')['portraits']}
    assert all(profiles[k]['pose_id']!=v==profiles[REFERENCES[k]]['pose_id'] for k,v in EXPECT.items())
    old=manifest_rows(C/'验证清单.sha256')
    folder=d/'navigation'
    assert not folder.exists() and folder.resolve()==folder and folder.is_relative_to(U)
    changes={}
    for rel in ['tests/probe.gd','gateway/controls.gd','gateway/self_test.gd']:
        base=P/rel
        assert old['全量制作/'+rel]==sha(base)
        b=base.read_bytes()
        target=folder/rel
        if rel=='gateway/self_test.gd':
            match=b'row.pose_id, row.id]'
            insert=json.dumps(EXPECT,separators=(',',':')).encode('ascii')+b'.get(row.id, row.pose_id), row.id]'
            assert b.count(match)==1
            b=b.replace(match,insert)
            assert b.count(insert)==1 and b.replace(insert,match)==base.read_bytes()
        put(target,b)
        changes[rel]={'original':sha(base),'checked':sha(target)}
    assert [p for p,x in changes.items()if x['original']!=x['checked']]==['gateway/self_test.gd']
    dump(d/'navigation.json',dict(scripts=changes,expected=EXPECT,approved_examples=REFERENCES))
    return folder/'tests/probe.gd'

