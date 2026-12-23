"""In-memory qualification of the released source coordinate projection."""
from pathlib import Path
from collections import Counter,defaultdict
import ast, json, re, sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import prepare68 as d
import prepare66 as c
import prepare64 as b
import prepare63 as prior
from build import A,D,I,H,U,FACE,SHADER,GUIDES,CHANGED,PRIOR,content,digest,preserve,transform_face,transform_shader,frozen
from verify_views05 import pin,requests
from assemble import parse_all
E=H/'renderer/eyes'
BASE68='c780170fdbeb513ca13aabd43d8a090573d299bcf2e562d54aac01bbe396e408'
TARGETS={'portrait:'+k for k in ('kan01b','hiy_c11l','hiy_c05x','hiy_c08x')}


def load_plate(scope):
    assert set(scope['candidate'])==CHANGED
    original={}
    for k,item in scope['candidate'].items():
        assert scope['launch'][k]==item['after']
        path=H/item['source']
        assert path.resolve().is_relative_to(E.resolve()) and path.name==Path(k).name
        original[k]=content(path,item['after'])
        assert len(original[k])==item['bytes']
    return original


def qualify(raw,scope,base68,scene):
    mapped={FACE:transform_face(raw[FACE]),SHADER:transform_shader(raw[SHADER],6),GUIDES:raw[GUIDES]}
    assert mapped[GUIDES]==base68[GUIDES]
    paint=mapped[FACE].decode(); s=mapped[SHADER].decode()
    face=base68[FACE].decode(); before=base68[SHADER].decode()
    assert paint.split('func _bind_joins(',1)[0]==face.split('func _bind_joins(',1)[0]
    assert paint.split('func _hold_eyes()',1)[1]==face.split('func _hold_eyes()',1)[1]
    assert paint.count('_bind_open_pen(')==2 and paint.count('_hold_eyes()')==5
    assert paint.index('if _pen_live:')<paint.index('&"motion_pen_window",Vector2.ZERO')<paint.index('&"motion_open_pen",null')<paint.index('_paint = null')
    marks=ast.literal_eval(paint.split('const OPEN_PEN_DATA := ',1)[1].split('\nvar _pen_live',1)[0])
    assert marks==json.loads(content(E/'wide69/pen-evidence.json',scope['pen_data_sha']))['rows']
    assert set(scope['registered_pen_keys'])==set(marks)
    assert s.split('void fragment()')[1]==before.split('void fragment()')[1]
    assert [z for z in s.splitlines()if z.startswith(('uniform ','#include '))]==[z for z in before.splitlines()if z.startswith(('uniform ','#include '))]
    pattern=r'\b(?:texture|story_read)\([^\n]*?\)(?:\))?'
    assert re.findall(pattern,s)==re.findall(pattern,before)
    assert not re.search(r'\bstory_read\(\s*motion_',s) and s.count('story_read(source,')==6
    assert all(q in s for q in ('motion_closed_map.yz','motion_cover_map.yz','uv+native_uv/motion_closed_size',
        'motion_eye(source,ink_position,original_ink,box,ink_iris,ink_flags,row)',
        'story_read(source,vec2(pixel.x,stroke_y)/motion_size)','story_read(source,ink_position/motion_size)',
        'motion_pen_window.y>0.0','range_pen.rga/range_pen.b','pixel.x<motion_pen_window.x+motion_pen_window.y',
        'part*margin*drawn_rim*support_gate*smoothstep(0.0,0.27,1.0-under)',
        'move=mix(move,single_front,smoothstep(0.399,0.445,b))',
        'if (abs(mapped-pixel.y)>0.004 && (iris_open<1.0 || (b<0.445 && pixel.y<top+1.35)))',
        'bool tipped_pair=motion_pen_window.x==265.0 && motion_pen_window.y==211.0 && abs(motion_eye0.y-213.85)<0.05;',
        'bool hiy_long=motion_socket==25.0;',
        'bool front_c05=hiy_long && abs(motion_eye0.w-141.52)<0.08;',
        'bool front_c08=hiy_long && abs(motion_eye0.w-130.52)<0.08;',
        'bool front_c11=motion_socket==24.0 && abs(motion_eye0.w-81.18)<0.08;'))
    assert list(k for k,v in marks.items()if v[3:5]==[265,211])==['portrait:kan01b']
    if scene==73:
        changes=prior.changes(base68[FACE],mapped[FACE])
        assert len(changes)==1 and len(changes[0])==6
        assert prior.changes(content(E/'wide73/face.gd',d.EYES[FACE][1]),raw[FACE])==changes
        values=re.findall(r'elif key == "portrait:([^"]+)" and _closed == "([^"]+)":\s+mark = Vector4\(([^)]+)\)','\n'.join(changes[0]))
        assert {k:list(map(float,vec.split(',')))for k,ref,vec in values}==scope['recovered_hiy_cheeks']
        assert all(ref=='portrait:hiy_c02'+k[-1]for k,ref,_ in values)
    parse_all(mapped)
    return mapped,marks


def affected(files,scope,people,identity,roots,marks,supplies,proof):
    cat=json.loads(identity['motion/identity/index.json'])
    all_views=defaultdict(list)
    counts=Counter()
    requests_by_key=defaultdict(list)
    k='portrait:kan01b'
    for name,payload in sorted(identity.items()):
        if '/source-' not in name:continue
        q=json.loads(payload)
        for idx,v in enumerate(q['views']):
            if not v[11]:all_views[v[0]].append((name,idx,v))
        for scene,sites in q['scenes'].items():
            for site,use,role,idx in sites:
                v=q['views'][idx]
                if not v[11]:counts[v[0]]+=1
                if v[0]in TARGETS:
                    requests_by_key[v[0]].append([name,scene,site,use,role,idx])
    for registered in (roots,set(all_views),set(people),set(cat['art'].values()),set(requests_by_key)):
        assert TARGETS&registered=={k}
    assert not TARGETS&(set(cat['aliases'])|set(cat['aliases'].values())|set(supplies['regions']))
    assert len(scope['formal']['applicable'])==proof['formal_active']==748
    assert sum(counts[t]for t in scope['formal']['applicable'])==proof['formal_requests']==14906
    assert sum(counts[t]for t in marks)==proof['pen_calls']==346
    assert {t for t in marks if t in roots}==set(marks)&set(people)
    assert len(set(marks)&roots)==proof['pen_count']==31
    scenes=Counter(r[1]for r in requests_by_key[k])
    assert scenes=={'s03c_11c.tob':10,'s03c_12c.tob':1,'s03c_14a.tob':2}
    assert all(name.endswith('source-OTR.json')and role=='character_image'for name,_,_,_,role,_ in requests_by_key[k])
    assert len(all_views[k])==2 and {v[10]for _,_,v in all_views[k]}=={'dispatch','member'}
    src=people[k]
    assert src['size']==[696,1032] and src['eligible'] and src['quality']=='registered'
    assert [key for key,ref in cat['art'].items()if ref==k]==['res://media/76/'+src['sha256']+'.png']
    assert marks[k][:5]==['portrait:kan01e',696,1032,265,211]
    assert all(abs(val-213.85)<.05 for val in [src['facial']['eyes'][0]['rect'][1]])
    assert json.loads(files['motion/faces/lids.json'])[k][:4]==['portrait:kan01e',1.,0.,0.]
    windows=json.loads(content(I/'resources/r02/windows.json','050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e'))
    rects=[(donor,kind,rect)for donor,rows in windows.items()for owner,kind,rect in rows if owner in TARGETS]
    assert rects==[('portrait:kan01e','lid',[234,169,512,302])]
    assert 'portrait:kan01i' not in marks
    assert json.loads(files['motion/faces/lids.json'])['portrait:kan01i'][:4]==['portrait:kan01e',1.,0.,0.]
    drawing=b.frame_rect(src)
    assert drawing[0][0]<275.6<335.8<drawing[0][1]
    assert drawing[1][0]<216.0<270.8<drawing[1][1]
    columns=[]
    for side,row in enumerate(marks[k][5]):
        for x,upper,lower,weight,hold in zip(*[row[i::5] for i in range(5)],strict=True):
            assert 0<weight<=255
            columns.append((side,x,upper*.1,lower*.1,hold))
    errors=[]
    for name,idx,v in all_views[k]:
        assert v[2]==[1943,2881] and v[3]==[67/24,67/24,0,0] and v[6]=='direct'
        assert v[4:6]==[[348,516],[211,84]]
        errors.extend(b.projected(v,marks[k],src,columns))
    alias=list(all_views[k][0][2])
    alias[2:4]=[src['size'],[1.,1.,0.,0.]]
    alias[6:9]=['direct',src['size'],[0,0,*src['size']]]
    errors.extend(b.projected(alias,marks[k],src,columns))
    assert all(people[t]['facial']['eyes'][0]['rect'][3]==79.18 for t in ('portrait:hiy_c10l','portrait:hiy_c25l'))
    return {'uses':dict(scenes),'requests':requests_by_key[k],'columns':len(columns),'max_error_px':max(errors),
        'registry':sorted(TARGETS&roots),'never_resolved':sorted(TARGETS-roots),'supplier':rects,'native':src['size'],
        'legacy':src['sha256'],'face_window':drawing,'registered_view':all_views[k][0][2][2:6],'composition':'direct',
        'shared_lid_unaffected':['portrait:hiy_c10l','portrait:hiy_c25l']}

def verify(tag,scope_hash,extra_hash):
    assert __debug__ and D.resolve().drive.upper()=='X:'
    baseline,inputs=frozen()
    previous=json.loads(content(D/'r07dev68/report.json',BASE68))
    assert previous['inputs_before']==digest(inputs) and previous['baseline']==PRIOR
    overlay={k:content(D/('r07dev63' if k==GUIDES else 'r07dev68')/'project'/k,m['new'])for k,m in previous['members'].items()}
    old=json.loads(content(E/'blinkwide68-scope.json',d.SCOPE))
    scope=json.loads(content(E/('blinkwide%d-scope.json'%tag),scope_hash))
    assert scope['test_anchor']=='blinkwide%d'%tag
    for n in set(old)-{'candidate','launch','test_anchor'}:assert scope[n]==old[n],n
    for k,h in scope['launch'].items():
        if k not in CHANGED:assert h==old['launch'][k]
    assert all(scope['candidate'][k]['before']==old['candidate'][k]['before']for k in CHANGED)
    raw=load_plate(scope)
    extra=json.loads(content((H/scope['candidate'][SHADER]['source']).with_name('extra.json'),extra_hash))
    mapped,marks=qualify(raw,scope,overlay,tag)
    files=baseline|mapped
    assert len(files)==42 and {k for k,v in files.items() if v!=baseline[k]}==CHANGED
    ip,identity=pin('identity','r03')
    rp,resources=pin('resources','r02')
    assert (ip,rp)==(previous['identity'],previous['resources'])
    people={}
    for n,v in identity.items():
        if '/profile-' in n:people.update(json.loads(v))
    signed=json.loads(content(I/'identity/dependencies-r02.json',scope['formal']['signature']))
    roots=set(signed['roots'])
    supplies=json.loads(resources['motion/resources/index.json'])
    data=affected(files,scope,people,identity,roots,marks,supplies,previous)
    valid=requests(files,people,supplies)
    assert valid.pop('binding_pairs')['portrait:kan01b']=={'lid'}
    assert valid==previous['donors']
    assert len(roots)==1310
    assert not {'portrait:'+n for n in scope['recovered_hiy_cheeks']}&roots
    assert not {'portrait:hiy_c01l','portrait:hiy_c08l','portrait:hiy_c11l','portrait:hiy_c01x',
                'portrait:hiy_c05x','portrait:hiy_c07x','portrait:hiy_c08x'}&roots
    return files,{'mode':'isolated projection, no release or in-game verdict',
        'tag':tag,'source':scope_hash,'prior':BASE68,'baseline':PRIOR,'inputs_before':digest(inputs),
        'selection_sha':extra_hash,'selected_registered':sorted(set(extra)&roots),'identity':ip,'resources':rp,
        'donors':valid,'formal_active':previous['formal_active'],'formal_requests':previous['formal_requests'],
        'project':len(files),'unchanged':39,'remaining_cases':data,
        'members':{k:{'before':digest(baseline[k]),'trial':digest(raw[k]),'new':digest(mapped[k])}for k in sorted(mapped)}}


SIGNED72='ddea9385d5b3a9901b044e32156ee7041d85472b6608cf0923e0d4be560f682a'
MARKS72='f6a0ebdc4fe02cf8985a363d82478c8ddfa96ed899bc5209bdce5be8c04bb52f'
SIGNED73='c4aec4ba11217030f97b0d35ea6978813b19c14f44097e84a718e5417f412619'
BRANCHES='7fca7c73fd462b33ac51c23a2cc75147c647d87c1b8061eb7c45efd595ad1f4a'
OUTPUT=D/'r07dev73'


def prepare():
    old=json.loads(content(E/'blinkwide72-scope.json',SIGNED72))
    new=json.loads(content(E/'blinkwide73-scope.json',SIGNED73))
    assert {k for k in set(old)|set(new) if old.get(k)!=new.get(k)}=={'test_anchor','candidate','launch'}
    left,right=load_plate(old),load_plate(new)
    assert digest(left[SHADER])=='81a20b663aab3a21d2d6a1f9726755c370228a48ed24e8a556dcbe80fbe03f48'
    assert left[FACE]==right[FACE] and left[GUIDES]==right[GUIDES]
    assert {k:digest(v)for k,v in right.items()}=={
        FACE:'20f9b6812729aee52c13a296ebe1ae4761506cc0cbb47e8efc616a5a5d81fe4b',
        SHADER:'3401d50136ed40e9d5525f2981f4f3446690442c74527576b9b4554a14de3377',
        GUIDES:'aa0dc5b54b257f5502f7987e17ec83c12f72438afb01640df762a0a572d59a94'}
    evidence=json.loads(content(E/'blinkwide73-branches.json',BRANCHES))
    assert evidence['scope']==SIGNED73 and evidence['candidate']==new['candidate']
    outcome=evidence['exact_deltas']['73']
    assert set(evidence['static_boundary'])==set(outcome['changed'])==TARGETS
    assert 'portrait:kan01i' in outcome['unaltered']
    assert sum(map(len,outcome['changed'].values()))==outcome['total']-outcome['exact']
    files,r=verify(73,SIGNED73,MARKS72)
    assert r['selected_registered']==['portrait:kan01b','portrait:kan01i']
    assert r['remaining_cases']['max_error_px']<.00004
    assert r['remaining_cases']['columns']==139
    s=files[SHADER].decode()
    assert all(token in s for token in (
        'if (tipped_pair && row<0.5)', 'if (tipped_pair && b<0.445)',
        'float duration_k=270.8-1.71*max(0.0,pixel.x-289.0);',
        'float knose=221.25+1.628*kx+0.125*kx*kx+0.57*inner_bend*inner_bend;',
        'float near_k=smoothstep(315.6,322.45,pixel.x)*(1.0-smoothstep(333.0,335.8,pixel.x));',
        'live_iris=max(live_iris,smoothstep(315.6,322.45,pixel.x)*smoothstep(0.014,0.066,b));',
        'extent=max(extent,near_k*smoothstep(0.014,0.066,b));',
        'if (abs(mark.x-1451.65)<0.035 && abs(mark.y-391.83)<0.035)'))
    assert 'float arc_stop=' not in s
    assert s.count('smoothstep(315.6,322.45,pixel.x)')==2
    for line in ('live_iris=max(live_iris,smoothstep(315.6','float near_k=smoothstep(315.6'):
        prefix=s.partition(line)[0].rsplit('if (tipped_pair) {',1)[1]
        assert 'if (row<0.5) {' in prefix and prefix.count('{')-prefix.count('}')==1
    assert files[FACE].count(b'1451.65,391.83')==1
    # The upper stroke and lower endpoint use the same canvas as KAN01E.
    # The extra 7.1 pixels below the first edge still fall inside this region.
    _,_,(x0,y0,x1,y1)=r['remaining_cases']['supplier'][0]
    floor=[270.8-1.71*max(0,x/10-289.) for x in range(2756,2991)]
    upper=[221.25+1.628*(x/10-325.5)+.125*(x/10-325.5)**2+.57*max(0,x/10-329.5)**2 for x in range(3210,3333)]
    assert x0<275.6<315.6<322.45<333.0<335.8<x1 and y0<min(upper)<=max(upper)+7.1<y1 and y0<min(floor)<=max(floor)<y1
    r['trial_branches']=BRANCHES
    r['trial_changed_frames']=outcome['changed']['portrait:kan01b']
    r['change_since_72']={'scope':SIGNED72,'shader':digest(left[SHADER]),'changed':[SHADER],
        'range_x':[315.6,322.45,333.0,335.8],'opening':[.014,.066],
        'target':'portrait:kan01b','shared_donor_control':'portrait:kan01i',
        'lower_y':[min(floor),max(floor)],'upper_y_including_edge':[min(upper),max(upper)+7.1],
        'guide_from':'r07dev63','scope_of_check':'source geometry and permissions only'}
    r['check']=digest(Path(__file__).read_bytes())
    # Reproduction also works after a later activation using the immutable r06 archive.
    active=json.loads(content(A/'seals/r06.json',PRIOR))
    assert len(active['files'])==42
    if not (A/'seals/r07.json').exists():
        assert digest((A/'inputs.json').read_bytes())==r['inputs_before']
        for name,record in active['files'].items():content(A/'project'/name,record['sha256'])
    r['source_preview']=digest(plan(files,new))
    return files,r


def plan(files,scope):
    # Only prepare a manifest in memory. No dependency on the mutable trial checkout.
    import assemble as m
    _,old=frozen()
    previous=json.loads(old)
    m.files.clear()
    m.sources.clear()
    m.files.update(files)
    m.sources.update(previous['sources'])
    for key,entry in scope['candidate'].items():
        obsolete=(U/'project'/key).relative_to(m.ROOT).as_posix()
        assert m.sources.pop(obsolete)==entry['before']
        path=H/entry['source']
        m.sources[path.relative_to(m.ROOT).as_posix()]=digest(content(path,entry['after']))
    for tag,sha in [('scope',SIGNED73),('branches',BRANCHES)]:
        path=E/('blinkwide73-'+tag+'.json')
        m.sources[path.relative_to(m.ROOT).as_posix()]=digest(content(path,sha))
    doc=m.manifest()
    check=json.loads(doc)
    assert len(check['project'])==42
    assert {n for n,sha in check['project'].items() if sha!=previous['project'][n]}==CHANGED
    assert not any((U/'project'/k).relative_to(m.ROOT).as_posix()in check['sources']for k in CHANGED)
    return doc


if __name__=='__main__':
    files,report=prepare()
    for name in (FACE,SHADER):preserve(OUTPUT/'project'/name,files[name])
    assert content(D/'r07dev63/project'/GUIDES,report['members'][GUIDES]['new'])==files[GUIDES]
    assert {p.relative_to(OUTPUT/'project').as_posix()for p in (OUTPUT/'project').rglob('*')if p.is_file()}=={FACE,SHADER}
    receipt=(json.dumps(report,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    preserve(OUTPUT/'report.json',receipt)
    print(json.dumps({'report':digest(receipt),'members':report['members'],'counts':report['donors'],'cases':report['remaining_cases']['uses'],'max_error':report['remaining_cases']['max_error_px']}))
