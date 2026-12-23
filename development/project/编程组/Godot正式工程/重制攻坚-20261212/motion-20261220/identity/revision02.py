"""Full02 incremental identity overlay. No Godot or art decoding. Run with -B."""
from build import *
from archive import freeze_r01, digest
R01='ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3'
history=FI/'history/r01'
H=I.parent/'speech/renderer/eyes'
preview=II/'kur03-preview'
base='motion/identity/'
def raw(d):return (small(d)+'\n').encode('utf8')
def oldfile(rel):
    p=history/'project'/rel
    return p if p.is_file() else FI/'project'/rel
def check(path,expected):
    assert path.is_file() and sha(path)==expected,path
def run(apply):
    assert __debug__
    freeze_r01()
    check(FI/'seals/r01.json',R01)
    check(II/'report.json','cba6aa552b7c577a2c0c54dbbeef7bb5422d4235201d161186f4bb82622349f8')
    check(preview/'plan.json','53d9ae2953a1054c11384a9f281da55cb8bc094201b57e7dc5adfc1d7ffd297a')
    check(II/'kur03-impact.json','18e6bea23dee1da1edae040687d2b3f0706b8bc09b3d56af57b4707071a83ebf')
    oldseal=load(history/'seals/r01.json')['files']
    evidence=load(II/'report.json')
    for f,h in evidence['sample_signatures'].items():check(II/f,h)
    for f,h in load(II/'source.json')['pins'].items():
        p=root/f
        check(H/'before-full01'/p.name if p.parent==U/'project/motion/faces' and p.name in ('lids.json','joins.json') else p,h)
    check(H/'full02.json','0c8d071693eb677066753953e57d1ec454ceb033ef079738b67205bd6b1487a6')
    check(H/'full02-installed.json','d0609143bc8861692ef7d010922e4a76db5a6030d507dbebc8fc02e27dc94644')
    receipt=load(H/'full02-installed.json')
    assert receipt['verified'] and receipt['candidate']==sha(H/'full02.json')
    check(S/'project/motion/portraits/index.json',receipt['inherited'])
    assert len(receipt['actual'])==8
    for f,h in receipt['actual'].items():check(U/'project'/f,h)
    for f,h in receipt['protected'].items():check(U/'project/motion/faces'/f,h)
    refined={v['id']:v for v in load(U/'project/motion/portraits/index.json')['portraits']}
    assert len(refined)==1667 and refined.keys()==reg.keys()==catalog.keys()
    diff=load(II/'kur03-impact.json')
    rows=diff['rows']
    old=load(II/'dependencies.json')
    roots=set(old['roots'])
    dep=dependencies(roots)
    assert digest(raw(dep))=='4192f3e76d9f5e840555f089b71d704c2ae33f6e686ecb13be7e23d2799c911b'
    if apply and not (II/'dependencies-r02.json').exists():
        with (II/'dependencies-r02.json').open('xb') as f:f.write(raw(dep))
    check(II/'dependencies-r02.json',digest(raw(dep)))
    changes={k:v for k,v in dep['links'].items() if old['links'][k]!=v}
    assert len(roots)==1310 and len(changes)==68 and changes==diff['dependency_changes']
    assert len(dep['files'])==243 and len(dep['support'])==239
    assert all(old['links'][k].get('speech')==dep['links'][k].get('speech') for k in roots)
    assert {k for k in reg if reg[k]!=refined[k]}==set(rows) and len(rows)==25
    active=set(rows)&roots
    opened=set()
    for k,x in rows.items():
        a,b=reg[k],refined[k]
        assert catalog[k]['actor_id']=='kur' and b==dict(a,facial=b['facial'])
        diffkeys={n for n in a['facial'].keys()|b['facial'].keys() if a['facial'].get(n)!=b['facial'].get(n)}
        assert sorted(diffkeys)==x['covered_fields'] and 'occlusion' in diffkeys and diffkeys<={'eyes','occlusion'}
        assert x['active']==(k in roots)
        if 'eyes' in diffkeys:
            opened.add(k)
            for e,f in zip(a['facial']['eyes'],b['facial']['eyes'],strict=True):
                for n in ('rect','iris'):assert e.get(n)==f.get(n)
    assert len(opened)==9 and set(rows)-active==opened-roots=={'portrait:kur03g'}
    actors=defaultdict(dict)
    idx=load(oldfile(base+'index.json'))
    approved=roots|set(dep['support'])
    original=set(idx['actors'])
    assert original-approved=={'portrait:extra_asu_041_v358'} and approved-original=={'portrait:mis01a_altota','portrait:asu_d02x'}
    assert 'portrait:kur03g' in original&approved-roots
    assert sum(v.get('speech')=='portrait:kur03g' for v in dep['links'].values())==9
    for i in sorted(approved):
        r=catalog[i]
        a=take(r,'actor','actor_id','character_id','size','file','bytes','sha256','parts','recipe_id','outfit','pose','pose_id','variant','camera','face','id','eligible','quality','source','asset_key')
        if i in roots:a.update(take(refined[i],'body','facial','registration'))
        assert r['eligible'] and ('body'in a)==('facial'in a)==(i in roots)
        assert all(catalog[q]['character_id']==r['character_id'] for q in dep['links'].get(i,{}).values())
        actors[r['actor_id']][i]=a
    assert all(k in approved for k in idx['aliases'].values())
    idx['actors']={i:catalog[i]['actor_id'] for i in approved}
    profiles={k:r for page in actors.values()for k,r in page.items()}
    planned=load(preview/'plan.json')['changes']
    rebuilt={'profile-'+k+'.json':row for k,row in actors.items()}
    rebuilt['index.json']=idx
    payload={}
    for name,v in rebuilt.items():
        p=base+name
        data=raw(v)
        if digest(data)==oldseal[p]['sha256']:continue
        rec=planned[name]
        assert rec['before']==oldseal[p]['sha256'] and rec['candidate']==digest(data) and data==(preview/name).read_bytes()
        payload[p]=data
    assert set(payload)=={base+n for n in planned} and len(payload)==4
    assert set(oldseal)==set((FI/'production.txt').read_text(encoding='utf8').splitlines())
    assert set(oldseal)=={p.relative_to(FI/'project').as_posix()for p in (FI/'project').rglob('*')if p.is_file()}
    assert len(oldseal)==43 and evidence['files']=={k:d['sha256']for k,d in oldseal.items()}
    for k,v in oldseal.items():
        if k not in payload or apply:check(FI/'project'/k,v['sha256'])
    # Confirm source and raw pose membership using the original sealed, immutable route tables.
    table={s:load(oldfile(base+name+'.json')) for s,name in idx['chapters'].items()}
    lookup={}
    for src,page in table.items():
        for scene,lines0 in page['scenes'].items():
            for site,use,role,slot in lines0:
                v=page['views'][slot]
                q=small(dict(source=src,scene=scene,site=site,use_id=use,role=role,asset_key=v[1]))
                assert q not in lookup
                lookup[q]=(slot,v)
    assert len(lookup)==24715
    def match(key,size,source,r16=None):
        entry=lookup.get(key)
        if not entry or json.loads(key)['source']!=source:return None
        v=entry[1]
        if len(v)!=14 or min(v[2])<=0 or (size!=[0,0] and size!=v[2]):return None
        if r16 is not None and (v[6]!='pc_r16' or r16!=(v[12],v[13],v[4],v[5])):return None
        if v[11]:return 'face_only'
        return v[0] if profiles.get(v[0],{}).get('body') else None
    left=set(lookup)
    proofs=load(II/'attribution.json')
    by=defaultdict(Counter)
    negative=Counter()
    impact=defaultdict(lambda:defaultdict(Counter))
    def hit(i,src,kind):
        assert i in roots and 'body' in profiles[i]
        if i in active or i in changes:impact[i][src][kind]+=1
    for s in lines(C/'references.jsonl.gz'):
        r=formal[s['id']]
        if r['kind']!='portrait':continue
        q=s['request']
        key=small(q)
        if r['id'] not in pict:
            assert key not in lookup
            negative['unadmitted']+=1
            continue
        left.remove(key)
        slot,v=lookup[key]
        for f in q:
            assert small(dict(q,**{f:'!invalid!'}))not in lookup
            negative['mutated_'+f]+=1
        i=v[0]
        src=r['source']
        face=q['role']=='synchronized_face_crop'
        proof=proofs[r['id']+('/face'if face else '')]
        assert (proof['id'],proof['slot'],proof['source'])==(i,slot,src)
        assert proof['member'] in r['raw_membership'] and aliases[proof['member']]==i
        kind,size,rect,tf=projection(r,face)
        assert v[1]==q['asset_key'] and v[11]==face and (v[6],v[2],v[8])==(kind,size,rect)
        assert v[4]==r['geometry']['native_size'] and v[7]==r['parts'][0]['raster_size'] and (v[5],v[10])==anchor(r)
        assert match(key,size,src)==('face_only' if face else i)
        assert not match(key,[size[0]+1,size[1]],src) and not match(key,[size[0],size[1]+1],src)
        assert not match(key,size,'!invalid!')
        negative['mismatched_context']+=1
        negative['wrong_size']+=2
        if v[12]:
            assert v[12]==s['meta']['r16']['recipe'] and v[13]==s['meta']['r16']['original_sha256']
            args=(v[12],v[13],v[4],v[5])
            assert match(key,size,src,args)==i
            for z in range(4):
                assert not match(key,size,src,args[:z]+('!invalid!',)+args[z+1:])
                negative['wrong_recipe_original_size_or_origin']+=1
        if face:negative['face_only_not_whole']+=1
        else:
            hit(i,src,kind)
            assert profiles[i]['character_id']==r['character_id'] and profiles[i]['size']==profiles[i]['body']['size']
            assert list(combine(v[9],tf))==v[3]
            if i in opened:
                for e in profiles[i]['facial']['eyes']:
                    x,y,w,h=e['rect']
                    for a0,a1,t in ((x,x+w,0),(y,y+h,1)):
                        assert 0<=a0*v[3][t]+v[3][t+2]<a1*v[3][t]+v[3][t+2]<=size[t]
        by[src][kind]+=1
    assert not left and negative['unadmitted']==4053
    leg=fallback_sources()
    for l in legacy_data:
        if l.get('withheld'):
            assert l['record']not in leg
            negative['withheld_legacy']+=1
            continue
        i,k=leg[l['record']]
        ref=l['reference']
        src=ref['source']
        if k:
            proof=l['actor_recipe']
            name=small([proof['scene'],proof['step'],proof['product_asset']])
            item=table[src]['products'][name]
            assert item[0]==i and item[1]==proof and item[3]==l['geometry']
            kind='product'
        else:
            d=l['parts']['main']['sha256']
            path='res://media/'+d[:2]+'/'+d+'.png'
            assert idx['art'][path]==i and i in table[src]['media'][ref['scene']]
            kind='legacy_file'
        assert profiles[i]['size']==l['geometry']['raster_size']
        hit(i,src,kind)
        by[src][kind]+=1
    assert len(leg)==23761 and by==evidence['per_source']
    assert not (approved-roots)&set(idx['art'].values())
    assert all(not set(row)&{'body','facial','registration'} for i,row in profiles.items() if i not in roots)
    assert not (set(idx['aliases'].values())|set(idx['actors']))&{'portrait:extra_asu_041_v358','portrait:unknown'}
    # Physical verification is limited to new lookup rows and changed eye sources. All other route byte proofs are reused.
    extra_files={}
    for i in (approved-original)|{j for k,d in changes.items()for j in d.values()}:
        for part in art[i].get('parts',[art[i]]):
            p=root/part['file']
            assert p.drive.upper()=='X:'
            check(p,part['sha256'])
            extra_files[p.relative_to(root).as_posix()]=part['sha256']
    totals={}
    for label,ids in [('active',active),('eye',opened&roots),('donor_link',set(changes)),('union',active|set(changes))]:
        counts=defaultdict(Counter)
        for i in ids:
            for s,d in impact.get(i,{}).items():counts[s].update(d)
        totals[label]={'ids':sorted(ids),'uses':sum(sum(v.values())for v in counts.values()),'counts':counts}
    result=dict(schema=2,scope='offline signed-reference and geometry replay only, no engine, no route or visual acceptance',
        r01=R01,full02=receipt['candidate'],installed=sha(H/'full02-installed.json'),source=receipt['actual'],protected=receipt['protected'],
        shared_files=39,changes=planned,dependencies=sha(II/'dependencies-r02.json'),old_dependencies=sha(II/'dependencies.json'),
        archive_plan=sha(preview/'plan.json'),prior_report=sha(II/'report.json'),impact_sha=sha(II/'kur03-impact.json'),
        routes=by,negative=negative,already_speech_donor_only=sorted(opened-roots),support_only=sorted(approved-roots),retired=sorted(original-approved),
        added=sorted(approved-original),uses=impact,states=totals,changed_physical=extra_files,
        admitted_primary=len(roots),approved_dependencies=len(dep['support']),active_links=len(changes),script_sha=sha(Path(__file__)))
    proof_path=II/'diagnostic-r02.json'
    if apply:
        assert not (FI/'seals/r02.json').exists() and not proof_path.exists()
        for rel,data in payload.items():
            dest=FI/'project'/rel
            assert dest.resolve().is_relative_to(FI/'project/motion/identity')
            temp=II/('install-r02-'+dest.name)
            with temp.open('xb')as f:f.write(data)
            check(temp,digest(data))
            os.replace(temp,dest)
        with proof_path.open('xb')as f:f.write(raw(result))
    if apply or '--verify'in sys.argv:
        for k,v in oldseal.items():check(FI/'project'/k,digest(payload[k]) if k in payload else v['sha256'])
        check(proof_path,digest(raw(result)))
        freeze_r01()
    print(digest(raw(result)),{k:(len(x['ids']),x['uses'])for k,x in totals.items()},dict(negative),len(extra_files))
if __name__=='__main__':
    assert sys.argv[1:] in [['--verify'],['--apply'],['--plan']]
    run('--apply'in sys.argv)
