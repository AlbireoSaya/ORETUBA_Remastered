"""#82 selector and registration audit. The four HIY returns are not cleared for release."""
from collections import Counter
from pathlib import Path
import math,re,sys,json
import project82 as z
from project82 import FACE, SHADER, content,digest,g,p,b,previous,preserve

SCRIPT='cf60cc86a3692ccbd824b8c8b4594286650a3978f5f96b92a369528af39a50c4'
MATRIX='a5b3976de449f1fd814b516eb9557b7eaa1e936322b1064468f1d1c45907dedb'
SOURCE_READER='bbf54a7d1cc3fcd92774dc1d94bb4da971a4752d8e9af0c67eea5136e7f97f74'
FOUR=b.domain.keys('extra_hiy_024_v1204 hiy_c10l hiy_c16s hiy_c25l')
LEFT=b.domain.keys('extra_pre_eri02g extra_pre_eri03g')
RIGHT='portrait:extra_pre_hiy03'
BILATERAL=b.domain.keys('extra_hiy_024_v1204 hiy_c16s')
SIDES={k:([0] if k in LEFT else [0,1] if k in BILATERAL else [1])for k in z.FORMAL}


def same(a,b):return abs(a-b)<.025


def selected(s,mark,floor,j):
    x,y,k,w=mark
    small=s==38 and same(x,443.19)and same(y,221.02)
    short=s==38 and same(x,1316)and same(y,394.59)and same(k,1313.73)
    long=s==38 and same(x,1329.52)and same(y,396.44)
    corner=j==1 and all(same(u,v)for u,v in zip(floor,[167.75,143.25,246.99,122.67],strict=True))
    left=j==0 and s==38 and same(y,175.83)and same(w,179.83)and (same(x,165.17)or same(x,160.17))
    return bool(small or short or (j and long)or corner or left)


def guards(current,baseline,face,patch):
    actors,previous_face,roots,people,views,sites,active=current
    doc=json.loads(content(g.OUT/'domain.json',b.SCOPE))
    lids=json.loads(actors['motion/faces/lids.json'])
    gates,_=previous.entered(baseline['formal_operations'])
    assert not z.EXCLUDE&roots and z.FORMAL<set(doc['rows'])
    all_marks=[];floors=[]
    for name,vec in [('mark',all_marks),('cheek_floor',floors)]:
        lines=[l for l in face.splitlines() if re.match(r'^\s*'+name+r' = ',l)]
        for line in lines:
            assert 'Vector4(' in line
            vec.extend([list(map(float,v.split(',')))for v in re.findall(r'Vector4\(([0-9.,]+)\)',line)])
    assert [len(all_marks),len(floors)]==[159,45]
    assert all(not all(same(a,b)for a,b in zip(m[:3],[246.30,122.90,245.10]))for m in all_marks)
    assert all_marks.count([246.30,122.90,246.,131.50])==2
    assert floors.count([167.75,143.25,246.99,122.67])==1
    assert 'elif key == "portrait:extra_pre_hiy03" and _closed == "portrait:extra_pre_hiy03a":\n\t\tcheek_floor = Vector4(167.75,143.25,246.99,122.67)'in face
    assert face.count('socket = 38.0')==67
    donors={lids[k][0] for k in roots if k in lids}|{''}
    assert len(donors)==129
    hit={};checks=0
    for k in sorted(roots):
        old=doc['rows'].get(k,{})
        for donor in donors:
            record=gates.get((k,donor),{})
            socket=record.get('socket',0)
            m=record.get('mark',previous.EMPTY)
            f=record.get('floor',previous.EMPTY)
            # Outside #80's guarded inputs all sockets are <=28. The only
            # ungated vector test was checked against every literal above.
            result=[j for j in range(2)if selected(socket,m,f,j)]
            checks+=1
            if result:
                assert donor and k in z.FORMAL and k in active and not k in hit
                assert result==SIDES[k] and old['donor']==lids[k][0]==donor
                assert patch['formal_sockets'][k]==record.get('socket')
                hit[k]={'mark':m,'floor':f,'socket':socket,'sides':result,'donor':donor}
    assert hit.keys()==z.FORMAL and checks==168990
    assert gates[('portrait:hiy03i','portrait:hiy_c02s')]['mark']==[1316.,394.59,1317.09,404.06]
    assert all('key.begins_with("portrait:'+prefix+'")'in face for prefix in ('extra_hiy_024_','hiy_c10','hiy_c16','hiy_c25'))
    assert 'motion_limit",Vector2(tip,cheek)'in face
    assert 'if _closed.is_empty():\n\t\treturn'in face
    assert set(z.FORMAL)==set(patch['pairs'])&roots
    return hit,checks


def registrations(current,hit,patch):
    actors,unused,roots,people,views,sites,active=current
    doc=json.loads(content(g.OUT/'domain.json',b.SCOPE))
    guides=json.loads(actors[b.GUIDES])
    evidence={key:[json.loads(ln)for ln in content(p.VERT/key,value).splitlines()]for key,value in patch['basis'].items()}
    close={r['id']:r for r in evidence['blinkwide81-near138.jsonl'] if r['decision']=='prior_elongation'}
    eri={r['id']:r for r in evidence['blinkwide80-reported-left7.jsonl'] if r['confirmed']}
    assert close.keys()&roots==FOUR and eri.keys()&roots==LEFT
    assert len(close)==5 and 'portrait:hiy_c16l' in close
    for k,reg in hit.items():
        row=people[k]
        eyes=row['facial']['eyes']
        assert len(eyes)==2 and all(e['visible']and e['blink']for e in eyes)
        assert not doc['rows'][k]['old_pen'] and not doc['rows'][k]['cover']
        pair=doc['rows'][k]['pair']
        box=doc['rows'][k]['window']
        d,scale,dx,dy=pair
        assert d==reg['donor']
        reg.update(site_count=len(sites[k]),source_counts=dict(Counter(s[0]for s in sites[k])),
                   uri=doc['rows'][k]['legacy_uri'],pair=pair,registered_window=box)
        if k in FOUR:
            a,b0,c,d0=reg['mark'];rx,ry,rw,h=eyes[1]['rect']
            assert close[k]['side']==1 and close[k]['donor']==d
            point=close[k]['origin']
            assert abs(c-point[0])<.092*h and rx<c<rx+rw
            reg.update(prior_origin=point,original_read_core=[c-.092*h,c+.092*h])
            if k in BILATERAL:
                xx,yy,ww,hh=eyes[0]['rect']
                lim=294. if 'extra' in k else 1127.5
                tail,rate,t0=(251.2,.31,310.)if 'extra' in k else (435.2,.305,1140.)
                end=xx+ww*1.365
                xs=[lim,t0,end]+[x for u in range(49)if lim<(x:=xx+(u*1.24/48-.12)*ww)<end]
                gap=min(tail-rate*max(0,x-t0)-previous.last_bound(guides[k][0],eyes[0]['rect'],x,x)for x in xs)
                assert gap>0
                reg['left_registered_cut_gap']=round(gap,5)
        elif k in LEFT:
            a,b0,c,d0=eri[k]['mark']
            assert a==(85. if reg['mark'][0]>162 else 80.)and b0==180.5 and eri[k]['side']==0
            assert eri[k]['donor']==d and eri[k]['map']==pair[1:4]
            assert b0-previous.last_bound(guides[k][0],eyes[0]['rect'],a-4.05,a+4.05)>8.
            reg['left_stop']=[a,b0]
        else:
            assert k==RIGHT
            a,b0,c,d0=246.30,122.90,245.10,129.30
            last=previous.last_bound(guides[k][1],eyes[1]['rect'],241.8,250.)
            assert last<118. and b0>last+.09*eyes[1]['rect'][3]
            reg['right_pair']=[a,b0,c,d0]
            reg['right_preserved_left']=reg['floor'][:2]
            assert reg['right_preserved_left']==[167.75,143.25]
            reg['right_ink_stop_at_centre']=round(124.2-.53*(c-243.55),5)
        assert box[0]+.5<a*scale+dx<box[2]-.5 and box[1]+.5<b0*scale+dy<box[3]-.5
        reg['projection_error']=max(g.coordinate(v,row,pt)for v in views[k].values()for pt in ((a,b0),(c,d0)))
    # Re-use the approved, hash-checked numeric reader. No source image writes.
    import build
    source_file=build.U/'profile/sources.py'
    assert digest(content(source_file,SOURCE_READER))==SOURCE_READER
    sys.path.insert(0,str(source_file.parent))
    import sources
    assert Path(sources.__file__).resolve()==source_file.resolve()
    for k in [RIGHT,hit[RIGHT]['donor']]:
        pt=hit[RIGHT]['right_pair'][2:]if k==RIGHT else hit[RIGHT]['right_pair'][:2]
        x0,y0=map(math.floor,pt)
        pix=sources.read_box(k[9:],(x0-1,y0-1,x0+2,y0+2))
        assert int(pix[:,:,0:3].min(axis=2).max())==255
    return {'roots':len(hit),'sides':sum(len(r['sides'])for r in hit.values()),
            'sites':sum(r['site_count']for r in hit.values()),
            'scenes':len({tuple(s[:2])for k in hit for s in sites[k]}),
            'legacy_uri':sum(bool(r['uri'])for r in hit.values())}


def audit():
    assert digest(content(Path(z.__file__),SCRIPT))==SCRIPT
    actual,patch,note=z.projection()
    assert all(content(z.TARGET/path,z.RESULT[path])==val for path,val in actual.items())
    assert p.encode(previous.audit())==content(g.OUT/'candidate.json',z.BASE)
    current=g.base()
    spec=json.loads(content(b.SOURCE/'formal-patch.json',b.PATCH))
    hit,checks=guards(current,spec,actual[FACE].decode(),patch)
    counts=registrations(current,hit,patch)
    assert counts=={'roots':7,'sides':9,'sites':135,'scenes':22,'legacy_uri':1}
    matrix=json.loads(content(g.H/'release/reports/blinkwide82-matrix.json',MATRIX))
    raw=content(g.H/'release/blinkwide82/landmarks.jsonl',matrix['marks'])
    frames=[json.loads(l)for l in raw.splitlines()]
    assert len(frames)==matrix['gpu']==matrix['records']==540
    for k,record in hit.items():
        group=[r for r in frames if r['id']==k]
        assert len(group)==30 and all(r['face']['closed_source']==record['donor']and r['eyes']['blink_eyes']==2 for r in group)
    return {'status':'Preflight only. Not releasable: lower-lid ink seen on the four right-side returns.',
            'prior':z.BASE,'result':z.RESULT,'operations':z.PATCH,'preflight':z.NOTE,'script':SCRIPT,
            'trial_matrix':MATRIX,'trial_records_checked':7*30,'guards':checks,'counts':counts,
            'held_for_next':sorted(FOUR),'not_selected':['portrait:hiy03i','portrait:extra_pre_hiy03f','portrait:extra_pre_hiy03l'],
            'records':hit,'unmodified_face':b.RESULT[FACE]}


def main():
    assert sys.argv[1:]in ([],['--write'])
    data=audit();raw=p.encode(data)
    path=z.ROOT/'candidate.json'
    if sys.argv[1:]:preserve(path,raw)
    assert raw==path.read_bytes()
    print(path.name,len(raw),digest(raw),data['counts'])


if __name__=='__main__':
    main()
