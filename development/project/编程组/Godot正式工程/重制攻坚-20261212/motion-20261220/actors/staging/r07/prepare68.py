"""Verify the isolated #68 formal eye pass and re-read the original trial points."""
from collections import Counter,defaultdict
from pathlib import Path
import sys,re,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import prepare66 as c
import prepare64 as b
import prepare63 as prior
from build import A,D,I,H,FACE,SHADER,GUIDES,CHANGED,PRIOR,digest,content,preserve,transform_face,transform_shader
from verify_views05 import pin
from assemble import parse_all

E=H/'renderer/eyes'
FOLDER=E/'wide73'
OUT=D/'r07dev68'
BASE66='dfa9a094a164ec0ce887de9599428cff96f6fe92735270a7533e4275815a3517'
SCOPE='fc9fb4a878610267379b9360f86f449ae4ab5ef4bfd9c06e0535db8152795b11'
SELECTION='d60eae9eefecdb1d3464f550c93f7de1d2b0ffb0455de05ab26c9589e19629a8'
EYES={
    FACE:('wide73/face.gd','2e27fef8ddd3b2a0a1839c74130b550ef838f2d1edc55d606ccaa7640eacce7f'),
    SHADER:('wide73/portrait.gdshader','15bb60de9842edeca8e54bb8f607361c7f1f6746007acb9777cac74de89ae26c'),
    GUIDES:c.EYES[GUIDES],
}
REFERENCE={
    67:'d040bfafbae1bf03cc060968f144c97112fef5a026d9cceef21759853f923b97',
    68:'79ac4c8b1e210e0c3f226df74cd051d24a93a41f0997f51b4ce208b5433cf4f1',
}


def pixels(row,plane,kind):
    import numpy as np
    if kind=='native':
        location=row['native_roi']
        offset=row['native_offset']
    else:
        location=row['eyes']['roi']
        offset=row['eyes']['offset']
    x,y,w,h=location
    return (x,y),np.frombuffer(plane,dtype=np.uint8,count=w*h*3,offset=offset).reshape(h,w,3).astype(np.int16)


def read_points(rev,scope):
    import numpy as np
    released=H/'release'
    q=json.loads(content(released/'reports'/('threshold%d-points.json'%rev),REFERENCE[rev]))
    tag='threshold%d'%rev
    assert q['run']['run']==tag and q['count']==54 and q['max_error']<.000001
    if rev==68:assert q['changes']=={k:EYES[k][1] for k in (FACE,SHADER)}
    folder=released/tag
    def load(name):return content(folder/name,q['run']['hashes'][name])
    instance=json.loads(load('actual.json'))['overlay']['overlay']
    assert all(instance[k]==scope['launch'][k] for k in CHANGED)
    rows=[json.loads(z)for z in load('landmarks.jsonl').splitlines()]
    assert len(rows)==54
    planes={'native':load('native.rgb'),'projected':load('eyes.rgb')}
    refs=[]
    for point in q['points']:
        record={'key':point['id'],'center':point['xy'],'bounds':point['bounds'],'samples':{}}
        assert set(point['modes'])=={'down','hold','up'}
        for mode,witness in point['modes'].items():
            a,b_=(rows[i] for i in witness['lines0'])
            assert a['id']==b_['id']==record['key'] and a['mode']==b_['mode']==mode
            assert a['b']<b_['b'] and all(abs(z['b']-boundary)<.000001 for z,boundary in zip((a,b_),point['bounds']))
            snapshots={}
            for kind,plane in planes.items():
                corner,earlier=pixels(a,plane,kind)
                second,later=pixels(b_,plane,kind)
                assert corner==second and earlier.shape==later.shape
                center=record['center']
                if kind!='native':
                    center=a['screen_center'] if a['center']==center else a['extra_screen']
                x,y=int(center[0])-corner[0],int(center[1])-corner[1]
                assert 8<=x<earlier.shape[1]-8 and 8<=y<earlier.shape[0]-8
                d=np.abs(earlier-later).max(axis=2)
                assert [earlier[y,x].tolist(),later[y,x].tolist(),int(d[y,x]),int(d.max())]==witness[kind]
                yy,xx=np.unravel_index(np.argmax(d),d.shape)
                snapshots[kind]={'point':int(d[y,x]),'near8':int(d[y-8:y+9,x-8:x+9].max()),
                    'frame_peak':int(d.max()),'peak_at':[int(xx)+corner[0],int(yy)+corner[1]],
                    'over4':int((d>4).sum())}
                if rev==68:
                    assert snapshots[kind]['point']<=1 and snapshots[kind]['near8']<=2
                    if d.max()>2:
                        assert kind=='projected' and record['key']=='portrait:asu_b05x' and abs(xx-x)>300
            record['samples'][mode]=snapshots
        refs.append(record)
    return refs


def coordinate(view,row,where):
    crop=b.frame_rect(row)
    error=0.
    for k,value in enumerate(where):
        dim=row['size'][k]
        lo,hi,span,shift=b.axis(dim,view,k)
        assert lo<=value<hi and crop[k][0]<=value<crop[k][1],(row['id'],k,value,lo,hi,crop)
        uv=b.f(b.f(b.f(value/dim)*span)+shift)
        recovered=b.f(b.f(b.f(uv-shift)/span)*dim)
        assert 0<=uv<=1 and abs(recovered-value)<.001
        error=max(error,abs(recovered-value))
    return error


def deltas(files,scope):
    raw={k:content(E/path,h)for k,(path,h)in EYES.items()}
    delta={FACE:transform_face(raw[FACE]),SHADER:transform_shader(raw[SHADER],6),GUIDES:raw[GUIDES]}
    for k in sorted(delta):
        info=scope['candidate'][k]
        assert info['source']=='renderer/eyes/'+EYES[k][0] and info['after']==scope['launch'][k]==EYES[k][1]
        assert info['bytes']==len(raw[k])
    assert files[GUIDES]==delta[GUIDES]
    additions=prior.changes(files[FACE],delta[FACE])
    assert additions==prior.changes(content(E/c.EYES[FACE][0],c.EYES[FACE][1]),raw[FACE])
    assert len(additions)==1 and len(additions[0])==22
    pairs=prior.options(additions[0])
    points={k:[float(x)for x in vals.split(',')] for k,vals in re.findall(
        r'elif key == "portrait:([^"]+)" and _closed == "[^"]+":\s+mark = Vector4\(([^)]+)\)','\n'.join(additions[0]))}
    assert len(points)==len(pairs)==11 and scope['restored_glint_pairs']==points
    lids=json.loads(files['motion/faces/lids.json'])
    assert all(lids[k][0]==ref for k,ref in pairs.items())
    d=delta[FACE].decode()
    assert d.split('set_shader_parameter(&"motion_cheek",mark)')[1]==files[FACE].decode().split('set_shader_parameter(&"motion_cheek",mark)')[1]
    before=files[SHADER].decode()
    code=delta[SHADER].decode()
    assert code.split('void fragment()')[1]==before.split('void fragment()')[1]
    assert code.split('bool high_left=motion_pen_window')[0]==before.split('bool native_corners=high_right')[0]
    fetch=r'\b(?:texture|story_read)\([^\n]*?\)(?:\))?'
    assert re.findall(fetch,code)==re.findall(fetch,before)
    assert code.count('story_read(source,')==6 and not re.search(r'\bstory_read\(\s*motion_',code)
    for segment in ('story_read(source,vec2(pixel.x,stroke_y)/motion_size)',
      'story_read(source,ink_position/motion_size)',
      'motion_eye(source,ink_position,original_ink,box,ink_iris,ink_flags,row)',
      'part*margin*drawn_rim*support_gate*smoothstep(0.0,0.27,1.0-under)',
      'if (abs(mapped-pixel.y)>0.004 && (iris_open<1.0 || (b<0.445 && pixel.y<top+1.35)))',
      'move=mix(move,single_front,smoothstep(0.399,0.445,b))',
      'abs(motion_cheek.y-glint_stop.y)<3.0','glint_stop.y=motion_cheek.w;',
      'motion_pen_window.x==299.0 && motion_pen_window.y==189.0 && row<0.5 && abs(box.x-294.5)<0.05'):
        assert segment in code,segment
    assert code.count('texture(motion_open_pen,')==1
    parse_all(delta)
    return delta,pairs

def prepare():
    assert __debug__ and D.resolve().drive.upper()=='X:'
    base=json.loads(content(D/'r07dev66/report.json',BASE66))
    content(HERE/'prepare66.py',base['check'])
    files,previous=c.prepare()
    assert previous==base and previous['baseline']==PRIOR
    old_scope=json.loads(content(E/'blinkwide66-scope.json',c.SCOPE))
    scope=json.loads(content(E/'blinkwide68-scope.json',SCOPE))
    for field in set(scope)|set(old_scope):
        if field not in ('launch','candidate','test_anchor','restored_glint_pairs'):
            assert scope[field]==old_scope[field],field
    selection=json.loads(content(FOLDER/'extra.json',SELECTION))
    assert len(set(selection))==len(selection)==75 and scope['test_anchor']=='blinkwide68'
    assert set(scope['candidate'])==CHANGED and set(scope['launch'])==set(old_scope['launch'])
    assert all(scope['launch'][name]==sha for name,sha in scope['preserved'].items())
    delta,pairs=deltas(files,scope)
    assert {k for k in delta if files[k]!=delta[k]}=={FACE,SHADER}
    for n in CHANGED:
        assert scope['candidate'][n]['before']==old_scope['candidate'][n]['before']
        assert base['members'][n]['new']==digest(files[n])
    files.update(delta)
    ip,identity=pin('identity','r03')
    rp,resources=pin('resources','r02')
    assert (ip,rp)==(base['identity'],base['resources'])
    signed=json.loads(content(I/'identity/dependencies-r02.json',scope['formal']['signature']))
    active=set(scope['formal']['applicable'])
    roots=set(signed['roots'])
    assert set(selection)&roots-active=={'portrait:aki01k'}
    assert len(active&set(selection))==36
    ids=set(pairs)&roots
    assert ids=={'portrait:asu_c08l'}
    people={}
    use=Counter()
    views=defaultdict(list)
    for name,raw in identity.items():
        if '/profile-' in name:people.update(json.loads(raw))
        if '/source-' not in name:continue
        src=json.loads(raw)
        sites=Counter(r[3] for sites in src['scenes'].values()for r in sites)
        for idx,view in enumerate(src['views']):
            if view[11]:continue
            key=view[0]
            use[key]+=sites[idx]
            views[key].append((name,view))
    assert (set(pairs)&set(views))==ids
    lookup=json.loads(identity['motion/identity/index.json'])
    donors_only=(set(pairs)&set(people))-ids
    assert donors_only=={'portrait:asu_c07x','portrait:asu_d07x'}
    assert not donors_only & (set(lookup['art'].values())|set(lookup['aliases'].values())|set(views)|roots)
    roles={u:dict(Counter(role for line in signed['links'].values() for role,k in line.items() if k==u))for u in donors_only}
    assert all(set(v)=={'speech'}for v in roles.values()),roles
    assert 'portrait:asu_b05x' not in roots|set(people)|set(views)
    assert sum(use[k]for k in active)==base['affected_registered_uses']
    checks=prior.requests(files,people,json.loads(resources['motion/resources/index.json']))
    required=checks.pop('binding_pairs')
    assert checks==base['donors']
    k='portrait:asu_c08l'
    ref=pairs[k]
    mark=scope['restored_glint_pairs']['asu_c08l']
    cheek=scope['cheek_contour'][k]
    assert cheek[0]==signed['links'][k]['lids']==ref and abs(cheek[1][3]-mark[1])<3.
    assert required[k]>={'lid','cover'} and people[k]['size']==people[ref]['size']==[2560,1440]
    assert use[k]==11 and len(views[k])==2 and not any(view[3][2]>=0 for name,view in views[k])
    regions=json.loads(content(I/'resources/r02/windows.json','050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e'))
    window=next(w for owner,kind,w in regions[ref]if owner==k and kind=='lid')
    scale,dx,dy=json.loads(files['motion/faces/lids.json'])[k][1:4]
    assert [scale,dx,dy]==[1,0,0]
    # The first pair is the registered closed painting, the second is the
    # matching point on the complete current painting. The upper overlay
    # is read independently of the adjusted cheek.
    assert all(window[i]+1<mark[i]<window[i+2]-1 for i in (0,1))
    errors=[]
    for source,view in views[k]:
        for position in (mark[:2],mark[2:]):
            errors.append(c.positions(k,people[k],view,[0.,0.,*position]))
    assert len(errors)==4
    # Re-read existing measurements on both sides of each of the three
    # local gates. The optical trial is distinct from formal routing.
    s67=json.loads(content(E/'blinkwide67-scope.json','1b23f8813da9e0de57d141e08adc819e95966f2002be4ad4da2ea5b434ada2a8'))
    pts={67:read_points(67,s67),68:read_points(68,scope)}
    for i,(p,q) in enumerate(zip(pts[67],pts[68],strict=True)):
        for field in ('center','bounds','key'):
            assert p[field]==q[field]
        q['formal_uses']=use[q['key']]
        q['gate']=['b = 0.445','iris_open = 1','under = 1'][i]
        if q['formal_uses']:
            assert q['key']=='portrait:min01d' and use[q['key']]==13 and len(views[q['key']])==1
            view=views[q['key']][0][1]
            assert view[3]==[1,1,0,0] and coordinate(view,people[q['key']],q['center'])<.001
    assert [q['formal_uses']for q in pts[68]]==[0,0,13]
    cases={}
    for key in ['portrait:asu05g','portrait:kan01b','portrait:asu_b01x','portrait:asu_b10x']:
        assert key in active
        cases[key]={'views':len(views[key]),'uses':use[key],'donor':signed['links'][key]['lids']}
    assert not roots&{'portrait:hiy_c01x','portrait:hiy_c05x','portrait:hiy_c07x','portrait:hiy_c08x',
                      'portrait:asu_b07x','portrait:asu_b22x','portrait:asu_b05x','portrait:asu_c05x','portrait:asu_d05x'}
    report={'mode':'isolated offline projection and reuse of existing trial readings, no formal render or seal',
        'baseline':PRIOR,'inputs_before':base['inputs_before'],'check':digest(Path(__file__).read_bytes()),
        'identity':ip,'resources':rp,'scope':SCOPE,'selection':SELECTION,'r07dev66':BASE66,'prior_pen_receipt':base['prior_pen_receipt'],
        'members':{k:{'before':base['members'][k]['before'],'trial':EYES[k][1],
            'before68':base['members'][k]['new'],'new':digest(v)}for k,v in sorted(delta.items())},
        'formal_active':len(active),'formal_requests':sum(use[k]for k in active),'selected_active':sorted(active&set(selection)),
        'selected_controls':sorted((set(selection)&roots)-active),'unchanged':39,'project':42,'donors':checks,
        'pen_count':base['pen_count'],'pen_views':base['pen_views'],'pen_calls':base['pen_calls'],
        'pen_texture_bytes_peak':base['pen_texture_bytes_peak'],'cheek_bindings':base['cheek_count'],
        'glint':{'trial':len(pairs),'formal':k,'views':len(views[k]),'uses':use[k],'aligned_donor':ref,'window':window,
                 'mark':mark,'donor_only':roles,'projection_error_px':max(errors),'additional_selection':cases},
        'trial_measurements':pts,'trial_reports':REFERENCE,
        'caution':'ASU_B05X is absent in formal. A separate peak on its opposite eye is outside the corresponding threshold point.'}
    return files,report


if __name__=='__main__':
    files,report=prepare()
    for k in (FACE,SHADER):preserve(OUT/'project'/k,files[k])
    assert files[GUIDES]==(D/'r07dev63/project'/GUIDES).read_bytes()
    assert {p.relative_to(OUT/'project').as_posix()for p in (OUT/'project').rglob('*')if p.is_file()}=={FACE,SHADER}
    data=(json.dumps(report,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode()
    preserve(OUT/'report.json',data)
    print('offline receipt',digest(data))
    print(report['members'],report['glint'])
