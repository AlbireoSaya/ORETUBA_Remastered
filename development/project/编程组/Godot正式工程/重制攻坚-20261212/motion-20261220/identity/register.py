"""Verify exceptions via same-pose registration, native views and measured shoulders/face."""
from measure import *
from geometry import *

def pose_transform(i):
    s,x,y=reg[aliases[i]]['registration']['transform']
    return s,s,x,y

def proposals(row,i,layers,src):
    fw,fh=row['parts'][0]['raster_size']
    sw,sh=art[i]['size']
    a=reg[aliases[i]]
    kind,out,rt,tf=projection(row)
    yield 'normalized',affine(i,row)
    # The physical source has the same canvas as the Atlas display, e.g. Vita.
    if abs(sw/sh/(out[0]/out[1])-1)<.014:
        yield 'native-window',combine((out[0]/sw,out[1]/sh,0,0),inverse(tf))
    for j in poses[a['pose_id']]:
        r=reg[j]
        rw,rh=r['body']['size']
        if abs(rw/rh/(fw/fh)-1)<.012:
            yield 'registered/'+j[9:],combine(combine(inverse(pose_transform(i)),pose_transform(j)),(fw/rw,fh/rh,0,0))
        if abs(rw/rh/(out[0]/out[1])-1)<.012:
            yield 'window/'+j[9:],combine(combine(combine(inverse(pose_transform(i)),pose_transform(j)),(out[0]/rw,out[1]/rh,0,0)),inverse(tf))
    # PC camera preserves the top-left origin of the original, not a fit-to-frame.
    if row['asset_key'] in ['ota:chr.lpk:chi01.elg','ota:chr.lpk:chi01a.elg','ota:chr.lpk:chi01b.elg','ota:chr.lpk:chi01c.elg','ota:chr.lpk:chi01i.elg','OTR:chr.lpk:chi01i.elg']:
        yield 'cropped-original',combine(combine(inverse(pose_transform(i)),pose_transform('portrait:chi01')),(.5,.5,0,-14))
    if a['actor'].startswith('LR') or i=='portrait:lr201e':
        yield 'cropped-original',combine(combine(inverse(pose_transform(i)),pose_transform('portrait:lr201')),(.5,.5,0,-5))
    # Only an initial guess. Residuals are evaluated on costume and eyes/lips separately.
    x,y,r,b=src[0][0].getbbox()
    X,Y,R,B=layers[0][0].getbbox()
    for d in ((R-X)/(r-x),(B-Y)/(b-y)):
        yield 'alpha-top', (d,d,(X+R-(x+r)*d)/2,Y-y*d)
        yield 'alpha-bottom',(d,d,(X+R-(x+r)*d)/2,B-b*d)

poses=defaultdict(list)
for i,r in reg.items():
    poses[r['pose_id']].append(i)
def view_pixels(row,xy):
    target=list(base_layers(row,True))
    dest=rgba(target,xy)
    kind,out,rt,tf=projection(row)
    if kind not in ('pc_r16','vita_fragments','np_sidecar'):return dest
    extra=[]
    for p in row['parts']:
        role=p['role']
        if role == 'piece':
            x,y=row['composition']['rect'][:2]
        elif role.startswith('native_fragment_') or role.startswith('otv_native_original_'):
            x,y=(p.get('rect')or p['logical_rect_xywh'])[:2]
        else:
            continue
        extra.append((read(L/p['path'],tuple(p['raster_size']),p['sha256']),x,y))
    if extra:
        coords=(xy*tf[:2]+tf[2:])/(2 if kind=='vita_fragments'else 1)
        for im,x,y in extra:
            mask=((coords>=(x,y))&(coords<(x+im.width,y+im.height))).all(axis=1)
            if mask.any():dest[mask]=rgba([(im,x,y)],coords[mask])
    return dest
def candidate(row,i):
    target=list(base_layers(row,True))
    sample=list(base_layers(art[i],False))
    points=samplepoints(reg[aliases[i]])
    px=rgba(sample,points)
    h=np.array(reg[aliases[i]]['body']['head'])
    subset=np.r_[np.arange(0,4000,9),np.arange(4000,len(points),5)]
    def cost(t):
        pos=points[subset]*t[:2]+t[2:]
        data=view_pixels(row,pos)
        show=(np.maximum(data[:,3],px[subset,3])>72)
        if show.sum()<200:return 1000.
        err=np.abs(data-px[subset]).mean(axis=1)
        b=show&(subset<4000)
        return float(err[b].mean()*.9+err[subset>=4000].mean()) if b.any() else 1000.
    seen=set()
    proposals0=[]
    for label,t in proposals(row,i,target,sample):
        if t[0]<=0 or t[1]<=0:continue
        key=tuple(round(float(k),3)for k in t[:2])+tuple(np.round(h*t[:2]+t[2:],1))
        if key in seen:continue
        seen.add(key)
        proposals0.append((cost(t),label,tuple(t)))
    before,label,t=min(proposals0)
    first=score(px,view_pixels(row,points*t[:2]+t[2:]))
    if before>20:
        scale=projection(row)
        d=(2 if scale[0]=='vita_fragments' else 1)/scale[3][0] if scale[0]in ('vita_fragments','np_sidecar') else 1
        for step in (d*2,d,d/2,d/4):
            cand=[(cost(t),t)]
            for dx,dy in itertools.product((-step,0.,step),repeat=2):
                a=t[0],t[1],t[2]+dx,t[3]+dy
                cand.append((cost(a),a))
            _,t=min(cand)
    after=score(px,view_pixels(row,points*t[:2]+t[2:]))
    return [list(t),after,label,first]
def main():
    by=defaultdict(list)
    for k,i,t,d,m in load(II/'samples.json'):by[k].append((d[0]+d[2],d,i))
    adjustments=[]
    cache={}
    for k,items in by.items():
        _,d,i=min(items)
        row=pict[k]
        if row["operation"]!="np_expression" and d[0]<10 and d[2]<23 and not any(p['role']=='otv_native_original_detail' for p in row['parts']):continue
        for i in row['raw_membership']:
            # Measurements are reused across sources only when the active raster and local pieces coincide.
            key=tuple((p['role'],p['sha256']) for p in row['parts']),i,small(projection(row))
            if key not in cache:
                cache[key]=candidate(row,i)
            adjustments.append([k,i,*cache[key]])
    write(II/'refined.json',adjustments)
    print(len(cache),len(adjustments))
if __name__=='__main__':main()
