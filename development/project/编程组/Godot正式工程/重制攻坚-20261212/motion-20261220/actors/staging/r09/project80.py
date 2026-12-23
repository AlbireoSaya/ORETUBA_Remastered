"""Byte-exact #80 projection. Operates on two unsigned files under I/actors only."""
from collections import Counter
import re,json,sys
import domain
import inspect_sources as g
from inspect_sources import p,r8,s,parse_all
from build import FACE,SHADER,GUIDES,digest,content,preserve

PATCH='232682b37c230fd248b7f2b51eba0eab05bc646d69144ac8fb6e22b0619319c0'
NOTE='3364f2bb6fe7227aab569ec001004a84a866af8473c104531691c167cf648292'
BUILDER='392be61c9f918dcc3f6f36951f0c10e77030edb9ede9ba80725bc39e3baafd38'
SCOPE='fc697fa7f0c25e773678cfcdda43228b26b32c01c6e33508c3061ab994b9e83a'
BASE={FACE:r8.FINAL, SHADER:'99427e0b5604233ffc950e71f9ba7ec7795035da5973b74a88997fae4f3b4b11'}
RESULT={FACE:'4f9b7f1b8b689ee71c51e99cfb9555e97bad1ac890e18aba1c34a50ca4f8486c',
        SHADER:'29dd6c1c82bed9c835dd864d44225fcdd207b6c5986988bb6a24471f1858606d'}
TARGET=g.OUT/'project'
SOURCE=p.EYES/'wide85'
FLOOR=domain.keys('extra_pre_eri02 extra_pre_eri03 extra_pre_hiy03')
NARROW='portrait:min01e'
PAIR={33:'portrait:kob03h',34:'portrait:kob07h',35:'portrait:kob03b'}
VEC=lambda x:','.join(f'{pt:.2f}'for pt in x)


def replay(before,ops,reverse=False):
    out=dict(before)
    assert len(ops)==8 and [o['source']for o in ops]==[FACE]*4+[SHADER]*4
    for op in (reversed(ops) if reverse else ops):
        assert set(op)=={'source','needle','insert','count'} and op['count']==1
        needle,val=op['needle'].encode(),op['insert'].encode()
        if reverse:needle,val=val,needle
        name=op['source']
        assert needle and val and out[name].count(needle)==1
        out[name]=out[name].replace(needle,val,1)
    return out


def literal_review(spec,doc):
    # Construct the allowlisted insertions independently from the registration
    # set. No trial-only key, reordered old branch or new binding is permitted.
    ids=set(doc['rows'])
    assert set(spec['formal'])==ids and len(spec['formal'])==len(ids)==74
    sockets={k:38 for k in ids-FLOOR-{NARROW}}
    sockets.update({k:n for n,k in PAIR.items()})
    assert spec['formal_sockets']==sockets and Counter(sockets.values())=={38:67,33:1,34:1,35:1}
    op=spec['formal_operations']
    marks=[];codes=[];floors=[];stops=[];selection=['\tvec4 active_glint=motion_cheek;\n']
    for key,group in spec['pairs'].items():
        if key not in ids:continue
        registered=doc['rows'][key]
        assert group.keys()==registered['registration'].keys()
        assert registered['old_socket']==(4 if key==NARROW else 0)
        condition=f'\telif key == "{key}" and _closed == "{registered["donor"]}":\n\t\t'
        if key in sockets:codes.append(condition+f'socket = {sockets[key]}.0\n')
        for side,cell in group.items():
            old=registered['registration'][side]
            assert (int(side),old['row'])==(cell['side'],.25+.5*cell['row'])
            assert registered['pair']==[cell['donor'],*cell['map']]
            assert old['autofit']==cell['guard'] and old['handoff']==cell['roles']
            assert cell['observed']==[old['original_xy'],old['additional_xy']]
            assert not cell['raw']['tear']
            values=cell['mark']
            x,y,a,b=values
            original=old['projected_source']
            center=original['additional']+original['original']
            assert y<b and max(abs(u-v)for u,v in zip(center,values,strict=True))<.0056,(key,values,center)
            assert (cell['mode']=='original_below_ink')==(key in FLOOR)
            if key in FLOOR:
                assert not registered['old_mark']
                if int(side)==0:
                    assert registered['old_floor']==[0,0,246.99,122.67]
                    stops.append('\t\tcheek_floor = Vector4('+VEC([x,y,*registered['old_floor'][2:]])+')\n')
                else:
                    assert registered['old_floor']is None
                    floors.append(condition+'cheek_floor = Vector4('+VEC([0,0,x,y])+')\n')
            elif side=='1' and key in domain.BOTH:
                selection.append('\tif (motion_socket=='+str(sockets[key])+'.0 && row>0.5) { active_glint=vec4('+VEC(values)+'); }\n')
            else:
                assert registered['old_mark']is None
                marks.append(condition+'mark = Vector4('+VEC(values)+')\n')
    assert list(map(len,[stops,marks,codes,floors,selection]))==[1,69,70,2,4]
    assert op[0]['needle']=='\t\tcheek_floor = Vector4(0.00,0.00,246.99,122.67)\n'and op[0]['insert']==stops[0]
    for i,lines in enumerate([marks,codes,floors,selection],1):
        assert op[i]['insert']==''.join(lines)+op[i]['needle'],i
    assert op[4]['needle'].encode()==g.APERTURE
    assert op[5]['insert'].endswith(op[5]['needle'])
    assert 'bool paired_pin=(motion_socket==33.0 || motion_socket==34.0) && mark.x>350.0;'in op[5]['insert']
    assert 'bool ink_strip=paired_pin || motion_socket==35.0 || motion_socket==38.0;'in op[5]['insert']
    assert 'bool narrow_pin=motion_socket==4.0 && abs(mark.x-510.12)<0.04 && abs(mark.y-381.81)<0.04;'in op[5]['insert']
    for o in op[6:]:
        assert 'cheek_register('in o['needle'] and o['insert']==o['needle'].replace(',motion_cheek);',',active_glint);')
    actors=''.join(o['insert']for o in op[:4])
    assert set(re.findall(r'"(portrait:\w+)"',actors))<=ids|{v['donor']for v in doc['rows'].values()}
    assert not any(k+'"' in actors for k in domain.EXCLUDE)


def projection(current):
    actors,previous,roots,people,views,sites,active=current
    doc=domain.calc(current)
    assert p.encode(doc)==content(g.OUT/'domain.json',SCOPE)
    spec=json.loads(content(SOURCE/'formal-patch.json',PATCH))
    note=json.loads(content(SOURCE/'preflight.json',NOTE))
    assert digest(content(p.EYES/'r80_region01.py',BUILDER))==note['builder']
    assert spec['trial']==note['source_sha256']
    assert spec['basis']==note['source_evidence'] and spec['basis']['full-78-proof.jsonl']==domain.PROOF
    assert set(note['formal_intersections']['formal_root'])==set(doc['rows'])
    assert set(note['formal_cumulative'])==set(doc['rows'])|set(json.loads(content(s.OUTPUT/'uses.json',domain.PRIOR)))
    assert not domain.EXCLUDE.intersection(spec['formal'])
    # First authenticate both trial outputs from their own, different source.
    # Only the formal operations are replayed against the story baselines.
    trial_in={name:content(p.EYES/sub/name.rsplit('/',1)[1],spec['prior'][name])for name,sub in ((FACE,'wide83'),(SHADER,'wide81'))}
    trial_out={name:content(SOURCE/name.rsplit('/',1)[1],spec['trial'][name])for name in (FACE,SHADER)}
    assert digest(actors[GUIDES])==spec['trial'][GUIDES]==spec['prior'][GUIDES]
    assert replay(trial_in,spec['operations'])==trial_out
    assert replay(trial_out,spec['operations'],True)==trial_in
    literal_review(spec,doc)
    old={FACE:previous,SHADER:actors[SHADER]}
    assert {k:digest(v)for k,v in old.items()}==BASE
    newer=replay(old,spec['formal_operations'])
    assert {k:digest(v)for k,v in newer.items()}==RESULT
    assert replay(newer,spec['formal_operations'],True)==old
    assert len(actors)==42 and {key for key in actors if actors[key]!=newer.get(key,actors[key])}==set(RESULT)
    assert s.opened(newer[FACE])==s.opened(previous)
    for token in [b'gallery_fan',b'pre_limit',b'motion_socket==36.',b'motion_socket==37.']:
        assert token not in newer[SHADER]
    for n in (29,30,31,32,36,37):
        assert f'motion_socket=={n}.0'.encode()not in newer[SHADER]
        assert f'socket = {n}.0'.encode()not in newer[FACE]
    for key in newer:
        for needle in [b'uniform ',b'texture(',b'textureLod(',b'texelFetch(',b'#include ',b'set_shader_parameter(',b'IO.',b'speech',b'Speech']:
            assert [ln for ln in old[key].splitlines()if needle in ln]==[ln for ln in newer[key].splitlines()if needle in ln],(key,needle)
    return newer,spec,doc


def main():
    assert sys.argv[1:]in ([],['--write'])
    new,spec,doc=projection(g.base())
    parse_all(new)
    for name,value in new.items():
        if sys.argv[1:]:preserve(TARGET/name,value)
        assert value==content(TARGET/name,RESULT[name])
        print(name,len(value),digest(value))


if __name__=='__main__':
    main()
