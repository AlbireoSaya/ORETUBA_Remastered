"""OT fallback projection inventory. Reads metadata only; never opens image files."""
from build import *
from collections import Counter,defaultdict
def j(p):return json.loads(p.read_bytes())
def scan():
    f=DATA
    root=f/'执行稿/r07'
    runs={s['scene']:s for s in j(root/'manifest.json')['scenes'] if s['source']=='OT'}
    assert len(runs)==413
    lib=f/'image-library'
    parts={o['sha256']:o for o in j(lib/'index.json')['objects']}
    media={o['scene']:o for o in j(f/'presentation-media-index-visual-v2.json')['scenes'] if o['source']=='OT'}
    covers={}
    for leaf in ('visual-chapter01-v2','ot-stage-v1','ot-stage-entry-cues-v1','ot-stage-span-cues-v1','ot-stage-cg-span-cues-v1','ot-approx-cues-v1'):
        p=f/('presentation-'+leaf+'.json')
        if not p.exists():continue
        for s in j(p)['scenes']:
            for tag in ['suppress','approx_suppress','span_suppress']:
                for row in s.get(tag,[]):
                    anchor=row if isinstance(row,str) else row['id']
                    assert anchor not in covers
                    covers[anchor]=leaf
    grid=defaultdict(set)
    for p in (lib/'scenes').glob('OT-*.json'):
        for v in j(p)['selections']:
            req=v['request'];ren=v.get('rendition') or {}
            if not req.get('asset_key','').startswith('OT:CHR.LPK/') or ren.get('operation')!='file':continue
            exact=(v.get('evidence') or {}).get('exact_gap_delta',{}).get('original_geometry',{})
            if exact:
                grid[ren['parts'][0]['sha256']].add((req['asset_key'][11:-4],*exact['native_origin'],*exact['native_size']))
    rows=[];moves=Counter()
    for scene,m in runs.items():
        b=(root/m['file']).read_bytes();assert sha(b)==m['sha256']
        rec=j(f/media[scene]['file']) if scene in media else []
        files={r['reference']['step_id']:r for r in rec if r.get('kind')=='image' and r.get('reason')=='explicit_product_fallback'}
        for step in json.loads(b)['steps']:
            cmd=step.get('command')
            idx=step['id'];args=step.get('args',{})
            if cmd in ('stage.sprite_move','stage.sprite_place'):
                moves[(cmd,covers.get(idx,'none'))]+=1
            if cmd!='stage.sprite_show':continue
            rect=args['rect'];canvas=args['canvas'];x,y,w,h=rect
            assert canvas==[1920,1080] and step['priority']=='production_fallback' and step['origin']['system']=='legacy_production'
            kind='screen' if rect==[0,0,1920,1080] else 'bottom' if y+h==1080 else 'independent'
            r=files.get(idx,{})
            path=r.get('files',{}).get('main','')
            prod=step.get('media',{}).get('product_asset','')
            key=prod.split('__')[-1].split('.')[0]
            if r:assert prod==r['reference']['product_asset']
            raster=r.get('geometry',{}).get('raster_size',[])
            d=Path(path).stem;obj=parts.get(d,{})
            if obj and (lib/obj['path']).is_file():bound='object'
            elif path and (f/path.removeprefix('res://')).is_file():bound='local'
            else:bound='unresolved'
            native=[v for v in sorted(grid[d]) if v[0]==key]
            cov=covers.get(idx,'none')
            if scene=='s01_14j1.sob' and idx.startswith('g08:ot_s01_14j1:stage[') and 2<=int(idx.split('[')[-1][:-1])<=28:
                assert cov=='none'
                cov='bridge'
            rows.append(dict(scene=scene,id=idx,cover=cov,rect=rect,kind=kind,key=key,slot=args['slot'],z=args.get('z'),op=args['operation'],
                keep=args.get('preserve_position',True),sha=d,raster=raster,bound=bound,native=native))
    return rows,moves
if __name__=='__main__':
    rows,moves=scan()
    print('total',len(rows), 'by shape',Counter(r['kind']for r in rows),'moves',moves)
    print('default',Counter((r['cover'],r['bound'])for r in rows))
    path=TMP.parent/'rows.json';path.write_bytes(json.dumps(rows,separators=(',',':')).encode())
