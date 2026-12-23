"""Verify the overlay in source pixel coordinates, separately from live rendering."""
from assemble import A,B,D,F,I,digest
import json,math,sys,collections,zipfile
from pathlib import Path


def read(file):
    return json.loads(file.read_bytes())


def pin(module,version):
    path=F/module/'seals'/(version+'.json')
    table=read(path)
    result={}
    fallback=None
    if module=='actors' and (D/'versions'/(version+'.zip')).is_file():
        fallback=zipfile.ZipFile(D/'versions'/(version+'.zip'))
        assert fallback.read('seals/'+version+'.json')==path.read_bytes()
    for rel,stamp in table['files'].items():
        item=F/module/'project'/rel
        data=item.read_bytes() if item.exists() else b''
        if digest(data)!=stamp['sha256'] and fallback:
            data=fallback.read('project/'+rel)
        assert digest(data)==stamp['sha256'], (module,rel)
        if stamp['before']:
            assert digest((B/rel).read_bytes())==stamp['before'], rel
        result[rel]=data
    return digest(path.read_bytes()),result


def corners(a):
    x,y,w,h=a
    return x,y,x+w,y+h


def intersection(a,b):
    return max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])


def area(a):
    return max(0,a[2]-a[0])*max(0,a[3]-a[1])


def encloses(a,b):
    return a[0]<=b[0]<b[2]<=a[2] and a[1]<=b[1]<b[3]<=a[3]


def eye_rect(row,pair,cover,key,people):
    zoom,dx,dy=pair[1:4]
    if cover and (pair[0],key)==('portrait:asu01n','portrait:asu01a'):
        assert people[pair[0]]['sha256']=='790a04ddbfa6f477ac65a3155f7cb6c40d1be69f92eeec643978948dbc8c479b'
        assert people[key]['sha256']=='e29672bca394d99b519ef369cc7d1eb8fceeab28564b1a2d56610c3786c2900e'
        assert row['id'] in ['portrait:asu01','portrait:asu01g'] or row['id'].startswith('portrait:extra_asu_')
        zoom,dx,dy=zoom*1.1784034,dx*1.1784034+857.5630568,dy*1.1784034+102.1105
    elif cover and (pair[0],key)==('portrait:yuu02m','portrait:yuu02a'):
        assert people[pair[0]]['sha256']=='336413bcab807feeadfa31aefb8413628fedc5eddafbafaad4130678cd755cdf'
        assert people[key]['sha256']=='4ff053228fa8e55ddf883107916cde700f77d44fc7da1698b1d259f190879183'
        assert row['id']=='portrait:yuu02'
        zoom,dx,dy=zoom*.83364073836,dx*.83364073836-667.39420995,dy*.83364073836+22.58324424
    elif cover and people[pair[0]]['size']!=people[key]['size']:
        raise ValueError((row['id'],pair[0],key))
    elif cover and pair[0] in ('portrait:asu_b15l','portrait:asu_d30x','portrait:asu_d15x'):
        dy-=0.5
    all_rect=[]
    for eye in row['facial']['eyes']:
        if not eye.get('visible'):
            continue
        assert eye['blink'] and not eye['closed']
        x,y,w,h=eye['rect']
        margin=(.39 if cover else (.71 if row['id'].startswith('portrait:kaz04') else .32))*zoom*max(w,h)+3.0
        all_rect.append((x*zoom+dx-margin,y*zoom+dy-margin,
                         (x+w)*zoom+dx+margin,(y+h*(.56 if cover else 1))*zoom+dy+margin))
    left=min(v[0] for v in all_rect)
    top=min(v[1] for v in all_rect)
    width=max(v[2] for v in all_rect)-left
    height=max(v[3] for v in all_rect)-top
    return corners((math.floor(left),math.floor(top),math.ceil(width)+1,math.ceil(height)+1))


def requests(actors,people,supplies):
    table=read(I/'resources/r02/windows.json')
    lids,joins,lips=[json.loads(actors['motion/faces/'+s+'.json']) for s in ('lids','joins','speech')]
    result=collections.Counter()
    complete=collections.defaultdict(set)
    for key,items in table.items():
        part=supplies['regions'][key]
        assert part[0]==(people[key].get('recipe_id') or people[key].get('sha256')),key
        approved=corners(part[2:6])
        owner_extent=(0,0,*people[key]['size'])
        for owner,kind,outer in items:
            record=people[owner]
            assert record['actor_id']==people[key]['actor_id'] and record['eligible']
            if kind in ('lid','cover'):
                pair=lids[owner]
                assert (joins[owner]['cover'][0] if kind=='cover' else pair[0])==key
                if kind=='cover':
                    spec=joins[owner]['cover']
                    assert spec[3]==pair[0] and spec[1]==people[key]['sha256']
                    assert spec[2]==record.get('sha256',record.get('recipe_id'))
                rect=eye_rect(record,pair,kind=='cover',key,people)
            elif kind=='mouth':
                assert lips[owner].get('donor')==key
                source=lips[key]
                assert source['kind']=='cavity' and not source.get('turn')
                rect=(math.floor(source['x'][0])-2,math.floor(min(source['upper']))-2,
                      math.ceil(source['x'][1])+3,math.ceil(max(source['lower']))+3)
            elif kind=='crown':
                rect=outer
                assert key in {'portrait:chi01','portrait:lr201','portrait:yuu02a','portrait:yuu02c'}
            else:
                raise ValueError(kind)
            clipped=intersection(rect,owner_extent)
            assert encloses(approved,clipped) and encloses(outer,clipped),(key,owner,rect,approved,outer)
            result[kind]+=1
            complete[owner].add(kind)
    assert set(table)==set(supplies['regions'])
    local={k for k,v in lips.items() if v['kind']!='cavity' and not v.get('donor')}
    declared=json.loads(next(line.split(' := ')[1] for line in actors['motion/faces/speech.gd'].decode().splitlines()
                          if line.startswith('const LOCAL_LIPS :=')))
    assert set(declared)==local
    return {'suppliers':len(table),'checks':dict(result),'requests':sum(result.values()),
            'no_donor_profiles':len(local),'binding_pairs':complete}


def geometry(data,people,required,actors):
    layers=collections.Counter()
    actors_seen=set()
    secondary=0
    calls=0
    overflow=0
    face_crop=0
    rendered_heads=0
    max_roundtrip=0
    max_baked=0
    composite_counts=collections.Counter()
    details={}
    before=0
    lips=json.loads(actors['motion/faces/speech.json'])
    lids=json.loads(actors['motion/faces/lids.json'])
    joins=json.loads(actors['motion/faces/joins.json'])
    unknown=[]
    for name,payload in sorted(data.items()):
        if '/source-' not in name:
            continue
        bundle=json.loads(payload)
        for scene,rows in bundle['scenes'].items():
            for site,use,role,idx in rows:
                assert 0<=idx<len(bundle['views']) and site is not None
                calls+=1
        for view in bundle['views']:
            id_,asset,dims,affine,_,_,kind,master,sample,align,_,face_only,_,_=view
            if face_only:
                secondary+=1
                continue
            row=people[id_]
            assert row['eligible'] and row['character_id'] and row['body']['size']==row['size']
            assert row['body']['waist'][1]>row['body']['neck'][1]>row['body']['head'][1]
            w,h=row['size']
            x,y=dims
            sx,sy,tx,ty=affine
            assert min(sx,sy,w,h,x,y)>0 and all(math.isfinite(v) for v in affine)
            assert max(w,h)<=4096 and w*h<=8388608
            visible=(-tx/sx,-ty/sy,(x-tx)/sx,(y-ty)/sy)
            assert area(intersection(visible,(0,0,w,h)))>0, (name,id_)
            overflow+=int(area(visible)>area(intersection(visible,(0,0,w,h)))+.1)
            if kind in ('pc_r16','vita_fragments','np_sidecar'):
                ww,hh=x/sx,y/sy
                dw,dh=ww*align[0],hh*align[1]
                scale=min(1.0,2048/max(dw,dh,1.0))
                ax=max(x,math.ceil(ww),math.ceil(dw*scale))
                ay=max(y,math.ceil(hh),math.ceil(dh*scale))
                before=max(before,ax*ay)
                if kind=='np_sidecar' and b'Body.xy(data.view.master_size)' in actors['motion/actors/drawing.gd']:
                    assert master == [1936,1089] and sample==[0,0,1936,1089]
                    details[id_]=[ax,ay,*master]
                    ax,ay=master
                composite_counts[kind]+=1
                assert max(ax,ay)<=4096 and ax*ay<=8388608
                max_baked=max(max_baked,ax*ay)
            if kind in ('vita_atlas','ota_atlas'):
                domain=intersection(corners(sample),(0,0,*master))
                assert area(domain)>0, (name,id_)
            for key in ['neck','head','waist','pivot']:
                a,b=row['body'][key]
                u=a/w*(w*sx/x)+tx/x
                v=b/h*(h*sy/y)+ty/y
                max_roundtrip=max(max_roundtrip,math.dist(((u*x-tx)/sx,(v*y-ty)/sy),(a,b)))
            head=row['body']['head']
            rendered_heads+=int(visible[0]<=head[0]<=visible[2] and visible[1]<=head[1]<=visible[3])
            for eye in row.get('facial',{}).get('eyes',[]):
                if eye.get('visible') and eye.get('rect'):
                    box=corners(eye['rect'])
                    if not encloses(visible,box):
                        face_crop+=1
            for needed in (['mouth'] if lips.get(id_,{}).get('donor') else [])+(['lid'] if id_ in lids else []):
                if needed not in required[id_]:
                    unknown.append([id_,needed])
            if isinstance(joins.get(id_),dict) and joins[id_].get('cover'):
                assert 'cover' in required[id_],id_
            layers[kind]+=1
            actors_seen.add(id_)
    assert max_roundtrip<1e-5
    assert not unknown,unknown[:20]
    return {'primary_views':sum(layers.values()), 'primary_ids':len(actors_seen),'views_by_renderer':dict(layers),
        'separate_face_views':secondary,'source_requests':calls,'larger_than_reference_canvas':overflow,
        'heads_inside_view':rendered_heads,'cropped_visible_eye_rects':face_crop,
        'inverse_max_pixels':max_roundtrip,'largest_composite_pixels':max_baked,'all_initial_composites_max':before,
        'composite_counts':dict(composite_counts),'np_sidecar_dimensions':details}


def check(versions):
    assert __debug__
    modules=['actors','identity','resources']
    pins,dataset=zip(*(pin(m,v)for m,v in zip(modules,versions,strict=True)))
    actors,data,supplies=dataset
    idx=json.loads(supplies['motion/resources/index.json'])
    people={}
    for path,raw in data.items():
        if '/profile-' in path:
            people.update(json.loads(raw))
    used=requests(actors,people,idx)
    view=geometry(data,people,used.pop('binding_pairs'),actors)
    for path,source in actors.items():
        if path.endswith('.gd'):
            assert b'_unhandled_input(' not in source and b'InputMap.' not in source
            if path.startswith('motion/'):
                assert b'.get_image(' not in source and b'load_png_from_buffer' not in source
            if path.startswith('candidate_stage'):
                assert source.startswith((B/path).read_bytes())
                assert source.count(b'super.rerender(index)')==1
                assert source.count(b'super._start_transition(')==1
            if path.startswith('prelude_stage'):
                assert source.count(b'PortraitHooks.offer(')==1 and source.count(b'PortraitHooks.drop(')==1
    shader=actors['motion/actors/display.gdshader']
    assert b'direction' not in shader and b'blur' not in shader and b'previous_roi' in shader
    return {'pins':dict(zip(modules,pins)),'geometric_checks':view,'donor_checks':used,
            'scope':'Static source and approved-coordinate checks only. No engine or screen.'}

if __name__=='__main__':
    versions=[x for x in sys.argv[1:] if not x.startswith('-')] or ['r05','r03','r02']
    receipt=check(versions)
    body=(json.dumps(receipt,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    if '--save' in sys.argv:
        path=D/('views05-'+'-'.join(versions)+'.json')
        if not path.exists():path.write_bytes(body)
        assert path.read_bytes()==body
    print(body.decode())
