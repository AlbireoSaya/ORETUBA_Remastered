"""Read-only body audit. Supply the private runner label. No image is generated."""
from __future__ import annotations

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import hashlib
import json
import numpy as np

HERE = Path(__file__).resolve().parent
P = HERE.parents[2]
S = P.parent
T = P.parents[5] / '临时/Wingless-FullMotion-20261219'
PROOF = S / '证据/全量制作/候选-r2'
ROOT = T / 'speech/release'
BASE = '48496d9f2cec21dd6170de5977dfe3ac5897866ed390442343aa886e97b0e377'
PHASES = [.52,.85,.925,1.8,3.7,5.5]
BEFORE = 'a92e9993d3ce4c823803db4ee44506b69b93227ca99df8d9f9ed74f3e1763aa8'
AFTER = '07a75c33b2d1d952422f5fa2ec5c6da6a1d4c5c192742099219f527aee2905d9'
ORIGINAL = {'parts01','parts02','change01','peaks01','edges01','fitbase01'}
SCALES = {'portrait:'+k:z for z,ids in (
   (1092/1200,'men02 men02a men02b'),
   (1032/1210,'lr201d lr201f lr201g lr201h lr201i'),
   (1032/1228,'chi01d chi01e chi01f chi01g chi01h')) for k in ids.split()}
GRID = np.mgrid[9:1440:18,9:1080:18].reshape(2,-1).T


def sha(value):
    return hashlib.sha256(value if isinstance(value,bytes) else value.read_bytes()).hexdigest()


def read(f):
    return json.loads(f.read_text('utf8'))


def lines(f):
    with f.open(encoding='utf-8') as stream:
        for line in stream:
            yield json.loads(line)


def json_value(x):
    if isinstance(x,np.ndarray): return x.tolist()
    if isinstance(x,np.generic): return x.item()
    raise TypeError(type(x).__name__)


def scalar(x):
    return float(np.round(float(x),6))


def length(v):
    return np.sqrt((v*v).sum(axis=-1))


def frame_span(points):
    if not len(points): return 0.
    return scalar(np.max(length(points[:,None,...]-points[None,:,...])))


def roster():
    freeze=PROOF/'运行清单.sha256'
    assert sha(freeze)==BASE
    saved={k:v for v,k in (s.split('  ',1) for s in freeze.read_text('utf-8-sig').splitlines())}
    configs=[]
    for key in ('catalog','portraits'):
        name='project/motion/'+key+'/index.json'
        f=S/name
        if sha(f)!=saved[name]:f=T/'release/segments'/(saved[name]+'.json')
        assert sha(f)==saved[name],name
        entries=read(f)['portraits']
        assert all(e['eligible'] is True for e in entries)
        configs.append({e['id']:e for e in entries})
        assert len(configs[-1])==len(entries)==1667
    rows,profiles=configs
    assert rows.keys()==profiles.keys()
    for k,r in rows.items():
        p=profiles[k]
        b=p['body']
        assert r['size']==b['size'] and r['actor_id']==p['character_id']
        assert all(r[f]==p[f] for f in ('id','outfit','pose_id','camera'))
        assert b['scale']>0 and b['head'][1]<b['neck'][1]<b['waist'][1]
        assert b['shoulders'][0][0]<b['shoulders'][1][0] and len(b['bounds'])==4
        for hand in b['hands']:
            assert min(hand['radius'])>0 and hand['bind'] in ('waist','head','fixed','body')
            assert all(0<=a<=total for a,total in zip(hand['center'],b['size']))
        for strip in b['cloth']+b['hair']:
            assert strip['width']>0 and strip['root']!=strip['tip']
        if not r.get('file'):
            assert r['parts'] and r['recipe_id'] and r['parts'][0]['size']==r['size']
            for i,part in enumerate(r['parts']):
                assert part['eligible'] is True and part['op']==('replace' if i else 'base')
                assert all(0<=a<a+b<=total for a,b,total in zip(part['offset'],part['size'],r['size']))
    return rows, profiles, saved


def prior(rows):
    info=PROOF/'总表.json'
    assert sha(info)==sha(T/'release/direct-r1h.json')
    result={}
    for label, group in read(info)['groups'].items():
        if group['kind']!='portraits': continue
        screen=T/'release'/label/'screen.jsonl'
        assert sha(screen)==group['screen_sha256'] and not group['failures'] and group['freed']
        for rec in lines(screen):
            k=rec['id']
            if k in group.get('replaced_by_later',[]): continue
            assert k not in result and k in rows and not rec['failure']
            m=rec['geometry']
            assert m['ok'] and m['area_min']>0 and m['anchor_delta_px']<.001
            assert rec['first']!=rec['second'] and rec['mode']=='dynamic'
            result[k]=(label,m)
    assert result.keys()==rows.keys()
    return result


def receipt(label, which, saved):
    assert Path(label).name==label and label not in ('.','..')
    path=ROOT/label
    receipt=read(path/'actual.json')
    result=read(path/'result.json')
    launch=read(path/'launch.json')
    probe=read(path/'probe.json')
    term=result['terminal']
    assert not probe['errors'] and not result['errors'] and term['returncode']==0
    assert term['desktop_mode']=='private' and term['desktop_closed'] and term['cleanup_ok'] and not term['timed_out']
    assert result['source_unchanged'] and launch['before']==result['after']
    assert receipt['helpers']['inspection/body/'+which+'.gd']==sha(HERE/(which+'.gd'))
    assert receipt['assets']=='71d82b586f758500b7b6f02e4d8e7ba9fc157e43a30020e8b9df0c9e876dcd84'
    runtime=result['after']
    # Each signed run stays bound to exactly the two actor sources used by the
    # runner. A later working copy must never invalidate or authorize old data.
    old='4fd365caeedfdeabddbb962622d7f2feb58ab4375499d3a1a6a8e7b52fe36edc'
    new='d18a62087f7a3efc9f84565d84e237b9ccdb5bb04605fab163999fe0d7d10ea8'
    paint='421c0e78f678a0c3ab54ba33f6b7c2a8ebc0d20e590009afdd2ffc766f5f8a07'
    trial=T/'speech/inspection/body'
    assert sha(HERE/'base-4fd365ca.gd.txt')==old
    assert sha(HERE/'base-e323caf6.gdshader.txt')==saved['project/motion/actors/display.gdshader']
    assert sha(trial/'face02/slot.gd')==new and sha(trial/'face02/display.gdshader')==paint
    for key,h in saved.items():
        if not key.startswith(('project/motion/actors/','project/actor/rig/','project/motion.gd',
                               'project/motion/portraits/index.json','project/motion/catalog/index.json')):
            continue
        rel=key[len('project/'):]
        if rel=='motion/actors/stage.gd':
            h=sha(P/'speech/project'/rel)
            assert h=='892d6cb52dc2badc1461ce3832d9798db031d98685aff609197b83a19c03a2ef'
        if rel=='motion/actors/display.gdshader':
            if label in ('parts03','expression03'):
                h=paint
            elif label=='expression02':
                h=sha(trial/'face01/display.gdshader')
                assert h=='0c361a28329716f94c98d1ed007abd777fe946398052060f3a8224acaa67caec' 
        if rel=='motion/actors/slot.gd':
            if label in ORIGINAL:
                h=sha(HERE/'base-a92e9993.gd.txt')
                assert h==BEFORE
            elif label in ('fit02','retire01'):
                h=sha(HERE/'base-07a75c33.gd.txt')
                assert h==AFTER
            elif label in ('change02','change03','retire02','expression01','expression02'):
                h=old
            elif label in ('parts03','expression03'):
                h=new
            else:
                raise ValueError('No approved build for '+label)
        assert runtime[rel]==h,rel
    return path, probe


@lru_cache(maxsize=160)
def indices(cols,rows):
    a=np.arange((cols+1)*(rows+1),dtype='<i4').reshape(rows+1,cols+1)[:-1,:-1].ravel()
    return np.column_stack((a,a+1,a+cols+2,a,a+cols+2,a+cols+1)).reshape(-1,3)


def _pixel(v):
    return [round(float(q),2) for q in v]


class Mesh:
    def __init__(self,data,m,dy,body):
        cols,rows=m['cells']
        self.shape=rows+1,cols+1
        n=m['n']
        assert n==(rows+1)*(cols+1)
        self.ids=indices(cols,rows)
        assert self.ids.size==m['m'] and sha(self.ids.tobytes())==m['indices']
        def vectors(offset,digest):
            item=np.frombuffer(data,dtype='<f4',offset=offset,count=2*n).reshape(n,2)
            assert sha(item.tobytes())==digest and np.isfinite(item).all()
            return item.astype('f8')
        uv=vectors(m['uv_at'],m['uv'])
        assert uv.min()>=-1e-5 and uv.max()<=1+1e-5
        self.rest=uv*np.array(body['size'])
        self.points=np.stack([vectors(r['at'],r['sha']) for r in dy])
        self.alpha=np.frombuffer(data,dtype='u1',offset=m['alpha_at'],count=n)
        self.delta=self.points-self.rest[None,:,:]
        self.x=self.rest[:cols+1,0]
        self.y=self.rest[::cols+1,1]
        assert np.all(np.diff(self.x)>0) and np.all(np.diff(self.y)>0)
        assert np.allclose(self.rest.reshape(self.shape+(2,))[...,0],self.x[None,:])
        assert np.allclose(self.rest.reshape(self.shape+(2,))[...,1],self.y[:,None])
        self.z=m['z']
        self.body=body
        self.shift=np.array(m['mapped_pivot'])
        assert np.max(abs(self.shift+np.array(body['pivot'])*self.z-[720,1081]))<0.001
        assert abs(self.z-body['scale'])<1.e-6

    def project(self,xy):
        # Piecewise affine interpolation in the *rendered* triangles. Independent
        # of offset_at(), also valid on non-uniform mapped-sheet boundary cells.
        xy=np.atleast_2d(xy).astype(float)
        x,y=xy.T
        ix=np.clip(np.searchsorted(self.x,x,side='right')-1,0,len(self.x)-2)
        iy=np.clip(np.searchsorted(self.y,y,side='right')-1,0,len(self.y)-2)
        u=(x-self.x[ix])/(self.x[ix+1]-self.x[ix])
        v=(y-self.y[iy])/(self.y[iy+1]-self.y[iy])
        inside=(u>=-.0001)&(u<=1.0001)&(v>=-.0001)&(v<=1.0001)
        base=iy*len(self.x)+ix
        tri=np.column_stack((base,base+np.where(u>=v,1,len(self.x)),base+len(self.x)+1))
        w=np.column_stack((1-np.maximum(u,v),abs(u-v),np.minimum(u,v)))
        delta=np.einsum('tnij,ni->tnj',self.delta[:,tri,:],w)
        opacity=(self.alpha[tri]*w).sum(axis=1)
        return delta*self.z, inside, opacity

    def metrics(self):
        coords=self.points.reshape((len(PHASES),)+self.shape+(2,))
        dx=np.diff(coords,axis=2)/np.diff(self.x)[None,None,:,None]
        dy=np.diff(coords,axis=1)/np.diff(self.y)[None,:,None,None]
        # Triangle 0 = TL,TR,BR. Triangle 1 = TL,BR,BL.
        left=np.stack([dx[:,:-1],dx[:,1:]],axis=-2).reshape(len(PHASES),-1,2)
        down=np.stack([dy[:,:,1:],dy[:,:,:-1]],axis=-2).reshape(len(PHASES),-1,2)
        det=left[...,0]*down[...,1]-left[...,1]*down[...,0]
        trace=(left*left+down*down).sum(axis=-1)
        root=np.sqrt(np.clip(trace*trace-4*det*det,0,None))
        large=np.sqrt((trace+root)/2)
        small=det/large
        valid=np.isfinite(det).all() and det.min()>0
        assert valid, 'mesh fold'
        center=self.rest[self.ids].mean(axis=1)
        stage=center*self.z+self.shift
        ink=((self.alpha[self.ids]>=64).sum(axis=1)>=2)&((stage>0)&(stage<[1440,1080])).all(axis=1)
        assert ink.any()
        score=np.maximum(large-1,1-small)
        score[:,~ink]=-1
        t,i=np.unravel_index(np.argmax(score),score.shape)
        # Use the displacement across the shortest gap between two rendered
        # triangles as a local diagnostic only. It is not an aesthetic verdict.
        face=self.ids[i]
        span=self.delta[:,face]*self.z
        strain=length(span-np.roll(span,1,axis=1)).max()
        p=self.body
        joints=[p['head'],p['neck'],p['waist'],p['pivot'],*p['shoulders']]
        joint,inside,alpha=self.project(joints)
        visible_rest=self.rest*self.z+self.shift
        visible=(self.alpha>=64)&((visible_rest>=0)&(visible_rest<[1440,1080])).all(axis=1)
        swing=length(self.delta[:,visible])*self.z
        result=dict(vertices=len(self.rest),triangles=len(self.ids),ink_triangles=int(ink.sum()),
                    min_area=scalar(det.min()),max_area=scalar(det.max()),
                    ink_smin=scalar(small[:,ink].min()),ink_smax=scalar(large[:,ink].max()),
                    crest=dict(t=PHASES[t],at=_pixel(stage[i]),change=scalar(score[t,i]),
                               edge_px=scalar(strain),source=_pixel(center[i])),
                    motion_px=scalar(swing.max()),head_span=frame_span(joint[:,0]),neck_span=frame_span(joint[:,1]),
                    shoulder_span=frame_span(joint[:,4:6]),foot=scalar(length(joint[:,3]).max()) if inside[3] else None,
                    anchor_inside=inside.tolist(),hands=[],hair=[],cloth=[])
        unit=np.array([[0.,0.],[1,0],[-1,0],[0,1],[0,-1],[.7,.7],[-.7,.7],[.7,-.7],[-.7,-.7]])
        for hand in p['hands']:
            q=hand['center']+unit*np.array(hand['radius'])*.55
            d,ok,op=self.project(q)
            support=ok&(op>=64)
            rel=(q-q[:1])*self.z
            measured=length(rel[None,:,:]+d-d[:,:1])
            err=np.abs(measured-length(rel)[None,:])
            record=dict(bind=hand['bind'],prop=bool(hand.get('prop')),center=_pixel(q[0]*self.z+self.shift),
                        support=int(support.sum()),center_alpha=scalar(op[0]),travel=frame_span(d[:,0]),
                        radius_error=scalar(err[:,support].max()) if support.any() else None)
            if hand['bind']=='head':
                rest=(q[0]-joints[0])*self.z
                record['jaw_distance_error']=scalar(np.max(np.abs(length(rest+d[:,0]-joint[:,0])-length(rest))))
            result['hands'].append(record)
        for role in ('hair','cloth'):
            for strand in p[role]:
                d,ok,op=self.project([strand['root'],strand['tip']])
                result[role].append(dict(root=frame_span(d[:,0]),tip=frame_span(d[:,1]),
                                  relative=frame_span(d[:,1]-d[:,0]),inside=ok.tolist(),alpha=_pixel(op)))
        return result

    def field(self):
        # Compare the same screen material coordinates, below the face, in
        # registered versions of the same pose. Restrict to shared opaque support.
        stage=(GRID-self.shift)/self.z
        delta,inside,op=self.project(stage)
        ok=inside&(op>=200)&(stage[:,1]>self.body['neck'][1])
        return np.ascontiguousarray(delta.astype('f4')),ok


def audit(folder, require_all=True):
    rows,profiles,pins=roster()
    old=prior(rows)
    path,out=receipt(folder,'inspector',pins)
    result=out['details']['landmarks']
    assert result['ok'] and not result['failures'] and result['phases']==PHASES
    assert result['marks']==sha(path/'landmarks.jsonl')
    chart=defaultdict(dict)
    for x in lines(path/'landmarks.jsonl'):
        key=x['id'];row=rows[key]
        assert x['mode']=='dynamic' and x['ready'] and x['size']==row['size']
        assert x['sha256']==row.get('sha256','') and x['recipe_id']==row.get('recipe_id','')
        assert x['parts']==[p['sha256'] for p in row.get('parts',[])]
        assert x['t'] not in chart[key] and x['body']['ok'] and x['body']['drift']<.001
        chart[key][x['t']]=x['body']
    assert len(chart)==result['count'] and result['gpu_frames']==len(chart)*5
    if require_all: assert rows.keys()==chart.keys()
    for name,h in result['saved'].items():
        if name.startswith('body-'):assert sha(path/name)==h
    buf=(path/'body.mesh').read_bytes()
    records={};meshes={};fields={};groups=defaultdict(dict);by_tag={}
    for k,values in chart.items():
        b=profiles[k]['body'];r=rows[k]
        assert list(values)==PHASES
        frames=list(values.values())
        m=frames[0]['meta']
        owner=frames[0]['group_id']
        assert all(f['group_id']==owner for f in frames)
        assert len(m['contact'])==len(b['hands']) and m['recipe']==r.get('recipe_id','')
        assert m['size']==r['size'] and m['group']==chart[owner][PHASES[0]]['meta']['group']
        assert len({f['sha'] for f in frames})==len(frames)
        assert by_tag.setdefault(m['group'],owner)==owner
        assert b==profiles[owner]['body']
        if k in SCALES and folder not in ORIGINAL:
            assert SCALES[k]==SCALES[owner]
            b={**b,'scale':SCALES[k]}
        assert abs(b['scale']-m['z'])<1.e-6
        assert np.max(abs(np.array(m['mapped_pivot'])+np.array(b['pivot'])*m['z']-[720,1081]))<0.001
        for t,f in values.items():
            assert f['sha']==chart[owner][t]['sha']
        if owner==k:
            mesh=Mesh(buf,m,frames,b)
            meshes[k]=mesh.metrics()
            fields[k]=mesh.field()
            meshes[k]['mesh_extent']=[mesh.x[0], mesh.y[0], mesh.x[-1], mesh.y[-1]]
        assert meshes[owner]['vertices']==m['n']==old[k][1]['vertices']
        x,y,w,h=m['ink']
        l,t,rr,bb=meshes[owner]['mesh_extent']
        missing=max(0,l-x,t-y,x+w-rr,y+h-bb)
        signature=(r['actor_id'],r['outfit'],r['camera'],r['pose_id'])
        groups[signature].setdefault(owner,[]).append(k)
        pixel=len({f['body_pixels']for f in frames if 'body_pixels' in f})
        records[k]=dict(representative=owner,old_run=old[k][0],contact=m['contact'],kind=m['kind'],
                        ink_outside_px=scalar(missing),body_stamps=pixel,band=m['band'],recipe=m['recipe'])
    pairs=[]
    for group,versions in groups.items():
        for first,second in combinations(versions,2):
            a,m=fields[first];b,n=fields[second];use=m&n
            if not use.any():
                pairs.append(dict(a=first,b=second,count=0))
                continue
            dist=length(a[:,use]-b[:,use]);q,i=np.unravel_index(np.argmax(dist),dist.shape)
            pairs.append(dict(a=first,b=second,count=int(use.sum()),t=PHASES[q],
                              position=GRID[use][i].tolist(),peak=scalar(dist[q,i]),p95=scalar(np.percentile(dist,95))))
    return dict(run=folder, old_hash=sha(PROOF/'总表.json'),marks=sha(path/'landmarks.jsonl'),binary=sha(path/'body.mesh'),
                inspector=sha(HERE/'inspector.gd'),rows=records,metrics=meshes,pairs=pairs)


def summarize(x):
    records=x['rows']
    rigs=x['metrics']
    worst=lambda f: sorted(rigs,key=lambda k:-f(rigs[k]))[:12]
    pins=[dict(id=k,**pin) for k,v in rigs.items() for pin in v['hands']]
    return dict(run=x['run'], rows=len(records), grids=len(rigs),cohorts=len(x['pairs']),
        moving=Counter(r['body_stamps'] for r in records.values()),
        area=[min(g['min_area'] for g in rigs.values()),max(g['max_area'] for g in rigs.values())],
        strain=[min(g['ink_smin'] for g in rigs.values()),max(g['ink_smax'] for g in rigs.values())],
        peak_ids=worst(lambda r:r['crest']['change']),
        footprint=max((g['foot'] for g in rigs.values() if g['foot'] is not None),default=None),
        wrist=sorted(pins,key=lambda p:-(p['radius_error'] or 0))[:5],
        face_contact=sorted((p for p in pins if p['bind']=='head'),key=lambda p:-p['jaw_distance_error'])[:5],
        alignment=sorted(x['pairs'],key=lambda p:-p.get('peak',0))[:6],
        weak_contact=[k for k,r in records.items() if min(r['contact'],default=25)<6],
        overshoot=[k for k,r in records.items() if r['ink_outside_px']>.1])


if __name__=='__main__':
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('run')
    cli.add_argument('--sample',action='store_true')
    cli.add_argument('--full',action='store_true')
    args=cli.parse_args()
    if not __debug__: raise ValueError('Assertions required')
    a=audit(args.run,not args.sample)
    print(json.dumps(a if args.full else summarize(a),ensure_ascii=False,default=json_value))
