"""Offline faces overlay for blinkwide66, retaining the r06 installation."""
from pathlib import Path
from collections import Counter
import ast, json, re, sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import prepare64 as b
import prepare63 as prior
from build import A,D,H,I,S,U,FACE,SHADER,GUIDES,CHANGED,PRIOR,content,digest,frozen,preserve,transform_face,transform_shader,guide_stats
from verify_views05 import pin,requests,geometry
from assemble import parse_all

E=H/'renderer/eyes'
OUTPUT=D/'r07dev66'
SCOPE='b3eee0485a9ff88d4cfde8ba1fe0c7dc9cf789ba42d54ba23eff95775a014b00'
CHECK64='0efb1981e760d6560bfe3fbf70a85d67f19056f41da92cb6946cb7179c83682d'
EYES={
    FACE:('wide71/face.gd','e1a3f0b1186a399f43652b8860ec914346d0276e4cabf84a5660941681ed1005'),
    SHADER:('wide71/portrait.gdshader','5dace00f1c7f1a951e32e8b58e6974b5240bf2de30baf2218236959a4b31bc93'),
    GUIDES:prior.SIGNATURES[GUIDES],
}
CHECKER='01024dc46b3d37c82ce8b87b730483a32b060e2080f3e721388e0a8c760473b3'


def check_material(face,shader,old,up,scope,base):
    # The native pass only remaps reads against the main portrait. Auxiliary
    # textures already use their own exact crop or two-row coordinates.
    d=face.decode()
    s=shader.decode()
    h=old[FACE].decode()
    a=old[SHADER].decode()
    floor,selector=prior.changes(old[FACE],face)
    assert [floor,selector]==prior.changes(content(E/'wide69/face.gd',b.PEN64[FACE]),up[FACE])
    assert h.split('func _hold_eyes()',1)[1]==d.split('func _hold_eyes()',1)[1]
    assert d.split('func _bind_joins(',1)[0]==h.split('func _bind_joins(',1)[0]
    assert d.count('_bind_open_pen(')==2 and d.count('func _hold_eyes(')==1
    assert d.index('var cheek_floor := Vector4.ZERO')<d.index('set_shader_parameter(&"motion_cheek_floor",cheek_floor)')<d.index('_bind_open_pen(key,size)')
    assert d.count('set_shader_parameter(&"motion_cheek_floor"')==1
    assert d.index('if _pen_live:')<d.index('&"motion_pen_window",Vector2.ZERO')<d.index('&"motion_open_pen",null')<d.index('_paint = null')
    bind=d.split('func bind(node: CanvasItem,',1)[1]
    assert bind.index('clear()')<bind.index('_paint = ShaderMaterial.new()')<bind.index('_bind_story_eyes(facial,texture_size)')
    assert 'Companion.requires_lid(story_id)' in d and 'if _blink_eyes else 0.0' in d and d.count('_hold_eyes()')==5
    marks=ast.literal_eval(d.split('const OPEN_PEN_DATA := ',1)[1].split('\nvar _pen_live',1)[0])
    assert set(marks)==set(scope['registered_pen_keys'])
    assert marks==json.loads(content(E/'wide69/pen-evidence.json',scope['pen_data_sha']))['rows']
    cheeks={}
    for k,ref,xy in re.findall(r'key == "(portrait:[^"]+)" and _closed == "([^"]+)":\s+cheek_floor = Vector4\(([^)]+)\)','\n'.join(floor)):
        assert k not in cheeks
        cheeks[k]=[ref,list(map(float,xy.split(',')))]
    assert len(cheeks)==43 and cheeks==scope['cheek_contour']
    extra=prior.options(selector)
    assert set(extra)==set(scope['extra_curves'])
    assert sorted(z.strip() for z in selector if 'socket =' in z)==['socket = 27.0','socket = 28.0']
    assert s.split('void fragment()')[1]==a.split('void fragment()')[1]
    assert s.count('uniform vec4 motion_cheek_floor;')==1
    assert [line for line in s.splitlines()if line.startswith(('uniform ','#include '))and line!='uniform vec4 motion_cheek_floor;']==[line for line in a.splitlines()if line.startswith(('uniform ','#include '))]
    expected=['glint_stop=row<0.5 ? motion_cheek_floor.xy : motion_cheek_floor.zw','if (glint_stop.y>0.0)',
              'mask*=1.0-side_reach*smoothstep(end_ink,end_crease,pixel.y)','motion_socket==27.0','motion_socket==28.0',
              'motion_pen_window.y>0.0','pixel.x>=motion_pen_window.x && pixel.x<motion_pen_window.x+motion_pen_window.y',
              'texture(motion_open_pen,vec2(source_u,row))','range_pen.rga/range_pen.b','motion_keep_open']
    assert all(token in s for token in expected)
    assert s.index('motion_pen_window.y>0.0')<s.index('float source_u=')<s.index('texture(motion_open_pen,')
    assert not re.search(r'\bstory_read\(\s*motion_',s) and s.count('texture(motion_open_pen,')==1
    assert s.count('story_read(source,')==6 and s.count('story_read(TEXTURE,UV)')==1
    # Same number, order, source and arguments for every texture fetch.
    fetch=r'\b(?:texture|story_read)\([^\n]*?\)(?:\))?'
    assert re.findall(fetch,s)==re.findall(fetch,a)
    assert all(k in base['motion/actors.gd']for k in (b'Motion.story_context(owner)',b'context.is_empty() or not Art.available()',b'Poses.resolve(context,link.asset,Vector2i(source.get_size()))',b'data.get("face_only",false)'))
    assert 'if _closed.is_empty() and Companion.requires_lid(story_id):' in d
    assert 'if not _closed.is_empty() and (_fringe_status == "held" or _joins.is_empty()):' in d
    assert 'if _eyes != 2 or _closed.is_empty() or _fringe_status == "held" or not OPEN_PEN_DATA.has(key):' in d
    assert base['motion/faces/eyes.gdshaderinc'].count(b'story_read(src,')==2
    assert b'donor != required' in base['motion/faces/speech.gd']
    return marks,cheeks,extra


def positions(key,row,view,xy):
    """Check both registered cheeks and the projected width of their support."""
    pad=b.frame_rect(row)
    maximum=0.
    for side in (0,1):
        x,y=xy[side*2:side*2+2]
        if not y:
            assert not x
            continue
        eye=row['facial']['eyes'][side]
        assert eye['side']==side and eye['visible'] and eye['blink'] and not eye['closed']
        box=eye['rect']
        assert 0<(x-box[0])/box[2]<1 and -.38<(y-box[1])/box[3]<1.91
        radius=max(12,.316*box[3])
        for k,points in enumerate(((x-radius,x,x+radius),(y,))):
            dim=row['size'][k]
            lo,hi,span,shift=b.axis(dim,view,k)
            for value in points:
                assert lo<=value<hi and pad[k][0]<=value<pad[k][1],(key,k,value,lo,hi,pad)
                local=b.f(b.f(b.f(value/dim)*span)+shift)
                assert 0<=local<=1
                restored=b.f(b.f(b.f(local-shift)/span)*dim)
                maximum=max(maximum,abs(restored-value))
    assert maximum<.001
    return maximum


def special_cases(marks,active,people):
    cases={}
    for k in sorted(set(marks)&active):
        first,width=marks[k][3:5]
        eyes=people[k]['facial']['eyes']
        name=''
        if [first,width]==[299,189] and abs(eyes[1]['rect'][0]-418.5)<.05:name='high_right'
        if [first,width]==[265,211] and abs(eyes[0]['rect'][1]-213.85)<.05:name='tipped_pair'
        if width==198 and abs(eyes[0]['rect'][1]-215.3)<.05:name='raised_pair'
        if [first,width]==[508,36]:name='crease_d'
        if [first,width]==[1389,101]:name='crease_b'
        if [first,width]==[994,505]:name='crossed_crease'
        if name:cases.setdefault(name,[]).append(k)
    assert cases=={'high_right':['portrait:asu05g'],'tipped_pair':['portrait:kan01b'],
        'raised_pair':['portrait:kob03g','portrait:kob05g','portrait:kob07g','portrait:kob08g'],
        'crease_d':['portrait:asu07d','portrait:asu08d']}
    return cases

def prepare():
    assert __debug__ and D.resolve().drive.upper()=='X:'
    content(HERE/'prepare64.py',CHECKER)
    baseline,inputs=frozen()
    before=json.loads(content(D/'r07dev64/report.json',CHECK64))
    assert before['inputs']==digest(inputs) and before['baseline']==PRIOR
    scope=json.loads(content(E/'blinkwide66-scope.json',SCOPE))
    older=json.loads(content(E/'blinkwide63-scope.json','f691371b6938b002a87c3b5592e7ace3d7f4483e25d2a721c259ea13fb4cb80e'))
    assert scope['test_anchor']=='blinkwide66'
    for name in ('formal','projected','native_cut','registered_lens','affected','negative','profile_indices','preserved','projected_roof_calibration'):
        assert scope[name]==older[name]
    assert set(scope['candidate'])==CHANGED and set(scope['launch'])==CHANGED|set(scope['preserved'])
    assert scope['formal']['inputs']==digest(inputs)
    for k,h in scope['preserved'].items():
        content((S if k=='motion/faces/voice.gd' else U)/'project'/k,h)
        assert scope['launch'][k]==h
    up={}
    for k,(file,h) in EYES.items():
        info=scope['candidate'][k]
        assert info['source']=='renderer/eyes/'+file and info['after']==scope['launch'][k]==h
        up[k]=content(E/file,h)
        assert info['bytes']==len(up[k]) and info['before']==older['candidate'][k]['before']
    old64={k:content(D/'r07dev64/project'/k,before['members'][k])for k in (FACE,SHADER)}
    assert up[GUIDES]==content(D/'r07dev63/project'/GUIDES,before['members'][GUIDES])
    delta={FACE:transform_face(up[FACE]),SHADER:transform_shader(up[SHADER],6),GUIDES:up[GUIDES]}
    files=baseline|delta
    assert len(files)==42 and {k for k in files if files[k]!=baseline[k]}==CHANGED
    marks,cheeks,extra=check_material(delta[FACE],delta[SHADER],old64,up,scope,baseline)
    parse_all(delta)
    ip,identity=pin('identity','r03')
    rp,resources=pin('resources','r02')
    assert ip==before['identity'] and rp==before['resources']
    signed=json.loads(content(I/'identity/dependencies-r02.json',scope['formal']['signature']))
    roots=set(signed['roots'])
    active=set(scope['formal']['applicable'])
    assert len(roots)==1310 and active==roots&set(scope['affected']) and len(active)==748
    assert active.isdisjoint(scope['negative']) and len(set(scope['negative'])&roots)==22
    assert not set(extra)&roots
    stats=guide_stats(baseline[GUIDES],files[GUIDES],scope,roots)
    assert len(stats)==15 and len(roots&set(stats))==14
    pack=json.loads(content(I/'resources/r02/pack.json',scope['formal']['pack']))
    assert digest(resources['motion/resources/index.json'])==pack['index_sha256']
    index=json.loads(resources['motion/resources/index.json'])
    content(I/'resources/r02/windows.json','050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e')
    people={}
    for name,data in identity.items():
        if '/profile-' in name:people.update(json.loads(data))
    assert all(people[k]['eligible']for k in roots)
    donors=requests(files,people,index)
    required=donors.pop('binding_pairs')
    assert donors['requests']==1731 and donors['suppliers']==242 and donors['checks']=={'lid':754,'cover':152,'mouth':821,'crown':4}
    geometry_result=geometry(identity,people,required,files)
    assert (geometry_result['source_requests'],geometry_result['primary_views'],geometry_result['cropped_visible_eye_rects'])==(24715,2757,0)
    # Reuse the exact native pen proof. Its full table, physical material,
    # geometry, donor and lookup terms have been independently pinned above.
    assert set(before['bindings'])==set(marks)&roots and scope['pen_data_sha']==before['origin']['measurement']
    corners=special_cases(marks,active,people)
    pre=E/'wide69/pen-evidence.json'
    proof=json.loads(content(pre,scope['pen_data_sha']))
    info=json.loads(content(H/'inspection/eyes/optical-source63/pens.json',proof['sources']['pens']))
    runtime=info['baseline']['runtime']
    catalog={r['id']:r for r in json.loads(content(U.parent/'project/motion/catalog/index.json',runtime['motion/catalog/index.json']))['portraits']}
    profile={r['id']:r for r in json.loads(content(U/'project/motion/portraits/index.json',runtime['motion/portraits/index.json']))['portraits']}
    lid=json.loads(files['motion/faces/lids.json'])
    keyed=set(cheeks)&roots
    assert keyed<=active and keyed.isdisjoint(marks)
    for key in set(cheeks)|set(extra):
        ref=cheeks[key][0] if key in cheeks else extra[key]
        assert ref==lid[key][0]
        if key not in keyed:continue
        owner=people[key]
        assert 'lid' in required[key] and ref==signed['links'][key]['lids']
        assert owner['actor_id']==people[ref]['actor_id'] and owner['quality']=='registered'
        assert profile[key]['facial']['eyes']==owner['facial']['eyes']
        for item in (key,ref):
            o,t=people[item],catalog[item]
            assert (o.get('recipe_id') or o.get('sha256'))==(t.get('recipe_id') or t['sha256'])
            assert t['eligible'] and o['size']==t['size']
    primary=Counter()
    uses=Counter()
    errors=[]
    all_hits=0
    p_hits=Counter()
    details={}
    for name,payload in identity.items():
        if '/source-' not in name:continue
        source=json.loads(payload)
        refs=Counter(z[3]for sites in source['scenes'].values()for z in sites)
        for idx,view in enumerate(source['views']):
            if view[11]:continue
            key=view[0]
            if key in active:all_hits+=refs[idx]
            if key in marks:p_hits[key]+=refs[idx]
            if key not in keyed:continue
            primary[key]+=1
            uses[key]+=refs[idx]
            errors.append(positions(key,people[key],view,cheeks[key][1]))
    assert set(primary)==keyed and len(keyed)==17 and sum(primary.values())==26 and sum(uses.values())==367
    assert all_hits==14906 and sum(p_hits.values())==before['requests']
    for key in sorted(keyed):
        details[key]={'raw':cheeks[key],'views':primary[key],'requests':uses[key],
            'identity':people[key].get('recipe_id') or people[key]['sha256'],'sources':sorted(required[key])}
    rows=sum(1 for k in keyed for j in (1,3)if cheeks[k][1][j])
    assert rows==18 and sum('cover' in required[k]for k in keyed)==3
    report={
        'mode':'offline, isolated, not sealed or tested in the engine','baseline':PRIOR,
        'inputs_before':digest(inputs),'scope':SCOPE,'prior_pen_receipt':CHECK64,'identity':ip,'resources':rp,
        'check':digest(Path(__file__).read_bytes()),
        'members':{k:{'before':digest(baseline[k]),'trial':digest(up[k]),'new':digest(v)}for k,v in sorted(delta.items())},
        'project':len(files),'unchanged':len(files)-len(delta),'donors':donors,
        'complete_views':geometry_result['primary_views'],'complete_requests':geometry_result['source_requests'],
        'affected_registered':len(active),'affected_registered_uses':all_hits,'untouched_controls':len(scope['negative']),
        'guides_registered':len(roots&set(stats)),'bindings_unchanged_from_pen64':True,
        'pen_count':len(before['bindings']),'pen_views':before['views'],'pen_calls':sum(p_hits.values()),
        'pen_texture_bytes_peak':before['max_live_bytes_per_material'],'corner_selectors':corners,
        'cheek_count':len(keyed),'cheek_rows':rows,'cheek_views':sum(primary.values()),'cheek_calls':sum(uses.values()),
        'cheek_positions_error_px':max(errors),'cheek_bindings':details,
        'new_unavailable_sockets':sorted(extra),'negative_checks':'existing same-scope controls, material reset, required donor guards and accepted identities only'}
    return files,report


if __name__=='__main__':
    files,report=prepare()
    for k in (FACE,SHADER):preserve(OUTPUT/'project'/k,files[k])
    assert files[GUIDES]==(D/'r07dev63/project'/GUIDES).read_bytes()
    assert {p.relative_to(OUTPUT/'project').as_posix()for p in (OUTPUT/'project').rglob('*')if p.is_file()}=={FACE,SHADER}
    data=(json.dumps(report,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    preserve(OUTPUT/'report.json',data)
    print('offline receipt',digest(data))
    print({k:v for k,v in report.items()if k not in ('cheek_bindings','corner_selectors')})
