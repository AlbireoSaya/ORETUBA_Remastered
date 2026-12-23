"""Validate strain outliers against original and revised viewport captures.
All geometry below uses floating-point pixel centres at 1440 x 1080.
"""
from __future__ import annotations
import argparse
import math
from recheck import baseline,signed,native
from evidence import U,H,RUNS,ASSET,BASE,GUARD,PINS,MASTER,ORDER,EXTRA_PINS,checked,dump,sha,read,records,pack,prepare,samples,np
from mesh import TICKS,TIMES
from roll import ART

STRESS_SHA='60ef27ef866e19624f869725ea32084e134bc6a9f94959d6ac96182b630461f2'
TIMING={85:6.2,165:6.2,211:6.4,214:6.6}
LABELS=['early','before','peak','after','later']
# Visible lip and rolled end, exposed lower edge, crook of thumb,
# root of the fingers, finger tips and the crimp by the unrolled side.
PAPER=[(295,321),(311,367),(320,273),(367,275),(369,350),(423,341),
       (482,333),(574,333),(628,347),(659,315),(665,288),(652,269)]
GRIP=[(379,276),(450,247),(519,240),(504,314),(549,339),(593,312),(448,351),(331,362)]
OTHER={'wrist':[(323,404),(394,409),(465,393),(334,427),(378,461)],
       'nose':[(705,233),(725,244),(745,263)],
       'frame':[(x,y) for x in (551,561,605) for y in (156,202,225,368,390,414)],
       'table':[(390,838),(620,980)],'eyes':[(731,152),(851,171)]}


def old_stress():
    from evidence import guard_result
    rr,cc,_=pack();orig=baseline()
    path=RUNS/'eventstress01'
    guard_result(path)
    proof=read(path/'probe.json');actual=read(path/'actual.json');summary=proof['details']['stress']
    assert actual['baseline']==BASE and actual['assets']==ASSET and actual['guard']==GUARD
    assert actual['case']=='stress' and sha(U/'stress.gd')==STRESS_SHA and STRESS_SHA in actual['helpers'].values()
    assert not any(k.startswith('motion/cg/') for k in actual['overlay']['overlay'])
    assert summary['ok'] and not proof['errors'] and not summary['failures'] and proof['window']==[1440,1080]
    assert summary['cards']==PINS[MASTER] and summary['order']==ORDER and summary['shader']==EXTRA_PINS[MASTER.with_name('paper.gdshader')]
    assert len(proof['records'])==len(list(path.glob('stress-*.png')))==20
    assert len(summary['measurements'])==4
    measured={}
    for n,t in TIMING.items():
        q=rr[n-1]; line=summary['measurements'][q['id']]
        assert line['sha256']==q['sha256'] and line['n']==n
        sample=line['phases']
        assert sample['art']['rgb']==orig[n][2]['frames']['art']['rgb']
        assert sample['peak']['rgb']==sample['return']['rgb'] and math.isclose(sample['return']['t'],t)
        for tag,time in zip(LABELS,[.6,t-.2,t,t+.2,t+1.75]):
            key=f'stress-{n:03d}-{tag}'
            f=sample[tag]
            assert f==proof['records'][key] and f['n']==n and f['id']==q['id'] and math.isclose(f['t'],time)
            native(path,proof,dict(f,file=key+'.png'),key,(1440,1080))
        measured[n]=dict(id=q['id'],peak=t,data={tag:v['rgb'] for tag,v in sample.items()})
    return dict(path=path.name,probe=sha(path/'probe.json'),actual=sha(path/'actual.json'),
                helper=STRESS_SHA,phases=measured)


def ss(x):
    v=np.clip(x,0.,1.)
    return v*v*(3.-v*2.)


def fields(c):
    assert c['sha256']==ART and c['rect']==[0,0,800,600]
    grid,basis,params=prepare(c)
    assert basis.shape==(7,2,121,161)
    v=np.concatenate(list(samples(TICKS,params)),axis=1)
    t=np.r_[v,[[1,1,1,0,0,0,0],[-1,-1,-1,0,0,0,0]]]
    x,y=grid
    xy=np.array([x-290.,y-175.])
    old=(t@basis.reshape((7,-1))).reshape((len(t),2,121,161))
    tube=np.hypot(np.maximum(abs(x-266.)-116.,0),np.maximum(abs(y-182.5)-38.5,0))
    grip=np.hypot(np.maximum(abs(x-263.)-91.,0),np.maximum(abs(y-176.)-56.,0))
    f=np.maximum(1.-ss((tube-3.)/40.),1.-ss((grip-3.)/43.))
    f*=1.-ss((x-383.)/38.)
    f*=1.-ss((x-345.)/44.)*(1.-ss((y-122.)/29.))
    assert x[35,58]==290 and y[35,58]==175
    turn=.33*np.arcsin(t[:,4,None,None,None])
    solid=old[:,:,35,58,None,None]*np.array([.07,.9])[None,:,None,None]+np.sin(turn)*np.array([-xy[1],xy[0]])+(np.cos(turn)-1.)*xy
    revised=old+(solid-old)*f[None,None]
    return old*1.8,revised*1.8,f


def interpolate(field,loc):
    x,y=(np.asarray(loc)/9).T
    ix,iy=x.astype(int),y.astype(int)
    dx,dy=x-ix,y-iy
    return (field[:,:,iy,ix]*(1-np.maximum(dx,dy))+field[:,:,iy+1,ix+1]*np.minimum(dx,dy)+
            field[:,:,iy,ix+1]*np.maximum(dx-dy,0)+field[:,:,iy+1,ix]*np.maximum(dy-dx,0)).transpose((0,2,1))


def geometry(field,reference):
    contact=np.array(PAPER+GRIP)
    moved=interpolate(field,contact)
    travel=moved+contact
    distances=np.linalg.norm(travel[:,:,None]-travel[:,None,:],axis=-1)
    original=np.linalg.norm(contact[:,None]-contact[None,:],axis=-1)
    strain=abs(distances-original)
    fx=np.diff(field,axis=3)/9.
    fy=np.diff(field,axis=2)/9.
    fx[:,0]+=1;fy[:,1]+=1
    pairs=[]
    for dx,dy in ((fx[:,:,:-1,:],fy[:,:,:,1:]),(fx[:,:,1:,:],fy[:,:,:,:-1])):
        a,b,c,d=dx[:,0],dy[:,0],dx[:,1],dy[:,1]
        det=a*d-b*c
        hi=.5*(np.hypot(a+d,b-c)+np.hypot(a-d,b+c))
        lo=det/hi
        pairs.append((det.min(),det.max(),lo.min(),hi.max()))
    span=np.linalg.norm(np.ptp(moved[:-2],axis=0),axis=-1)
    result=dict(contacts=len(contact),distance_error_px=round(float(strain.max()),6),
                total_natural_travel_range_px=[round(float(span.min()),6),round(float(span.max()),6)],
                area=[round(float(min(s[0] for s in pairs)),6),round(float(max(s[1] for s in pairs)),6)],
                stretch=[round(float(min(s[2] for s in pairs)),6),round(float(max(s[3] for s in pairs)),6)],
                peak_at_6_6_px=moved[TIMES.index(6.6)].round(4).tolist())
    for note,pts in OTHER.items():
        offset=interpolate(field,pts)
        change=offset-interpolate(reference,pts)
        result[note]=dict(max_move_px=round(float(np.linalg.norm(offset,axis=2).max()),6),
                          max_change_px=round(float(np.linalg.norm(change,axis=2).max()),6),
                          max_change_x_px=round(float(abs(change[:,:,0]).max()),6))
    return result


def observe(old):
    path,probe,block,shots,state=signed(5)
    assert state['accepted']==[214]
    proof=shots[0]
    assert proof['id']=='cg:yy_02' and proof['sha256']==ART and not proof['failures']
    _,_,base=baseline()[214]
    assert proof['exit_rgb']==block['blank']==base['exit_rgb'] and proof['natural']==base['natural']
    sample=proof['frames']
    assert sample['art']['rgb']==base['frames']['art']['rgb']
    assert sample['return']['rgb']==sample['peak']['rgb'] and sample['repeat']['rgb']==sample['first']['rgb']
    for tag in base['frames']:
        if tag!='art': assert sample[tag]['channels']==base['frames'][tag]['channels']
    for tag,t in zip(LABELS,[.6,6.4,6.6,6.8,8.35]):
        assert math.isclose(sample[tag]['state']['t'],t)
    assert [tag for tag,v in sample.items() if 'file' in v] and len(probe['records'])==7
    settings={}
    for tag in LABELS+['high','low']:
        label='ev-214-'+tag
        new=native(path,probe,sample[tag],label,(1440,1080))
        if tag in LABELS:
            path0=RUNS/old['path']
            ref=read(path0/'probe.json')
            key='stress-214-'+tag
            rec=ref['records'][key]
            assert rec['channels']==sample[tag]['channels']
            before=native(path0,ref,dict(rec,file=key+'.png'),key,(1440,1080))
        else:
            path0,ref,orig=baseline()[214]
            before=native(path0,ref,orig['frames'][tag],label,(1440,1080))
        diff=np.any(before!=new,2)
        y,x=np.nonzero(diff)
        assert x.size>0
        bounds=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]
        # Both eyes and nose, far-right body, wrist resting on table, and
        # frame outside this local box are strict pixel comparisons.
        assert bounds[0]>=166 and bounds[1]>=108 and bounds[2]<=783 and bounds[3]<=532,(tag,bounds)
        settings[tag]=dict(rgb=sample[tag]['rgb'],before=old['phases'][214]['data'].get(tag,base['frames'].get(tag,{}).get('rgb')),
                           changed=len(x),bounds=bounds,nose_changes=int(diff[217:250,706:743].sum()),
                           forehead_changes=int(diff[112:212,689:976].sum()),table_changes=int(diff[550:].sum()))
    state['views']=settings
    return state


def main(write=False,with_candidate=False):
    cards=pack()[1]
    old,new,f=fields(cards['cg:yy_02'])
    numbers={side:geometry(field,old) for side,field in [('r6',old),('r05',new)]}
    for side,z in numbers.items():
        print(side,{k:z[k] for k in ['distance_error_px','total_natural_travel_range_px','area','stretch']},'frame x',z['frame']['max_change_x_px'],'nose',z['nose']['max_change_px'])
    baseline_info=old_stress()
    results=dict(previous=baseline_info,geometry=numbers,contacts=dict(roll=PAPER,grip=GRIP,**OTHER),
                 sample_times=TIMES)
    if with_candidate: results['actual']=observe(baseline_info)
    if write: print(checked(H/('paper.json' if with_candidate else 'stress.json'),dump([results])))
    return results


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--write',action='store_true')
    cli.add_argument('--candidate',action='store_true')
    opt=cli.parse_args()
    main(opt.write,opt.candidate)

