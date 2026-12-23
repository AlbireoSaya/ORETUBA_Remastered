"""Track the old all-pairs run through subsequent, separately exercised updates."""
from measure import *
import re

def transition_proof(current):
    def snap(tag):
        v=read(U/tag/'result.json')
        assert not v['errors'] and v['source_unchanged']
        return v['after']
    def archive(h,ext='.gd'):
        f=U/'history'/(h+ext)
        assert sha(f)==h
        return f.read_text(encoding='utf8')
    def split(s):
        return dict(re.findall(r'(?ms)^(?:static )?func (\w+)(.*?)(?=^(?:static )?func |\Z)',s))
    a=snap('change02')
    assert a==snap('change03')
    b=snap(current)
    actor='motion/actors/'
    allowed={actor+'display.gdshader',actor+'slot.gd'}
    actor_delta={k for k in b.keys()|a.keys() if k.startswith(actor) and b.get(k)!=a.get(k)}
    assert actor_delta==allowed
    for k in ['motion.gd','motion/catalog/index.json','motion/portraits/index.json']:
        assert a[k]==b[k]
    old=archive(a[actor+'slot.gd'])
    new=archive(b[actor+'slot.gd'])
    assert b[actor+'slot.gd']==snap('truepairs03')[actor+'slot.gd']
    old_methods=split(old)
    methods=split(new)
    changes={k for k in methods.keys()|old_methods.keys() if methods.get(k)!=old_methods.get(k)}
    assert changes=={'_same_body','_frame','_attach_crown','_align_crowns','_commit','_register_face'}
    for line in ['const WAIT := 0.150','const CHANGE := 0.230','const EPS := 1.0e-9']:
        assert line in new.splitlines() and line in old.splitlines()
    # Project the same expression clock into the old version. New branches
    # affect the opposed-direction tie while precisely half way through.
    commit=methods['_commit']
    for text in ['\tvar preserve_half := false\n',
                 '\t\t\tpreserve_half = not _prior_at_half\n',
                 ' or (_prior_at_half and absf(_age - CHANGE * 0.5) < EPS)',
                 '\t\t_prior_at_half = preserve_half\n']:
        assert commit.count(text)==1
        commit=commit.replace(text,'')
    assert commit==old_methods['_commit']
    assert methods['_same_body'].endswith(old_methods['_same_body'].split('\n',1)[1])
    assert 'if ARM_POSE.has(a.id) != ARM_POSE.has(b.id):' in methods['_same_body']
    def keys(name):
        body=new.split('const '+name+' := {',1)[1].split('\n}',1)[0]
        return set(re.findall(r'(?m)^\s*"(portrait:[^"]+)":',body))
    special=keys('ARM_POSE')|keys('ARCH')
    assert special=={'portrait:hiy_c14x','portrait:hiy_c15x','portrait:hiy_e14x','portrait:yuu02','portrait:yuu02m'}
    shader=archive(b[actor+'display.gdshader'],'.gdshader')
    earlier=archive(a[actor+'display.gdshader'],'.gdshader')
    for part in ['vec4 ink = texture(portrait, UV);','if (expression < 1.0) {']:
        assert shader.count(part)==earlier.count(part)==1
    assert shader[shader.index('if (wire)'):]==earlier[earlier.index('if (wire)'):]
    counts={'steps':0,'directed':0,'cross':0,'cancel':0,'superseded':0}
    touched=set()
    for name in ['change02','change03']:
        for row in lines(U/name/'body-switch.jsonl'):
            if 'cancel' in row:
                touched.add(row['cancel'])
                counts['cancel']+=1
            if 'old' not in row:continue
            left,right=row['old'],row['new']
            touched.update((left,right))
            if row.get('superseded'):
                touched.add(row['superseded'])
                counts['superseded']+=1
            assert row['ids']==[left]*8+[right] and len(row['rgb'])==3
            counts['steps']+=9
            counts['cross' if row['cross'] else 'directed']+=1
    assert counts==dict(steps=8154,directed=862,cross=44,cancel=113,superseded=78)
    assert not touched&special
    scope=read(U/'truepairs03/probe.json')['details']['truepairs']['scope']
    assert len(scope['new_pairs'])==14 and sum(r[2]for r in scope['new_pairs'])==5
    assert all('portrait:hiy_'+r[0] in special for r in scope['new_pairs'])
    return dict(current=current,earlier=['change02','change03'],coverage=counts,
        previous_ids=len(touched),special_cases=sorted(special),intersection=sorted(touched&special),
        changed_functions=sorted(changes),same_functions=sorted(set(methods)-changes),
        inputs={k:[a[k],b[k]]for k in allowed},expression_adjustments=scope['new_pairs'],
        scope='Only path classification and timing are inherited. The earlier bitmaps are historical, not final package frames.',
        evidence={tag:sha(U/tag/'result.json')for tag in ('change02','change03','expression03','arch01','symbols03','truepairs03','regions01',current)})
if __name__=='__main__':
    name=sys.argv[1]
    persist(name+'-switch-path',transition_proof(name))

