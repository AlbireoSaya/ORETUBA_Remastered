"""Recompute the runtime reads from identity profiles, #43 and actor requests. No game, previews or saved art."""
from collections import Counter
from io import BytesIO
import argparse
import json
import math
import os
import zlib
import pack02 as b
from pack02 import OUT,CAND,SEAL,HERE,ID,DEST,TEMP,read,digest,encode,ensure,BUNDLE,sha_file,p
from verify import original_rect,verified_block,f32,request_box,verify_title
from archive01 import reopen

R03='57f0908fd8831b31a82073a40720a6dcc5491cc388dae76c2f28d386ef13e6bb'
APP='89d1c1184832ccc80b9e0ad619e7675768a169bd3a5abbea4d67efb844cd425e'
AE=TEMP.parent/'actors/r05dev/project/motion/faces'

def profiles():
    f=SEAL.with_name('r03.json')
    ensure(sha_file(f)==R03,'identity r03')
    a,c=(read(x)['files'] for x in (SEAL,f))
    otv='motion/identity/source-OTV.json'
    ensure(a.keys()==c.keys() and [key for key in a if a[key]!=c[key]]==[otv],'unrelated identity drift')
    ensure(sha_file(HERE.parent/'identity/history/r02/project'/otv)==a[otv]['sha256'],'old OTV')
    out={}
    for k,t in c.items():
        src=HERE.parent/'identity/project'/k
        if not src.is_file() or sha_file(src)!=t['sha256']:
            src=HERE.parent/'identity/history/r03/project'/k
        ensure(sha_file(src)==t['sha256'],k)
        if '/profile-'in k:
            entries=read(src)
            ensure(not out.keys()&entries.keys(),'duplicate actor')
            out.update(entries)
    for name,h in [('companion.gd',APP),('lids.json',sha_file(p.FACES/'lids.json')),('joins.json',sha_file(p.FACES/'joins.json'))]:
        ensure(any(path.is_file() and sha_file(path)==h for path in
                   [AE/name,HERE.parent/'actors/project/motion/faces'/name]),'actors mismatch '+name)
    return out

def actual(owner,kind,pair,face,speech,total,donor):
    if kind in ('crown','mouth'):
        return request_box(owner,kind,pair,face,speech,total)
    zoom=pair[1]
    offset=list(map(f32,pair[2:4]))
    if kind=='cover':
        if owner in ('portrait:asu01','portrait:asu01g','portrait:yuu02'):
            if owner=='portrait:yuu02':
                factor=0.83364073836
                translation=(-667.39420995,22.58324424)
                ensure((pair[0],donor)==('portrait:yuu02m','portrait:yuu02a'),'YUU')
            else:
                factor=1.1784034
                translation=(857.5630568,102.1105)
                ensure((pair[0],donor)==('portrait:asu01n','portrait:asu01a'),'ASU')
            zoom*=factor
            offset=[f32(f32(q*f32(factor))+f32(t))for q,t in zip(offset,translation)]
        elif pair[0] in ('portrait:asu_b15l','portrait:asu_d30x','portrait:asu_d15x'):
            offset[1]=f32(offset[1]-.5)
    rect=None
    for eye in face['eyes']:
        if not eye.get('visible'):
            continue
        v=eye['rect']
        pos=[f32(f32(f32(v[i])*f32(zoom))+offset[i])for i in range(2)]
        ext=[f32(f32(q)*f32(zoom))for q in v[2:]]
        grow=(.71 if owner.startswith('portrait:kaz04') else .32)*max(ext)+3.
        if kind=='cover':
            ensure(all(0<=pos[i]<f32(pos[i]+ext[i])<=total[i] for i in range(2)),'original limits')
            grow=max(v[2:])*zoom*.39+3.
            ext[1]=f32(ext[1]*.56)
        g=f32(grow)
        lo=[f32(q-g)for q in pos]
        size=[f32(q+2*g)for q in ext]
        if rect:
            hi=[max(f32(lo[i]+size[i]),f32(rect[0][i]+rect[1][i]))for i in range(2)]
            lo=[min(lo[i],rect[0][i])for i in range(2)]
            size=[f32(hi[i]-lo[i])for i in range(2)]
        rect=(lo,size)
    ensure(rect,owner)
    a=[math.floor(q)for q in rect[0]]
    end=[min(total[i],a[i]+math.ceil(rect[1][i])+1) for i in range(2)]
    a=[max(0,q)for q in a]
    return a+[end[i]-a[i] for i in range(2)]

def source_bytes(stream,db,row,box):
    from PIL import Image
    import numpy as np
    width,height=row['size']
    full=np.empty((height,width,4),dtype=np.uint8)
    for j,part in enumerate(row.get('parts',[row])):
        offset,n,w,h,local,ids=db['items'][part['file']]
        ensure(part['eligible'] and part['id']in ids and [w,h]==part['size'] and (j or row['size']==part['size']),'part')
        if local:
            ensure(local in ('res://art/actor/face/asu02.png','res://art/actor/face/asu02j.png'),'local')
            raw=(p.PROJECT/local[6:]).read_bytes()
        else:
            stream.seek(offset)
            raw=stream.read(n)
        ensure(digest(raw)==part['sha256'] and len(raw)==n,'source pin')
        x,y=part.get('offset',[0,0])
        with Image.open(BytesIO(raw),formats=['PNG'])as im:
            ensure(im.mode=='RGBA' and im.size==(w,h),'format')
            full[y:y+h,x:x+w]=np.asarray(im)
    x,y,w,h=box
    return full[y:y+h,x:x+w].tobytes()

def negative(rows,lids,joins):
    count=0
    for k in [*b.SPECIAL,*sorted(b.HALF)]:
        spec=joins[k]['cover']
        pair=lids[k]
        peer,peer_pin,own_pin,ref=spec
        other='portrait:yuu02a' if k=='portrait:yuu02' else 'portrait:asu01a'
        bad='portrait:asu01c' if k!='portrait:yuu02' else 'portrait:yuu02c'
        tests=[(k,rows,[peer,'f'*64,own_pin,ref],pair),
               (k,rows,[peer,peer_pin,'0'*64,ref],pair),
               (k,rows,spec,[other,*pair[1:]]),
               (k,{**rows,peer:{**rows[peer],'actor_id':'unknown'}},spec,pair),
               (bad,{**rows,bad:{**rows[k],'id':bad}},spec,pair)]
        if k in b.SPECIAL:
            tests.extend([(k,{**rows,ref:{**rows[ref],'sha256':'0'*64}},spec,pair),
                          (k,{**rows,bad:{**rows[peer],'id':bad}},[bad,*spec[1:]],pair)])
        for args in tests:
            try:b.cover_map(*args)
            except ValueError:count+=1
            else:raise ValueError('accepted defect '+k)
    return count

def verify(live=False):
    names=b.lock()
    oldfiles=reopen()
    old=json.loads(oldfiles['project/motion/resources/index.json'])
    folder=DEST if live else CAND
    index=(folder/'index.json').read_bytes()
    table=json.loads(index)
    data=(OUT/BUNDLE).read_bytes()
    pack=read(OUT/'pack.json')
    impact=read(OUT/'impact.json')
    win=read(OUT/'windows.json')
    contract=(folder/'contract.gd').read_text('utf8')
    header=b'WMOTION1'+bytes.fromhex(digest(index))
    ensure(names==pack['inputs'] and digest(index)==pack['index_sha256'] and digest(data)==pack['bundle_sha256']
           and len(data)==pack['bundle_bytes'] and data[:40]==header and table['v']==1 and
           'INDEX_SHA := "'+digest(index)+'"' in contract and 'BYTE_LENGTH := '+str(len(data))in contract,'contract')
    m=profiles()
    approved=read(ID)
    ensure(len(m)==1340 and m.keys()==table['sizes'].keys() and set(approved['roots'])|set(approved['support'])==set(m),'identity')
    cat=read(p.MOTION/'catalog/index.json')
    for row in cat['portraits']:
        if row['id']in m:
            x=m[row['id']]
            ensure(x['eligible'] is True and table['sizes'][row['id']]==x['size'] and
                   all(row.get(k)==x.get(k)for k in ('actor_id','id','size','sha256','recipe_id','file','parts','outfit')),row['id'])
    cg={r['id']:r['sha256']for r in cat['cg']}
    expect={k:x['sha256']for k,x in m.items()if 'sha256'in x}
    ensure(len(cg)==242 and table['refs']=={**cg,**expect} and not set(cg.values())&set(table['images']),'refs')
    ensure(table['images']==old['images'] and table['art']==old['art'],'titles')
    peak=verify_title(table)
    blocks=set()
    for sha,(typ,n,w,h,off) in table['images'].items():
        if typ:
            ensure(off==0 and sha_file(p.FORMAL/p.LOOKUPS[typ].format(sha[:2],sha))==sha,'native')
        else:blocks.add((off,n,sha))
    for spec in table['regions'].values():
        blocks.add(tuple(spec[6:]))
    cursor=40
    for block in sorted(blocks):
        ensure(block[0]==cursor and verified_block(data,header,len(data),*block),'unregistered or damaged block')
        cursor+=block[1]
    ensure(cursor==len(data) and len(blocks)==pack['packed_units'],'payload end')
    off,n,h=min(blocks)
    old_header=p.MAGIC+bytes.fromhex(digest(oldfiles['project/motion/resources/index.json']))
    ensure(all(verified_block(*args) is None for args in [(b'',header,len(data),off,n,h),
           (data,old_header,len(data),off,n,h),(data,header,len(data)-1,off,n,h),
           (data,header,len(data),39,n,h),(data,header,len(data),off,n,'0'*64)]),'bad containers')
    lids,joins,speech=(read(p.FACES/name)for name in ('lids.json','joins.json','speech.json'))
    req={(k,{'speech':'mouth','lids':'lid','cover':'cover'}[role],donor)
        for k,v in approved['links'].items()for role,donor in v.items()}|{(k,'crown',k)for k in p.CROWNS}
    requests={(k,role,donor):r for donor,uses in win.items()for k,role,r in uses}
    ensure(req==requests.keys() and len(req)==sum(map(len,win.values()))==1731 and
           win.keys()==table['regions'].keys(),'scope')
    exceptions={}
    old_miss=Counter()
    for key,kind,donor in sorted(req):
        row=m[donor]
        spec=table['regions'][donor]
        ensure(m[key]['actor_id']==row['actor_id']and spec[:2]==[p.token(row),int('recipe_id'in row)],key+' token')
        box=actual(key,kind,lids.get(key),m[key].get('facial'),speech.get(donor),row['size'],donor)
        l,t,r,d=requests[key,kind,donor]
        ensure(original_rect([0,0,l,t,r-l,d-t],box) and original_rect(spec,box),key+' runtime box')
        if kind=='cover' and (key in b.SPECIAL or key in b.HALF):
            exceptions[key]=dict(donor=donor,box=box,xyxy=[l,t,r,d])
        if donor not in old['regions']:old_miss['absent']+=1
        elif not original_rect(old['regions'][donor],box):old_miss['outside']+=1
    db=read(p.MOTION/'asset_map.json')
    unchanged=checked=0
    with p.SOURCE.open('rb') as stream:
        for key,spec in table['regions'].items():
            x,y,w,h,o,n,sha=spec[2:]
            ensure(original_rect([0,0,0,0,*m[key]['size']],(x,y,w,h)) and
                   spec[2:6]==p.envelope(win[key]),'outside donor')
            for bad in [(x,y,0,1),(x,y,1,-1),(x-1,y,w,h),(x,y+1,w,h),(x,y,w+1,h)]:
                ensure(not original_rect(spec,bad),'bad region')
            raw=zlib.decompress(data[o:o+n])
            ensure(len(raw)==w*h*4,'stride')
            if key in impact['by_mode']['reused']:
                before=old['regions'][key]
                ensure(before[:6]==spec[:6] and before[7:]==spec[7:],'old block')
                unchanged+=len(raw)
            else:
                ensure(raw==source_bytes(stream,db,m[key],spec[2:6]),key+' pixels')
                checked+=len(raw)
    ensure(unchanged+checked==pack['region_bytes_raw'],'sum')
    bad=negative(m,lids,joins)
    for rel in ('motion/resources.gd','motion/asset_io.gd'):
        ensure((HERE/'project'/rel).read_bytes()==oldfiles['project/'+rel],rel)
    return dict(identity_r03=R03,actor_companion=APP,index=digest(index),bundle=digest(data),
        pack=sha_file(OUT/'pack.json'),windows=sha_file(OUT/'windows.json'),impact=sha_file(OUT/'impact.json'),
        actual_uses=len(req),old_actual_miss=dict(old_miss),changed_samples_rgba=checked,
        signed_reused_rgba=unchanged,special=exceptions,blocks=len(blocks),title_peak_bytes=peak,
        regions=len(win),negative_containers=5,negative_rectangles=len(win)*5,negative_cover=bad,engine_tested=False)

def stage():
    candidate=verify()
    ensure(not (HERE/'seals/r02.json').exists() and not (OUT/'selftest.json').exists(),'frozen')
    old=reopen()
    names=['index.json','contract.gd']
    for name in names:
        path=DEST/name
        ensure(path.resolve(strict=True)==path and path.stat().st_nlink==1 and
               path.read_bytes()==old['project/motion/resources/'+name],'r01 moved')
    for name in names:
        tmp=OUT/('ready-'+name)
        with tmp.open('xb')as f:
            f.write((CAND/name).read_bytes())
        os.replace(tmp,DEST/name)
    ensure(candidate==verify(True),'staged bytes')
    with (OUT/'selftest.json').open('xb')as f:
        f.write(encode(candidate))
    return candidate

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--stage',action='store_true')
    cli.add_argument('--snapshot',action='store_true')
    args=cli.parse_args()
    ensure(not(args.stage and args.snapshot),'one mode')
    check=stage()if args.stage else verify(not args.snapshot)
    ensure(read(OUT/'selftest.json')==check,'receipt')
    print('verified',check['actual_uses'],check['regions'],check['bundle'],sha_file(OUT/'selftest.json'))
