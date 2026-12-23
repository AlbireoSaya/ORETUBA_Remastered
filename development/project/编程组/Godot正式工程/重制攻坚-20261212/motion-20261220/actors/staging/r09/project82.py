"""#82: preserve the formal region sampler when lifting the eight reviewed insertions."""
import json,sys
from pathlib import Path
import project80 as b
import verify80 as previous
from project80 import g,p,content,digest,preserve,FACE,GUIDES,SHADER

PATCH='ef32da658a86402d21855eb1e5c6c3579e994e3992d3eae36e71d724257ae210'
NOTE='ab75abe5c7843d8a4c8a8dd64ceaeeae9d02b6b3e7f73d7cae693297c16c34e7'
BUILDER='ea3abf3a4446a181d786a574fb5baecb5771b200f4288c500a9deeb1b6efa8c7'
BASE='3c996e5c5a22d36318a7d0f236ac7c8f04fca25a14e2d5e91481282a4cc790e5'
PRIOR_CHECK='3f6938e3c4aca5363aee5979e4c25cef20c5153b221db005de929e41284a2094'
OLD_DEMO='813d97ba7361b50a06a8e367a68eaff60fda4cd725a55ed1739b0815bf53dcfc'
ROOT=g.OUT.parent/'r09dev82'
TARGET=ROOT/'project'
RESULT={FACE:b.RESULT[FACE],SHADER:'970c89d18c2f70c3692b9ad0abd6fe10c631a6398f029cfada8c0661750af085'}
RAW=b'\t\t\tvec4 surface_a=texture(source,vec2(pixel.x,src_y)/motion_size);\n'
REGISTERED=RAW.replace(b'=texture(',b'=story_read(')
FORMAL=b.domain.keys('extra_hiy_024_v1204 extra_pre_eri02g extra_pre_eri03g extra_pre_hiy03 hiy_c10l hiy_c16s hiy_c25l')
EXCLUDE=b.domain.keys('asu_g08l asu_g08x hiy_c16l')


def apply(before,operations,translate=False,undo=False):
    result=before
    for i,op in (reversed(list(enumerate(operations)))if undo else enumerate(operations)):
        assert set(op)=={'needle','insert','source','count'}and op['count']==1
        needle,val=op['needle'].encode(),op['insert'].encode()
        if translate:
            assert op['source']==SHADER and val.endswith(needle)
            if i==1:
                assert needle==RAW and val.count(RAW)==1 and val.endswith(RAW)
                needle,val=REGISTERED,val.removesuffix(RAW)+REGISTERED
            else:
                assert RAW not in val and RAW not in needle
        if undo:needle,val=val,needle
        assert result.count(needle)==1
        result=result.replace(needle,val,1)
    return result


def projection():
    assert digest(content(Path(previous.__file__),PRIOR_CHECK))==PRIOR_CHECK
    base=json.loads(content(g.OUT/'candidate.json',BASE))
    old={n:content(b.TARGET/n,h)for n,h in b.RESULT.items()}
    assert base['result']==b.RESULT and base['patch']==b.PATCH
    spec=json.loads(content(p.EYES/'wide87/formal-patch.json',PATCH))
    note=json.loads(content(p.EYES/'wide87/preflight.json',NOTE))
    assert digest(content(p.EYES/'r82_register01.py',BUILDER))==note['builder']
    assert note['predecessor']==OLD_DEMO and note['operations']==PATCH
    assert note['source_evidence']==spec['basis'] and spec['trial']==note['source_sha256']
    for name,h in spec['basis'].items():assert digest(content(p.VERT/name,h))==h
    assert set(note['formal_intersections']['formal_root'])==set(spec['formal'])==FORMAL
    assert set(spec['trial_only'])==EXCLUDE and spec['pairs']==note['maps']
    ops=spec['formal_operations']
    assert len(ops)==8 and ops==spec['operations'][:8]
    prior=json.loads(content(p.EYES/'wide85/formal-patch.json',b.PATCH))
    assert prior['trial']==spec['prior']
    for k in FORMAL:
        assert spec['pairs'][k]==prior['pairs'][k]
        assert spec['formal_sockets'][k]==prior['formal_sockets'].get(k)
    # The upstream hash 57b0... is deliberately checked on wide85, not the
    # release. Its raw texture() anchor must not replace story_read().
    start=content(p.EYES/'wide85/portrait.gdshader',spec['prior'][SHADER])
    assert digest(apply(start,ops))==spec['formal_base_shader_plus_ops']
    exp=json.loads(content(p.EYES/'wide86/preflight.json',OLD_DEMO))
    for key,edits in ((FACE,[spec['trial_guard']]),(SHADER,spec['operations'])):
        filename=key.split('/')[-1]
        before=content(p.EYES/'wide86'/filename,exp['source_sha256'][key])
        after=content(p.EYES/'wide87'/filename,spec['trial'][key])
        assert all(op['source']==key for op in edits)
        assert apply(before,edits)==after and apply(after,edits,undo=True)==before
    assert all(op['source']==SHADER for op in ops)
    assert not any('motion_socket==30.'in op['insert']for op in ops)
    patch=apply(old[SHADER],ops,translate=True)
    assert digest(patch)==RESULT[SHADER]
    assert apply(patch,ops,translate=True,undo=True)==old[SHADER]
    assert patch.count(REGISTERED)==1 and RAW not in patch
    for token in [b'uniform ',b'texture(',b'textureLod(',b'texelFetch(',b'#include ',b'story_read(',b'speech',b'Speech',b'motion_open_pen']:
        assert [l for l in old[SHADER].splitlines()if token in l]==[l for l in patch.splitlines()if token in l],token
    assert len(patch)-len(old[SHADER])==sum(len(op['insert'].encode())-len(op['needle'].encode())for op in ops)==2543
    return {FACE:old[FACE],SHADER:patch},spec,note


def main():
    assert sys.argv[1:]in ([],['--write'])
    new,spec,note=projection()
    for name,data in new.items():
        if sys.argv[1:]:preserve(TARGET/name,data)
        assert data==content(TARGET/name,RESULT[name])
        print(name,len(data),digest(data))


if __name__=='__main__':
    main()
