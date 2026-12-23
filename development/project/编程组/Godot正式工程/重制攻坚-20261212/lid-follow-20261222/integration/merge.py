"""Import additive edits anchored to rev12, preserving other owners' geometry."""
from copy import deepcopy
from collections import defaultdict
import re,struct,math
import inventory as b
M=b.M
R=M+'surface.gd'
def load_segment(branch,rev,name,sources,binary=False):
    rel='/'.join(['integration/paired' if branch=='paired' else branch,rev,name])
    f=(b.T if binary else b.P)/rel
    data=f.read_bytes()
    sources[rel]=b.sha(data)
    return data if binary else b.load(f)
def merge_inputs(out,sources,versions):
    state=defaultdict(list)
    cards=deepcopy(b.cards)
    buf=bytearray(out[M+'iris.bin'])
    refs={}
    allowed_files={p+'.gdshader' for programs in b.patterns.values() for p in programs}
    for branch,rev in versions.items():
        root=(b.HERE if branch=='paired' else b.P)/branch/rev
        def read(name,binary=False):
            return load_segment(branch,rev,name,sources,binary)
        if (root/'checks.json').exists():read('checks.json')
        allowed=dict(eyes=b.g2,details=b.g3,paired=b.g1)[branch]
        if (root/'patch.json').exists():
            patches=read('patch.json')
            if patches:
                raw=read('project/'+M+'iris.bin',True)
                b.verify_atlas(raw,{k:dict(iris_patch=v) for k,v in patches.items()})
                for key,proof in patches.items():
                    slot=b.active[key]
                    assert slot in allowed
                    card=cards[key]
                    old=card['iris_patch']
                    assert old|dict(digest=proof['digest'],offset=proof['offset'])==proof
                    at=old['offset']; src=proof['offset']
                    buf[at:at+old['bytes']]=raw[src:src+proof['bytes']]
                    old['digest']=proof['digest']
                    state[slot].append(('patch',key,old['digest']))
        if (root/'guides.json').exists():
            for key,values in read('guides.json').items():
                slot=b.active[key]
                assert slot in allowed or branch=='eyes' and 'paired' not in cards[key]
                assert key not in refs and len(values)==65*4*4*b.eyes(cards[key])
                assert all(type(x) in (int,float) and math.isfinite(x) for x in values)
                data=struct.pack('<%df'%len(values),*values)
                refs[key]=data
                state[slot].append(('curve',key,b.sha(data)))
        if (root/'edits.json').exists():
            written=defaultdict(list)
            for change in read('edits.json'):
                slots=set(change['slots'])
                assert slots and (slots<=allowed or branch=='eyes' and slots<=set(b.patterns))
                old,new=(change[k].encode() for k in ('before','after'))
                assert old and old!=new
                for name in change['files']:
                    assert name in allowed_files
                    file=M+name
                    own_anchor=b.F[file].count(old)==1 or any(part.count(old)==1 for part in written[file])
                    assert own_anchor and out[file].count(old)==1,(branch,rev,file,old[:160])
                    written[file].append(new)
                    out[file]=out[file].replace(old,new)
                    relevant={s for s in slots if name[:-9] in b.patterns[s]}
                    assert relevant,(name,slots)
                    for s in relevant:
                        state[s].append(('shader',file,b.sha(old),b.sha(new)))
    out[M+'iris.bin']=bytes(buf)
    assert b.verify_atlas(out[M+'iris.bin'],cards)==192
    return state,cards,refs
def apply(out,sources,versions):
    state,cards,refs=merge_inputs(out,sources,versions)
    if versions.get('paired','')>='r05':
        if versions['paired']>='r25':
            import aperture5 as aperture
            for src in ('aperture2.py','aperture3.py','aperture4.py','aperture5.py'):
                sources['integration/'+src]=b.sha((b.HERE/src).read_bytes())
        elif versions['paired']>='r17':
            import aperture4 as aperture
            for src in ('aperture2.py','aperture3.py','aperture4.py'):
                sources['integration/'+src]=b.sha((b.HERE/src).read_bytes())
        elif versions['paired']>='r16':
            import aperture3 as aperture
            for src in ('aperture2.py','aperture3.py'):
                sources['integration/'+src]=b.sha((b.HERE/src).read_bytes())
        elif versions['paired']>='r06':
            import aperture2 as aperture
            sources['integration/aperture2.py']=b.sha((b.HERE/'aperture2.py').read_bytes())
        else:
            import aperture
        aperture.cover(out,cards,state,refs)
        sources['integration/aperture.py']=b.sha((b.HERE/'aperture.py').read_bytes())
    if refs:
        guide=bytearray()
        for k,d in sorted(refs.items()):
            cards[k]['lf_guide']=dict(offset=len(guide),bytes=len(d),digest=b.sha(d))
            guide.extend(d)
        out[M+'folds.bin']=bytes(guide)
        source=(b.HERE/'folds.gd.inc').read_bytes()
        sources['integration/folds.gd.inc']=b.sha(source)
        before=b'func bind_art(card: Dictionary, art: Texture2D) -> void:'
        step=b'\t_mat.set_shader_parameter(&"cg_eye_count",eye_count)\n'
        assert out[R].count(before)==out[R].count(step)==1
        out[R]=out[R].replace(before,source+b'\n'+before).replace(step,step+b'\tif not _bind_folds(card,eye_count):\n\t\treturn\n')
    out[M+'index.json']=b.pack(b.index|dict(items={k:cards[k] for k in b.index['items']}))
    out[M+'lids.json']=b.pack({k:cards[k] for k in b.lids})
    for k,v in out.items():
        if k.endswith('.gdshader') and v!=b.F[k]:
            assert v.split(b'void vertex() {')[-1].split(b'}',1)[0]==b.F[k].split(b'void vertex() {')[-1].split(b'}',1)[0] or b'void vertex() {' not in v
            assert v.count(b'{')==v.count(b'}') and v.count(b'(')==v.count(b')')
    return {str(k):b.sha(b.pack(v)) for k,v in state.items()}
