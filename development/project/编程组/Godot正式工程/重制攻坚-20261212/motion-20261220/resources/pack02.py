"""Build a separate r02 sidecar from signed r01 blocks and #43 donor data only."""
from collections import defaultdict, Counter
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import zlib
import archive01
import pack as p
from pack import HERE,TEMP,FIX,MOTION,FACES,CROWNS,BUNDLE,DEST,ensure,digest,encode,token,read
from verify import sha_file

OUT=TEMP/'r02'
CAND=OUT/'project/motion/resources'
ID=TEMP.parent/'identity/dependencies-r02.json'
ISSUE=archive01.EYES/'full02.json'
SEAL=HERE.parent/'identity/seals/r02.json'
PINS={
    archive01.ARCHIVE:'c3fdaf79d8559f01320ebc6175244a8b7dd90cb1ab00b5256a247547e8dfcbba',
    ISSUE:'0c8d071693eb677066753953e57d1ec454ceb033ef079738b67205bd6b1487a6',
    ISSUE.with_name('full02-installed.json'):'d0609143bc8861692ef7d010922e4a76db5a6030d507dbebc8fc02e27dc94644',
    ID:'4192f3e76d9f5e840555f089b71d704c2ae33f6e686ecb13be7e23d2799c911b',
    SEAL:'26cd1f27a3c14bf07c055ceb3eb06d914c918b51dce2eeae31452a59c01e828f',
    HERE.parent/'reviews/identity-r02.md':'09d869aa2d4c6070c489354bb3f600cfbe3c42508b0d669fcdab3583c9f7d55f'
}
CROSS={
    ('portrait:asu01n','portrait:asu01a'):(('portrait:asu01','portrait:asu01g'),
        '790a04ddbfa6f477ac65a3155f7cb6c40d1be69f92eeec643978948dbc8c479b',
        'e29672bca394d99b519ef369cc7d1eb8fceeab28564b1a2d56610c3786c2900e',
        1.1784034,857.5630568,102.1105),
    ('portrait:yuu02m','portrait:yuu02a'):(('portrait:yuu02',),
        '336413bcab807feeadfa31aefb8413628fedc5eddafbafaad4130678cd755cdf',
        '4ff053228fa8e55ddf883107916cde700f77d44fc7da1698b1d259f190879183',
        0.83364073836,-667.39420995,22.58324424)
}
SPECIAL={'portrait:asu01':[1105,344,1425,472],'portrait:asu01g':[1105,352,1414,476],
         'portrait:yuu02':[281,258,529,359]}
HALF={'portrait:asu_d11x','portrait:asu_d14x'}

def lock():
    for path,h in PINS.items():
        ensure(path.resolve(strict=True)==path and sha_file(path)==h,path.name)
    doc=read(ISSUE)
    applied=read(ISSUE.with_name('full02-installed.json'))
    ensure(applied['verified'] and applied['candidate']==PINS[ISSUE],'U activation')
    for name,r in doc['candidate'].items():
        ensure(sha_file(FIX.parent/name)==r['after']==applied['actual'][name],name)
    for name,h in doc['stationary'].items():
        ensure(sha_file(FACES/name)==h,name)
    inputs=p.snapshot()
    for name,h in read(TEMP/'pack.json')['inputs'].items():
        if inputs[name]!=h:
            row=doc['candidate']['motion/faces/'+Path(name).name]
            ensure(h==row['before'] and inputs[name]==row['after'],'unexpected input '+name)
    inputs['全量制作/speech/project/motion/portraits/index.json']=sha_file(FIX/'portraits/index.json')
    return inputs

def cover_map(key,rows,spec,pair):
    peer,peer_hash,owner_hash,ref=spec
    owner,a,b=rows[key],rows[ref],rows[peer]
    ensure(len(pair)==6 and pair[0]==ref and key==owner['id'] and peer==b['id'] and ref==a['id']
           and peer!=ref and owner['actor_id'] and owner['actor_id']==a['actor_id']==b['actor_id']
           and all(x['eligible'] is True for x in (owner,a,b)) and b.get('sha256')==peer_hash
           and token(owner)==owner_hash and len(peer_hash)==len(owner_hash)==64
           and all('眼镜' not in x['outfit'] for x in (owner,b)),key+' cover identity')
    scale,x,y=pair[1:4]
    if (ref,peer) in CROSS:
        owners,ref_pin,peer_pin,s,tx,ty=CROSS[ref,peer]
        ensure(key in owners and a.get('sha256')==ref_pin and peer_hash==peer_pin,key+' cross-canvas')
        scale,x,y=scale*s,x*s+tx,y*s+ty
    else:
        ensure(a['size']==b['size'],key+' canvas mismatch')
        if ref in ('portrait:asu_b15l','portrait:asu_d30x','portrait:asu_d15x'):
            if ref=='portrait:asu_d15x':
                ensure(key in HALF and peer=='portrait:asu_d02x',key+' d15x identity')
            y-=.5
    ensure(.47<=scale<=2.1 and math.isfinite(x) and math.isfinite(y),key+' mapping')
    return scale,x,y

def cover_box(key,face,rows,spec,pair):
    scale,x,y=cover_map(key,rows,spec,pair)
    width,height=rows[spec[0]]['size']
    rect=[]
    for eye in face['facial']['eyes']:
        if not eye.get('visible'):
            continue
        a,b,w,h=eye['rect']
        ensure(0<=a*scale+x<(a+w)*scale+x<=width and 0<=b*scale+y<(b+h)*scale+y<=height,
               key+' outside fringe')
        pad=max(w,h)*scale*.39+3.
        rect.append([a*scale+x-pad,b*scale+y-pad,(a+w)*scale+x+pad,(b+.56*h)*scale+y+pad])
    ensure(rect,key+' no eyes')
    return [math.floor(min(r[0]for r in rect))-2,math.floor(min(r[1]for r in rect))-2,
            math.ceil(max(r[2]for r in rect))+3,math.ceil(max(r[3]for r in rect))+3]

def closure():
    files=archive01.reopen()
    old=json.loads(files['project/motion/resources/index.json'])
    roots=read(ID)
    previous=json.loads(files['proof/dependencies.json'])
    ensure(roots['roots']==previous['roots'] and len(set(roots['roots']))==1310,'changed roots')
    cat=read(MOTION/'catalog/index.json')
    rows={r['id']:r for r in cat['portraits']}
    faces={r['id']:r for r in read(FIX/'portraits/index.json')['portraits']}
    parts={p['sha256']:p for k in roots['support'] for p in rows[k].get('parts',[rows[k]])}
    ensure(len(parts)==len(roots['files'])==243 and
           all(all(parts[t['sha256']][k]==v for k,v in t.items()) for t in roots['files']),'source closure')
    lids,joins,speech=(read(FACES/name)for name in ('lids.json','joins.json','speech.json'))
    win=defaultdict(list)
    changes=[k for k in roots['roots'] if previous['links'].get(k)!=roots['links'].get(k)]
    ensure(len(changes)==68,'link changes')
    def add(key,donor,kind,box):
        source=rows[key]
        row=rows[donor]
        ensure(row['eligible'] is True and source['eligible'] is True and source['actor_id']
               and source['actor_id']==row['actor_id'],key+' actor')
        w,h=row['size']
        clip=[max(0,box[0]),max(0,box[1]),min(box[2],w),min(box[3],h)]
        ensure(clip[0]<clip[2] and clip[1]<clip[3],key+' empty')
        win[donor].append([key,kind,clip])
    for key in roots['roots']:
        rel={}
        if key in lids:
            pair=lids[key]
            rel['lids']=pair[0]
            add(key,pair[0],'lid',p.bounds(faces[key],pair))
            join=joins.get(key)
            if isinstance(join,dict) and 'cover' in join:
                spec=join['cover']
                rel['cover']=spec[0]
                add(key,spec[0],'cover',cover_box(key,faces[key],rows,spec,pair))
        prof=speech.get(key,{})
        if prof.get('donor') and prof['kind']!='cavity':
            donor=prof['donor']
            rel['speech']=donor
            m=speech[donor]
            ensure(m['kind']=='cavity' and 'turn' not in m,key+' mouth')
            add(key,donor,'mouth',[math.floor(m['x'][0])-3,math.floor(min(m['upper']))-3,
                                   math.ceil(m['x'][1])+4,math.ceil(max(m['lower']))+4])
        ensure(rel==roots['links'].get(key,{}),key+' owner relations')
    ensure(set(win)==set(roots['support']) and len(win)==239,'donor closure')
    for key,(x,y,w,h) in CROWNS.items():
        add(key,key,'crown',[x,y,x+w,y+h])
    ensure(len(win)==242 and 'portrait:extra_asu_041_v358' not in win,'retired')
    failures={'missing':[],'short':[]}
    for k,uses in win.items():
        for owner,kind,r in uses:
            spec=old['regions'].get(k)
            if not spec:
                failures['missing'].append([owner,kind,k,r])
            elif not (spec[2]<=r[0] and spec[3]<=r[1] and r[2]<=spec[2]+spec[4] and r[3]<=spec[3]+spec[5]):
                failures['short'].append([owner,kind,k,r])
    cross={owner:r for k,uses in win.items()for owner,kind,r in uses
           if kind=='cover' and rows[k]['size']!=rows[lids[owner][0]]['size']}
    half={owner:r for uses in win.values()for owner,kind,r in uses
          if kind=='cover' and lids[owner][0]=='portrait:asu_d15x'}
    ensure(cross==SPECIAL and set(half)==HALF,'#43 exceptional windows')
    ensure([(len(set(t[2]for t in v)),len(v))for v in failures.values()]==[(10,32),(18,32)],'legacy donor/use counts')
    return old,rows,win,dict(legacy=failures,cross=cross,half=half,changes=changes)

def slice_old(spec,rect,block):
    x,y,w,h=rect
    left,top,width,height=spec[2:6]
    ensure(left<=x and top<=y and x+w<=left+width and y+h<=top+height,'subregion')
    rgba=zlib.decompress(block)
    ensure(len(rgba)==width*height*4,'old rgba')
    return b''.join(rgba[i:i+4*w]for i in (((r-top)*width+x-left)*4 for r in range(y,y+h)))

def generate():
    names=lock()
    old,rows,win,change=closure()
    base=read(TEMP/'pack.json')
    original=archive01.SIDECAR.read_bytes()
    ensure(digest(original)==base['bundle_sha256'] and original[:40]==p.MAGIC+bytes.fromhex(base['index_sha256']),'r01')
    start=min(s[6]for s in old['regions'].values())
    ensure(start==40+base['bytes_by_kind']['title']+base['bytes_by_kind']['face'],'old images')
    body=bytearray(original[40:start])
    table={k:old[k] for k in ('art','images','v')}
    db=read(MOTION/'asset_map.json')
    cat=read(MOTION/'catalog/index.json')
    refs={r['id']:r['sha256']for r in cat['cg'] if r['eligible'] is True}
    ensure(len(refs)==242 and all(old['refs'][k]==h and h not in table['images']for k,h in refs.items()),'event identities')
    scope=set(read(ID)['roots'])|set(win)
    table['sizes']={k:rows[k]['size'] for k in scope}
    refs.update({k:rows[k]['sha256']for k in scope if 'sha256'in rows[k]})
    ensure('portrait:extra_asu_041_v358' not in scope and len(scope)==1340,'scope')
    table['refs']=refs
    table['regions']=regions={}
    storage={}
    modes=defaultdict(list)
    with p.SOURCE.open('rb')as stream:
        ensure(p.SOURCE.stat().st_size==db['bytes']==base['trial_bytes'] and stream.read(8)==b'AWINGS01'
               and stream.read(32).hex()==db['identity']==base['trial_identity'],'trial')
        for key in sorted(win):
            row=rows[key]
            rect=p.envelope(win[key])
            prior=old['regions'].get(key)
            if prior:
                ensure(prior[0]==token(row) and old['sizes'][key]==row['size'],'r01 id')
                off,n,h=prior[6:]
                block=original[off:off+n]
                ensure(digest(block)==h,key+' r01 block')
            if prior and prior[2:6]==rect:
                mode='reused'
            else:
                if prior and prior[2]<=rect[0] and prior[3]<=rect[1] and all(
                        rect[i]+rect[i+2]<=prior[i+2]+prior[i+4] for i in (0,1)):
                    raw=slice_old(prior,rect,block)
                    mode='narrowed'
                else:
                    raw=p.strip(stream,db,row,rect)
                    mode='expanded' if prior else 'new'
                ensure(len(raw)==rect[2]*rect[3]*4 and 0<len(raw)<=2*1024*1024,key+' bytes')
                block=zlib.compress(raw,6)
                ensure(zlib.decompress(block)==raw,'round trip')
            modes[mode].append(key)
            sha=digest(block)
            if sha not in storage:
                storage[sha]=40+len(body)
                body.extend(block)
            regions[key]=[token(row),int('recipe_id'in row),*rect,storage[sha],len(block),sha]
    ensure(lock()==names and len(regions)==242 and len(modes['reused'])==210,'inputs moved')
    index=encode(table)
    bundle=p.MAGIC+hashlib.sha256(index).digest()+body
    ensure(len(bundle)<128*1024**2 and len(index)<=1024**2,'resource limit')
    gd=('# Generated by pack02.py from the exact logical catalogues and signed pixel windows.\n'
        'extends RefCounted\nconst INDEX_SHA := "'+digest(index)+'"\nconst BYTE_LENGTH := '+str(len(bundle))+'\n')
    summary=dict(base)
    summary.update(inputs=names,dependency=ID.name,dependency_sha256=PINS[ID],index_bytes=len(index),
        index_sha256=digest(index),bundle_bytes=len(bundle),bundle_sha256=digest(bundle),
        bytes_by_kind={**base['bytes_by_kind'],'strip':len(bundle)-start},regions=len(regions),
        uses=dict(Counter(u[1]for uses in win.values()for u in uses)),
        region_bytes_raw=sum(v[4]*v[5]*4 for v in regions.values()),region_max=max(v[4]*v[5]*4 for v in regions.values()),
        packed_units=summary['external']+len(storage),recipes=sum(v[1]for v in regions.values()),lookup_ids=len(refs),
        provenance={f.relative_to(p.ROOT).as_posix():h for f,h in PINS.items()},
        archive=archive01.SEAL,reused_payload_bytes=start-40+sum({regions[k][8]:regions[k][7]for k in modes['reused']}.values()),
        modes={k:len(v)for k,v in modes.items()})
    change.update(by_mode=modes,retired=sorted(old['regions'].keys()-regions.keys()),
                  removed_ids=sorted(old['sizes'].keys()-scope),added_ids=sorted(scope-old['sizes'].keys()))
    return {OUT/BUNDLE:bundle,CAND/'index.json':index,CAND/'contract.gd':gd.encode(),
            OUT/'pack.json':encode(summary),OUT/'windows.json':encode(win),OUT/'impact.json':encode(change)}

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--write',action='store_true')
    args=cli.parse_args()
    generated=generate()
    if args.write:
        ensure(not any(path.exists() for path in generated),'refuse overwrite')
        for path,buf in generated.items():
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb')as f:
                f.write(buf)
    else:
        for path,buf in generated.items():
            ensure(sha_file(path)==digest(buf),'unstable '+path.name)
    summary=json.loads(generated[OUT/'pack.json'])
    print(json.dumps({k:summary[k]for k in ('bundle_bytes','bundle_sha256','index_sha256','modes','uses','reused_payload_bytes','region_max')}))
