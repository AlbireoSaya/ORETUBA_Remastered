"""Exhaustive logical replay against generated files. Real GDScript checks live separately."""
from build import *

def audit():
    assert __debug__
    doc=load(II/'source.json')
    assert doc['pins']==pin_source()
    selection=assign()
    leg=fallback_sources()
    proofs=load(II/'attribution.json')
    dep=load(II/'dependencies.json')
    assert dependencies(set(dep['roots']))==dep and sha(II/'dependencies.json')=='20dae97049a8b478db31e35185e1200fa69d9bb68f8f01b7e124a68e2fe8983a'
    profiles={}
    index=load(out/'index.json')
    assert set(index['actors'])==set(dep['roots'])|set(dep['support'])
    for a in set(index['actors'].values()):
        profiles.update(load(out/('profile-'+a+'.json')))
    assert set(profiles)==set(index['actors'])
    for k,v in profiles.items():
        assert v['eligible'] and v['id']==k and v['actor_id']==index['actors'][k]
        for field,datum in v.items():
            orig=reg[k] if field in {'body','facial','registration'}else catalog[k]
            assert orig[field]==datum,(k,field)
        assert (k in dep['roots'])==('body' in v and 'facial' in v)
    slots=Counter()
    actual={}
    counts=defaultdict(Counter)
    coverage=defaultdict(lambda:defaultdict(set))
    samples={}
    table={s:load(out/(f+'.json'))for s,f in index['chapters'].items()}
    for src,page in table.items():
        for scene,rows in page['scenes'].items():
            for site,use,role,slot in rows:
                entry=page['views'][slot]
                q=dict(source=src,scene=scene,site=site,use_id=use,role=role,asset_key=entry[1])
                signature=small(q)
                assert signature not in actual
                actual[signature]=(slot,entry)
    pending=set(actual)
    for s in lines(C/'references.jsonl.gz'):
        r=formal[s['id']]
        if r['kind']!='portrait':continue
        key=small(s['request'])
        if r['id'] not in pict:
            assert key not in actual
            continue
        pending.remove(key)
        slot,view=actual[key]
        source=r['source']
        face=s['request']['role']=='synchronized_face_crop'
        proof=proofs[r['id']+('/face'if face else '')]
        assert proof['slot']==slot and proof['source']==source and proof['id']==view[0]
        assert proof['member'] in r['raw_membership'] and aliases[proof['member']]==view[0]
        assert view[1]==s['request']['asset_key'] and view[11]==face
        kind,size,rect,tf=projection(r,face)
        assert view[6]==kind and view[2]==size and view[8]==rect
        assert view[4]==r['geometry']['native_size'] and view[7]==r['parts'][0]['raster_size']
        assert (view[5],view[10])==anchor(r)
        if view[12]:
            assert view[12]==s['meta']['r16']['recipe'] and view[13]==s['meta']['r16']['original_sha256']
        if not face:
            item=profiles[view[0]]
            assert item['character_id']==r['character_id']
            assert item['body']['size']==item['size'] and item['actor']==reg[view[0]]['actor']
            tr=view[3]
            assert list(combine(view[9],tf))==tr
            for p in [item['body']['head'],item['body']['neck'],item['body']['pivot'],*item['body']['shoulders']]:
                # Validate signed translation and both affine directions in the final viewport.
                for axis in range(2):
                    w=(p[axis]*view[9][axis]+view[9][axis+2]-rect[axis])*size[axis]/rect[axis+2]
                    assert abs((w-tr[axis+2])/tr[axis]-p[axis])<1e-7
            coverage[source]['whole_actor_ids'].add(view[0])
            coverage[source]['headline_asset_keys'].add(view[1])
        coverage[source]['selection_scenes'].add(s['request']['scene'])
        coverage[source]['recipes'].add(r['id'])
        counts[source][kind]+=1
        samples.setdefault(source+'/'+kind,dict(request=s['request'],size=view[2],transform=view[3],id=view[0],face_only=face))
        slots[source,slot]+=1
    assert not pending and len(actual)==24715 and len(slots)==sum(len(x['views'])for x in table.values())
    for l in legacy_data:
        if l.get('withheld'):continue
        identity,k=leg[l['record']]
        ref=l['reference']
        src=ref['source']
        if k:
            proof=l['actor_recipe']
            lookup=small([proof['scene'],proof['step'],proof['product_asset']])
            item=table[src]['products'][lookup]
            assert item[0]==identity and item[1]==proof and item[3]==l['geometry']
            counts[src]['product']+=1
        else:
            digest=l['parts']['main']['sha256']
            uri='res://media/'+digest[:2]+'/'+digest+'.png'
            assert index['art'][uri]==identity and identity in table[src]['media'][ref['scene']]
            counts[src]['legacy_file']+=1
        assert profiles[identity]['size']==l['geometry']['raster_size']
        coverage[src]['legacy_ids'].add(identity)
        coverage[src]['legacy_scenes'].add(ref['scene'])
    assert len(leg)==23761
    seen=load(II/'physical.json')
    for row in pict.values():
        for part in row['parts']:
            path=L/part['path']
            key=path.relative_to(root).as_posix()
            if key not in seen:
                assert sha(path)==part['sha256']
                seen[key]=part['sha256']
            assert seen[key]==part['sha256'] and path.stat().st_size==part['bytes']
    for key in profiles:
        subj=art[key]
        for part in subj.get('parts',[subj]):
            path=root/part['file']
            relative=path.relative_to(root).as_posix()
            if relative not in seen:seen[relative]=sha(path)
            assert seen[relative]==part['sha256']
    paths=(FI/'production.txt').read_text(encoding='utf8').splitlines()
    assert len(paths)==len(set(paths))==43
    files={p:sha(FI/'project'/p)for p in paths}
    assert set(files)=={p.relative_to(FI/'project').as_posix()for p in (FI/'project').rglob('*')if p.is_file()}
    summary=dict(base_pck=load(I/'base/root.json')['Wingless.pck']['sha256'],physical_paths=len(seen),
        physical_sha_count=len(set(seen.values())),roots=len(dep['roots']),support=len(dep['support']),parts=len(dep['files']),
        actor_profiles=len(profiles),actor_ids=sorted(set(index['actors'].values())),live_controls=doc['dispatch'],
        approved_views=doc['views'],coverage={k:{n:len(w)for n,w in sorted(v.items())}for k,v in coverage.items()},
        per_source=counts,legacy_scene_media=sum(len(ids)for t in table.values()for ids in t['media'].values()),
        key_count=len(actual),masks=[i for i in dep['roots']if not reg[i]['facial'].get('mouth')],
        dependencies={name:sum(name in a for a in dep['links'].values()) for name in ('cover','lids','speech')},
        measured=max(v['error'][0]for v in selection.values()),face_max=max(v['error'][2]for v in selection.values()),
        files=files,bytes=sum((FI/'project'/p).stat().st_size for p in paths),
        sample_signatures={f:sha(II/f)for f in ['physical.json','samples.json','refined.json','source.json','attribution.json','dependencies.json']})
    write(II/'probes.json',samples)
    write(II/'checked-paths.json',seen)
    write(II/'report.json',summary)
    print({k:summary[k]for k in ['physical_paths','physical_sha_count','actor_profiles','key_count','legacy_scene_media','masks','bytes']})
    print(sha(II/'report.json'))
if __name__=='__main__':audit()
