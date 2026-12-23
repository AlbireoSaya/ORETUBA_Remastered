"""#63 preflight against r06. Keep r07dev intact. No production signing or build."""
import sys,json,re,difflib,collections
from pathlib import Path

exec_dir=Path(__file__).resolve().parent
sys.path.insert(0,str(exec_dir))
import build as b
from build import A,D,I,H,m,F,TRIAL,ISSUE,digest,content,FACE,SHADER,GUIDES,CHANGED,PRIOR
from verify_views05 import pin,requests,geometry
from assemble import parse_all
E=H/'renderer/eyes'
OUTPUT=D/'r07dev63'
SIGNATURES={
    FACE: ('wide67/face.gd','29b0a0690b672969396e93c0a1043474ff887e18afb82b31b571d337a824be6d'),
    SHADER: ('wide68/portrait.gdshader','002efdd9ce7bb8051586af121c36f6ae26aaa5496bb18ef752f8da6113e2fb4e'),
    GUIDES: ('wide52/joins.json','aa0dc5b54b257f5502f7987e17ec83c12f72438afb01640df762a0a572d59a94')
}


def changes(a,b):
    x=a.decode().splitlines()
    y=b.decode().splitlines()
    inserted=[]
    for op,i,j,k,l in difflib.SequenceMatcher(None,x,y,autojunk=False).get_opcodes():
        if op=='equal':continue
        assert op=='insert'
        inserted.append(y[k:l])
    return inserted


def options(block):
    result={}
    for line in block:
        if line.strip().startswith('elif '):
            # Four direct alternatives are expressed as parenthesized pairs.
            for term in line.split(' or '):
                ids=re.findall(r'"(portrait:[^"]+)"',term)
                assert len(ids)>=2 and '_closed == ' in term
                for source in ids[:-1]:
                    assert source not in result
                    result[source]=ids[-1]
        elif line.strip().startswith('#'):
            continue
        else:
            assert line.strip().startswith(('mark = Vector4(', 'socket = '))
    return result


def scope_check(scope,trial,inputs):
    assert set(scope['candidate'])==CHANGED and scope['formal']['inputs']==digest(inputs)
    for name,(src,h) in SIGNATURES.items():
        item=scope['candidate'][name]
        assert item['after']==scope['launch'][name]==h and item['source']=='renderer/eyes/'+src
        assert item['before']==trial['candidate'][name]['before']
    for field in ('preserved','projected','native_cut','registered_lens','affected','negative','profile_indices','formal'):
        assert scope[field]==trial[field],field


def stage():
    assert __debug__
    content(exec_dir/'build.py','46303025246fe51a709403e8e84b94c3710f28c235d5770a68f7d486b21882d2')
    base,inputs=b.frozen()
    prior=json.loads(content(D/'r07dev/report.json','1f9fc4eb17be1a38e72393138f770c72f17258e01b228892459f1da955ebea0a'))
    trial=json.loads(content(TRIAL,ISSUE))
    initial={name:content(D/'r07dev/project'/name,prior['members'][name]['candidate']) for name in CHANGED}
    raw={name:content(E/path,sha)for name,(path,sha)in SIGNATURES.items()}
    early={name:content(H/it['source'],it['after']) for name,it in trial['candidate'].items()}
    assert b.transform_shader(early[SHADER],5)==initial[SHADER]
    assert b.transform_face(early[FACE])==initial[FACE]
    assert raw[GUIDES]==initial[GUIDES]==early[GUIDES]
    delta={FACE:b.transform_face(raw[FACE]),SHADER:b.transform_shader(raw[SHADER],6),GUIDES:raw[GUIDES]}
    files=base|delta
    assert len(files)==42 and {k for k in files if files[k]!=base[k]}==CHANGED
    # The formal transform adds only the pre-existing native canvas map.
    # Only two new selection blocks are present in face.gd, guarded by
    # both current artwork and closed-eye donor. No new data field.
    added=changes(initial[FACE],delta[FACE])
    assert added==changes(early[FACE],raw[FACE]) and [len(x)for x in added]==[26,26]
    cheek,socket=map(options,added)
    assert all(cheek[k]==socket[k]for k in cheek.keys()&socket.keys())
    signed=json.loads(content(I/'identity/dependencies-r02.json',trial['formal']['signature']))
    roots=set(signed['roots'])
    assert len(roots)==1310 and sorted(roots&set(trial['affected']))==sorted(trial['formal']['applicable'])
    admissible=roots&set(trial['projected'])
    lids=json.loads(files['motion/faces/lids.json'])
    for owner,ref in (cheek|socket).items():
        assert lids[owner][0]==ref,(owner,ref)
        if owner in roots:
            assert owner in admissible and signed['links'][owner]['lids']==ref
    assert len(set(trial['affected'])&roots)==748 and len(admissible)==729
    stamp=b.guide_stats(base[GUIDES],delta[GUIDES],trial,roots)
    assert stamp==prior['guides']
    a=delta[SHADER].decode()
    d=delta[FACE].decode()
    for tag in ('uniform ','#include '):
        assert [l for l in a.splitlines()if l.startswith(tag)]==[l for l in base[SHADER].decode().splitlines()if l.startswith(tag)]
    assert a.split('void fragment()')[1]==base[SHADER].decode().split('void fragment()')[1]
    assert d.split('func _hold_eyes()',1)[1]==initial[FACE].decode().split('func _hold_eyes()',1)[1]
    assert d.count('_hold_eyes()')==5 and 'Companion.requires_lid(story_id)' in d and 'if _blink_eyes else 0.0' in d
    assert 'motion_keep_open' in a and '!motion_glasses || box.z<=0.0' in a
    assert b'donor != required' in files['motion/faces/speech.gd']
    assert a.count('story_read(source,')==6 and a.count('story_read(TEXTURE,UV)')==1
    assert 'story_read(source,ink_position/motion_size)' in a
    assert 'motion_eye(source,ink_position,original_ink,box,ink_iris,ink_flags,row)' in a
    assert 'story_read(source,vec2(pixel.x,sheet_y)/motion_size)' in a
    uv=files['motion/faces/eyes.gdshaderinc'].decode()
    assert uv.startswith('#ifndef WINGS_NATIVE_PORTRAIT') and uv.count('story_read(src,')==2
    assert a.index('#define WINGS_NATIVE_PORTRAIT')<a.index('#include "res://motion/faces/eyes.gdshaderinc"')
    assert all('motion_socket==%d.0'%n in a for n in range(14,27))
    assert all(s in a for s in ('motion_closed_map.yz','motion_cover_map.yz','motion_cheek','uv+native_uv/motion_closed_size'))
    assert not re.search(r'\bstory_read\(\s*motion_',a)
    ip,identity=pin('identity','r03')
    rp,resources=pin('resources','r02')
    assert ip==prior['identity'] and rp==prior['resources']
    content(I/'resources/r02/windows.json','050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e')
    pack=json.loads(content(I/'resources/r02/pack.json',trial['formal']['pack']))
    assert digest(resources['motion/resources/index.json'])==pack['index_sha256']
    people={}
    for name,data in identity.items():
        if '/profile-' in name:people.update(json.loads(data))
    assert all(people[k]['eligible'] for k in roots)
    uses=requests(files,people,json.loads(resources['motion/resources/index.json']))
    calls=uses.pop('binding_pairs')
    assert uses==prior['donor_checks'] and uses['requests']==1731 and uses['suppliers']==242
    for owner,ref in (cheek|socket).items():
        if owner in roots:
            assert 'lid' in calls[owner] and people[owner]['actor_id']==people[ref]['actor_id']
    result=geometry(identity,people,calls,files)
    assert result['source_requests']==prior['source_requests']==24715
    assert result['primary_views']==prior['primary_views']==2757
    assert not result['cropped_visible_eye_rects']
    parse_all(delta)
    report={'mode':'offline preflight only','base':PRIOR,'inputs':digest(inputs),'identity':ip,'resources':rp,
            'profiles':len(roots),'affected_registered':len(set(trial['affected'])&roots),'registered_lid':len(admissible),
            'changes':{k:{'baseline':digest(base[k]),'new':digest(v),'trial':SIGNATURES[k][1]}for k,v in sorted(delta.items())},
            'unchanged_count':39,'project_files':len(files),'requests':result['source_requests'],'primary_views':result['primary_views'],
            'aperture_reads':2,'native_reads':7,'guides':stamp,'donor_checks':uses,
            'cheek':{k:ref for k,ref in cheek.items() if k in roots},
            'socket':{k:ref for k,ref in socket.items() if k in roots},
            'selectors_unavailable':sorted(set(cheek|socket)-roots),
            'original_fallback_unchanged':True,'r07dev_previous':'1f9fc4eb17be1a38e72393138f770c72f17258e01b228892459f1da955ebea0a'}
    return base,delta,report


if __name__=='__main__':
    before,delta,report=stage()
    assert all((A/'project'/k).read_bytes()==v for k,v in before.items())
    assert digest((A/'inputs.json').read_bytes())==report['inputs']
    for key,v in delta.items():
        b.preserve(OUTPUT/'project'/key,v)
    assert {k.relative_to(OUTPUT/'project').as_posix() for k in (OUTPUT/'project').rglob('*')if k.is_file()}==CHANGED
    receipt=(json.dumps(report,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    b.preserve(OUTPUT/'report.json',receipt)
    print(digest(receipt),report['changes'])
    auth=E/'blinkwide63-scope.json'
    anchor='f691371b6938b002a87c3b5592e7ace3d7f4483e25d2a721c259ea13fb4cb80e'
    scope=json.loads(content(auth,anchor))
    scope_check(scope,json.loads(content(TRIAL,ISSUE)),(A/'inputs.json').read_bytes())
    roots=set(json.loads(content(I/'identity/dependencies-r02.json',scope['formal']['signature']))['roots'])
    roof=sorted(roots&set(scope['projected_roof_calibration']))
    assert scope['test_anchor']=='blinkwide63'
    assert set(roof)<=set(scope['formal']['applicable'])
    assert set(scope['launch'])==set(scope['preserved'])|CHANGED
    assert all(scope['launch'][name]==sha for name,sha in scope['preserved'].items())
    assert len(report['cheek'])==6 and len(report['socket'])==9
    audit={'preflight':digest(receipt),'scope':anchor,'check':digest(Path(__file__).read_bytes()),
           'roof':roof,'mode':'offline only','authorised':False}
    proof=(json.dumps(audit,sort_keys=True,indent=2)+'\n').encode()
    b.preserve(OUTPUT/'scope-check.json',proof)
    print('upstream measurement matched',anchor,digest(proof),len(roof))
