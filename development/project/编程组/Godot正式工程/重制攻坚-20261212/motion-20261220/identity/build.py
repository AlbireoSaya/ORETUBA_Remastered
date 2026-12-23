"""Emit reference-only identity tables under this module. No art is copied."""
from proof import *
out=FI/'project/motion/identity'
def anchor(r):
    g=r['geometry']
    if 'native_origin' in g:return g['native_origin'],'dispatch'
    coords={tuple(a['anchor']) for k in r['raw_membership'] for a in art[k].get('members',[]) if
            a.get('source')==r['source'] and a.get('asset_key')==r['asset_key'] and a.get('size')==g['native_size'] and a.get('anchor') is not None}
    if len(coords)==1:return list(coords.pop()),'member'
    return [],'stage'

def product():
    assert __debug__
    assert load(II/'source.json')['pins']==pin_source()
    mapping=assign()
    legacy=fallback_sources()
    roots={mapping[k]['id'] for k,r in pict.items() if set(r['roles'])-{'synchronized_face_crop'}}|{i for i,v in legacy.values()}
    dep=dependencies(roots)
    dependencies_path = II/'dependencies.json'
    if not dependencies_path.exists():write(dependencies_path,dep)
    assert dep==load(dependencies_path)
    assert sha(dependencies_path)=='20dae97049a8b478db31e35185e1200fa69d9bb68f8f01b7e124a68e2fe8983a'
    assert len(roots)==1310 and all('portrait:'+i in roots for i in ('lr201','chi01','yuu02c','yuu02a'))
    approved=roots|set(dep['support'])
    actors=defaultdict(dict)
    index=dict(schema=1,actors={},art={},aliases={},chapters={})
    sources=defaultdict(lambda:dict(views=[],scenes=defaultdict(list),media=defaultdict(set),products={}))
    for i in sorted(approved):
        r=catalog[i]
        actor=r['actor_id']
        assert re.fullmatch('[a-z0-9_]+',actor)
        index['actors'][i]=actor
        for alias in r['alias_ids']:index['aliases'][alias]=i
        a=take(r,'actor','actor_id','character_id','size','file','bytes','sha256','parts','recipe_id','outfit','pose','pose_id','variant','camera','face','id','eligible','quality','source','asset_key')
        if i in roots:
            b=take(reg[i],'body','facial','registration')
            assert r['size']==b['body']['size'] and r['character_id']==reg[i]['character_id']
            a.update(b)
        actors[actor][i]=a
    for actor,table in actors.items():
        write(out/('profile-'+actor+'.json'),table)
    meta={}
    for k,r in sorted(pict.items()):
        x=mapping[k]
        i=x['id']
        table=sources[r['source']]
        assert x['error'][0]<14 and x['error'][2]<17,(k,x)
        marked={}
        for link in refs[k]:
            request=link['request']
            secondary=request['role']=='synchronized_face_crop'
            if secondary not in marked:
                pr=projection(r,secondary)
                assert pr,(k,r['asset_key'])
                kind,size,rect,wm=pr
                offset,anchor_source=anchor(r)
                transform=combine(x['master_transform'],wm)
                assert all(math.isfinite(y)for y in transform) and min(transform[:2])>0
                h=g=None
                if kind=='pc_r16':
                    h=link['meta']['r16']['recipe']
                    g=link['meta']['r16']['original_sha256']
                native=r['geometry']['native_size']
                if not secondary:
                    f=reg[i]['facial']
                    for part in [*f['eyes'],f.get('mouth')]:
                        if not part or not part.get('visible') or not part.get('rect'):continue
                        l,t,w,d=part['rect']
                        assert 0<=l*transform[0]+transform[2]<(l+w)*transform[0]+transform[2]<=size[0]
                        assert 0<=t*transform[1]+transform[3]<(t+d)*transform[1]+transform[3]<=size[1]
                slot=len(table['views'])
                table['views'].append([i,r['asset_key'],size,transform,native,offset,kind,r['parts'][0]['raster_size'],rect,x['master_transform'],anchor_source,secondary,h,g])
                marked[secondary]=slot
                meta[k+('/face'if secondary else '')]=dict(x,slot=slot,source=r['source'],kind=kind,origin_basis=anchor_source)
            slot=marked[secondary]
            if table['views'][slot][12]:
                assert link['meta']['r16']['original_sha256']==table['views'][slot][13]
            table['scenes'][request['scene']].append([request['site'],request['use_id'],request['role'],slot])
        assert marked
    for l in legacy_data:
        ref=l['reference']
        if l.get('withheld'):continue
        i,k=legacy[l['record']]
        table=sources[ref['source']]
        if k:
            assert mapping[k]['id']==i and mapping[k]['master_transform']==[1,1,0,0]
            row=l['actor_recipe']
            assert row['source']==ref['source'] and row['step']==ref['step_id'] and row['scene']==ref['scene']
            key=(row['scene'],row['step'],row['product_asset'])
            files={v:'res://media/'+a['sha256'][:2]+'/'+a['sha256']+'.png' for v,a in l['parts'].items()}
            pk=small(key)
            value=[i,row,files,l['geometry']]
            assert table['products'].get(pk,value)==value
            table['products'][pk]=value
        else:
            digest=l['parts']['main']['sha256']
            uri='res://media/'+digest[:2]+'/'+digest+'.png'
            assert index['art'].get(uri,i)==i
            index['art'][uri]=i
            table['media'][ref['scene']].add(i)
    for src,table in sources.items():
        index['chapters'][src]='source-'+src
        table['media']={k:sorted(v) for k,v in table['media'].items()}
        write(out/('source-'+src+'.json'),table)
    write(out/'index.json',index)
    write(II/'attribution.json',meta)
    listing=['motion/identity.gd']+['motion/identity/'+name+'.json' for name in ['index',*sorted(index['chapters'].values()),*('profile-'+a for a in sorted(actors))]]
    write(FI/'production.txt','\n'.join(listing))
    print(len(approved),len(actors),len(listing),sum(p.stat().st_size for p in out.glob('*.json')))
if __name__=='__main__':product()
