"""Read-only source to r07 draft. Check only the #64 native brush path.

The guide file and the other 39 runtime files are referenced by their old
digests. This script never seals a release, stages artwork or runs the game.
"""
from pathlib import Path
from collections import Counter
import ast,json,math,struct,sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import prepare63 as prior
from build import A,D,H,I,S,U,FACE,SHADER,GUIDES,CHANGED,PRIOR,content,digest,frozen,preserve,transform_face,transform_shader
from verify_views05 import pin
from assemble import parse_all

E=H/'renderer/eyes'
OLD=D/'r07dev63'
PEN64={
    'folder':'wide69',
    FACE:'c9b76bfa4febfa00521b97e8c0aa3674d0a098844796fbf9e7c7160775080a84',
    SHADER:'642daf904ea688f39e850603cebbcfab6004dddf21e5f672f6c5dab1da740ec2',
    'measurement':'9bbdcdadebc66a685bace8a8b507e65982a7819d6b34895b3f69b2a529b34345'
}
f32=struct.Struct('<f')
def f(x):
    return f32.unpack(f32.pack(x))[0]


def check_code(old,new):
    """No motion-space transform on the two rows of RGBAF coordinates."""
    s=new[SHADER].decode()
    d=new[FACE].decode()
    before=old[SHADER].decode()
    expected=['uniform sampler2D motion_open_pen : filter_linear, repeat_disable;',
              'uniform vec2 motion_pen_window = vec2(0.0);']
    edits=prior.changes(old[SHADER],new[SHADER])
    assert edits[0]==expected
    assert [z for z in s.splitlines() if z.startswith('uniform ') and z not in expected]==[z for z in before.splitlines() if z.startswith('uniform ')]
    assert s.split('void fragment()')[1]==before.split('void fragment()')[1]
    assert all(phrase in s for phrase in (
        'UV = (UV-story_map.zw)/story_map.xy;', 'drawn_blink(TEXTURE,UV*motion_size,base.rgb,motion_eye0,0.25)',
        'drawn_blink(TEXTURE,UV*motion_size,base.rgb,motion_eye1,0.75)',
        'motion_pen_window.y>0.0 && b<0.445', 'pixel.x>=motion_pen_window.x && pixel.x<motion_pen_window.x+motion_pen_window.y',
        'float source_u=(pixel.x-motion_pen_window.x)/motion_pen_window.y;',
        'texture(motion_open_pen,vec2(source_u,row))','range_pen.b>0.001','range_pen.rga/range_pen.b'))
    assert s.index('motion_pen_window.y>0.0')<s.index('float source_u=')<s.index('texture(motion_open_pen,')
    assert not 'story_read(motion_open_pen' in s and s.count('texture(motion_open_pen,')==1
    assert d.count('_bind_open_pen(')==2 and d.index('_bind_open_pen(key,size)')>d.index('func _bind_joins(')
    assert d.index('_bind_open_pen(key,size)')<d.index('func _hold_eyes()')
    assert d.split('func _hold_eyes()')[1]==old[FACE].decode().split('func _hold_eyes()')[1]
    assert all(x in d for x in ('if _eyes != 2 or _closed.is_empty() or _fringe_status == "held" or not OPEN_PEN_DATA.has(key):',
          'if pack[0] != _closed or size != Vector2(pack[1],pack[2]):',
          'if first < 0 or width <= 2 or width > 640 or first + width > int(size.x):',
          'Image.create(width,2,false,Image.FORMAT_RGBAF)','image.fill(Color(0.0,0.0,0.0,0.0))',
          'Color(roof*influence,edge*influence,influence,hold*influence)',
          'if not image or image.is_empty():','if not pen:', 'if _pen_live:',
          'set_shader_parameter(&"motion_pen_window",Vector2.ZERO)','set_shader_parameter(&"motion_open_pen",null)',
          'if _closed.is_empty() and Companion.requires_lid(story_id):'))
    assert d.index('if not pen:')<d.index('set_shader_parameter(&"motion_pen_window",Vector2(first,width))')
    assert d.index('if _pen_live:')<d.index('set_shader_parameter(&"motion_pen_window",Vector2.ZERO)')<d.index('set_shader_parameter(&"motion_open_pen",null)')<d.index('_paint = null')
    part=d.split('const OPEN_PEN_DATA := ',1)[1].split('\nvar _pen_live',1)[0]
    marks=ast.literal_eval(part)
    assert len(marks)==len(ast.parse(part,mode='eval').body.keys)
    return marks


def layers(spec):
    base,inputs=frozen()
    checkpoint=json.loads(content(OLD/'scope-check.json','ff007ffe69ef63d6820f5299fa5a63525e03309c971cfcaa783c3fd5c7cee754'))
    content(HERE/'prepare63.py',checkpoint['check'])
    content(HERE/'build.py','46303025246fe51a709403e8e84b94c3710f28c235d5770a68f7d486b21882d2')
    record=json.loads(content(OLD/'report.json',checkpoint['preflight']))
    scope=json.loads(content(E/'blinkwide63-scope.json',checkpoint['scope']))
    assert record['base']==PRIOR and record['inputs']==digest(inputs)
    original={n:content(E/p,h) for n,(p,h) in prior.SIGNATURES.items()}
    old={n:content(OLD/'project'/n,r['new']) for n,r in record['changes'].items()}
    raw={n:content(E/spec['folder']/Path(n).name,spec[n]) for n in (FACE,SHADER)}
    assert old[GUIDES]==original[GUIDES]
    new={FACE:transform_face(raw[FACE]),SHADER:transform_shader(raw[SHADER],6)}
    for n in new:
        # No special differences in gameplay other than the original #63 remap.
        assert prior.changes(old[n],new[n])==prior.changes(original[n],raw[n])
    marks=check_code(old,new)
    evidence=json.loads(content(E/spec['folder']/'pen-evidence.json',spec['measurement']))
    assert evidence['rows']==marks
    proof={k:json.loads(content(H/'inspection/eyes/optical-source63'/(k+'.json'),v)) for k,v in evidence['sources'].items()}
    runtime=proof['pens']['baseline']['runtime']
    for n,(path,sig) in prior.SIGNATURES.items():
        assert runtime[n]==sig
    assert runtime['motion/faces/lids.json']==digest(base['motion/faces/lids.json'])
    cat={r['id']:r for r in json.loads(content(U.parent/'project/motion/catalog/index.json',runtime['motion/catalog/index.json']))['portraits']}
    profile={r['id']:r for r in json.loads(content(U/'project/motion/portraits/index.json',runtime['motion/portraits/index.json']))['portraits']}
    actor_files=base|{GUIDES:old[GUIDES]}|new
    assert len(actor_files)==42 and {k for k in actor_files if base[k]!=actor_files[k]}==CHANGED
    assert 'face_only' in base['motion/actors.gd'].decode()
    parse_all(new)
    return actor_files,new,scope,record,marks,cat,profile,proof['pens']['groups']

def frame_rect(row):
    q=row['facial']
    boxes=[q.get('mouth',{}).get('rect',[])]
    for side in q['eyes']:
        boxes.extend([side.get('brow',[]),side['rect']])
    boxes=[r for r in boxes if len(r)==4 and min(r[2:])>0]
    pad=min(40,max(6,(row['body']['neck'][1]-row['body']['head'][1])*.14))
    return [[max(0,min(r[k] for r in boxes)-pad),min(row['size'][k],max(r[k]+r[k+2] for r in boxes)+pad)] for k in range(2)]


def binding_checks(active,marks,people,cat,profile,groups,links,files,resources):
    windows=json.loads(content(I/'resources/r02/windows.json','050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e'))
    index=json.loads(resources['motion/resources/index.json'])
    lids=json.loads(files['motion/faces/lids.json'])
    joins=json.loads(files[GUIDES])
    pairs={(k,k2)for k,items in windows.items() for k2,kind,box in items if kind=='lid'}
    observations=Counter()
    for group in groups:
        for record in group:
            key=record['id']
            if key not in active:continue
            assert record['origin']+record['size']==people[key]['facial']['eyes'][record['eye']]['rect']
            assert record['donor'][:4]==lids[key][:4]
            observations[key]+=1
    assert set(observations)==active
    slots={}
    maximum=0.0
    for key in sorted(active):
        ref,w,h,first,width,table=marks[key]
        owner=people[key]
        assert ref==links[key]['lids']==lids[key][0] and (ref,key) in pairs
        assert key in joins and len(table)==2 and owner['eligible'] and owner['quality']=='registered'
        assert owner['actor_id']==people[ref]['actor_id']
        assert index['regions'][ref][0]==(people[ref].get('recipe_id') or people[ref].get('sha256'))
        for k in (key,ref):
            assert cat[k]['eligible'] and cat[k]['size']==people[k]['size']
            assert cat[k]['sha256']==people[k]['sha256'] and len(people[k]['sha256'])==64
        assert profile[key]['facial']['eyes']==owner['facial']['eyes']
        assert [w,h]==owner['size']==owner['body']['size'] and 2<width<=640 and 0<=first<=w-width
        eyes=owner['facial']['eyes']
        assert len(eyes)==2
        columns=[]
        for side,strip in enumerate(table):
            eye=eyes[side]
            assert eye['side']==side and eye['visible'] and eye['blink'] and not eye['closed']
            assert len(strip)%5==0 and all(type(v)==int for v in strip)
            previous=first
            for i in range(0,len(strip),5):
                x,y1,y2,weight,hold=strip[i:i+5]
                assert previous<x<first+width-1 and 0<y1<y2<10*h and 0<=weight<=255 and 0<=hold<h
                previous=x
                if weight==0:continue
                # Uploaded R, G and A are premultiplied by the confidence B.
                # Check recovery next to empty transparent texels too.
                support=f(weight/255)
                ys=(y1/10,y2/10,hold)
                for y in ys:
                    val=f(y*support)
                    for fraction in (1.,.375,.0625):
                        if f(support*fraction)>.001:
                            observed=f(f(val*fraction)/f(support*fraction))
                            maximum=max(maximum,abs(observed-y))
                columns.append((side,x,*ys))
        assert columns
        slots[key]=columns
    assert maximum<.001
    return slots,maximum


def axis(size,view,k):
    # Match Drawing.setup using the affine of the complete registered image.
    # For an atlas the logical margins cancel before the texture lookup.
    extent=f(view[2][k])
    scale=f(view[3][k])
    offset=f(view[3][k+2])
    first=f(-offset/scale)
    end=f(first+f(extent/scale))
    if view[6] in ('vita_atlas','ota_atlas'):
        start=f(view[8][k])
        extent=f(view[7][k])
        offset=f(offset+start)
        first=max(first,f(-offset/scale))
        end=min(end,f((extent-offset)/scale))
    span=f(f(size*scale)/extent)
    shift=f(offset/extent)
    return (first,end,span,shift)


def state_at(first,width,b,x):
    if width<=0 or b>=.445 or x<first or x>=first+width:
        return None
    return f(f(x-first)/width)


def projected(view,pack,row,columns):
    ref,w,h,first,width,table=pack
    curve=[axis(n,view,k)for k,n in enumerate((w,h))]
    face=frame_rect(row)
    error=0.
    lane_error=0.
    assert state_at(first,0,.1,first+.5) is None
    assert state_at(first,width,.445,first+.5) is None
    assert state_at(first,width,.1,first-.01) is None
    assert state_at(first,width,.1,first+width) is None
    for side,x,top,bottom,hold in columns:
        # row .25 or .75 addresses the centre of the row of the matching eye.
        assert (side+.5)/2==(.25,.75)[side]
        for k,vals in enumerate(((x+.5,), (top,bottom,hold) if hold else (top,bottom))):
            lo,hi,span,shift=curve[k]
            dim=row['size'][k]
            for pixel in vals:
                assert lo<=pixel<hi and face[k][0]<=pixel<face[k][1],(row['id'],k,pixel,lo,hi,face)
                mapped=f(f(f(pixel/dim)*span)+shift)
                assert 0<=mapped<1
                restored=f(f(f(mapped-shift)/span)*dim)
                error=max(error,abs(restored-pixel))
                if k==0:
                    linear=state_at(first,width,.1,restored)
                    assert linear is not None
                    hit=f(linear*width)
                    assert math.floor(hit)==x-first
                    lane_error=max(lane_error,abs(hit-(x-first+.5)))
    assert error<.001 and lane_error<.001
    return error,lane_error

def audit(spec):
    assert __debug__ and D.resolve().drive.upper()=='X:'
    files,delta,scope,record,marks,cat,profile,groups=layers(spec)
    ip,identity=pin('identity','r03')
    rp,resources=pin('resources','r02')
    assert [ip,rp]==[record['identity'],record['resources']]
    signed=json.loads(content(I/'identity/dependencies-r02.json',scope['formal']['signature']))
    people={}
    for n,payload in identity.items():
        if '/profile-' in n:people.update(json.loads(payload))
    active=set(marks)&set(signed['roots'])
    assert set(marks)&set(people)==active
    assert active<=set(scope['formal']['applicable'])&set(scope['projected'])
    assert active.isdisjoint(scope['negative'])
    columns,upload_error=binding_checks(active,marks,people,cat,profile,groups,signed['links'],files,resources)
    calls=Counter()
    renderers=Counter()
    matching_views=Counter()
    skipped=Counter()
    negative=[]
    by_scene={}
    maximum=lane_error=0.
    count=0
    for n,payload in sorted(identity.items()):
        if '/source-' not in n:continue
        q=json.loads(payload)
        local=Counter(z[3]for sites in q['scenes'].values()for z in sites)
        for idx,view in enumerate(q['views']):
            k=view[0]
            if k not in marks:continue
            assert k in active
            if view[11]:
                skipped['secondary_views']+=1
                skipped['secondary_calls']+=local[idx]
                continue
            renderers[view[6]]+=1
            matching_views[k]+=1
            calls[k]+=local[idx]
            source=Path(n).stem.split('-')[1]
            by_scene[source]=by_scene.get(source,0)+local[idx]
            if min(view[3][2:])<0:negative.append([source,k,idx])
            a,b=projected(view,marks[k],people[k],columns[k])
            maximum=max(a,maximum)
            lane_error=max(b,lane_error)
            count+=len(columns[k])
    assert set(calls)==active and len(calls)>0 and min(calls.values())>0
    index=json.loads(identity['motion/identity/index.json'])
    legacy=sorted(active&set(index['art'].values()))
    assert (set(marks)-active).isdisjoint(index['art'].values())
    layouts={}
    for k in sorted(active):
        _,w,h,x,width,table=marks[k]
        layouts[k]={'size':[w,h],'window':[x,width],'donor':marks[k][0],'views':matching_views[k],
                    'requests':calls[k],'support':[sum(1 for u in strip[3::5] if u)for strip in table],
                    'sha256':people[k]['sha256']}
    report={'mode':'isolated offline overlay, no gameplay or visual verdict','baseline':PRIOR,'inputs':record['inputs'],
        'identity':ip,'resources':rp,'ancestor':digest((OLD/'report.json').read_bytes()),'origin':spec,
        'members':{n:digest(files[n])for n in sorted(CHANGED)},'reuse':GUIDES,
        'check':digest(Path(__file__).read_bytes()),'in_table':len(marks),'registered':len(active),
        'ignored':sorted(set(marks)-active),'views':sum(renderers.values()),'requests':sum(calls.values()),
        'exclude':dict(skipped),'legacy_art_keys':legacy,'source_requests':by_scene,'renderers':dict(renderers),
        'negative_offsets':negative,'columns':sum(map(len,columns.values())),'projected_columns':count,
        'rows_with_support':sum(bool(side)for k in active for side in marks[k][-1]),
        'max_live_bytes_per_material':max(marks[k][4]for k in active)*32,
        'max_float32_error_px':{'native':maximum,'strip':lane_error,'upload':upload_error},'bindings':layouts}
    return delta,report


def stage(spec,output):
    delta,report=audit(spec)
    assert not output.is_relative_to(A)
    for name,data in delta.items():preserve(output/'project'/name,data)
    assert {p.relative_to(output/'project').as_posix()for p in (output/'project').rglob('*')if p.is_file()}=={FACE,SHADER}
    receipt=(json.dumps(report,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode()
    preserve(output/'report.json',receipt)
    print(digest(receipt))
    print({k:v for k,v in report.items()if k not in ('bindings','legacy_art_keys','ignored','origin')})


if __name__=='__main__':
    stage(PEN64,D/'r07dev64')
