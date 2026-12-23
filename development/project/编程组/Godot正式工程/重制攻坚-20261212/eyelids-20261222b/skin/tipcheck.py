"""Compare the released AI_06 material before and after the middle-pose repair."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
from atlas import CARDS, ROOT, TEMP, digest, read, write
from evidence import COVER, QA, INT, PHASES, receipt, measure, sheet, tab, layers

SLOTS = {180,181,182}
BASELINE = 'r14'
TARGET = sys.argv[1]
START = ('open','p08','p17')
END = ('p89','p95','closed','r17','return')


def revision(ver):
    out = {(int(v['槽位']),v['剧情调用']):v for v in tab(COVER/(ver+'-定相变化.tsv')) if int(v['槽位']) in SLOTS}
    assert len(out)==11
    return out


def ids(item):
    return QA/item['本轮批次']/'lids',item['本轮标签']


def donor_data():
    sys.path.insert(0,str(INT))
    import baseline
    sys.path.insert(0,str(baseline.D/'ui-r40/release'))
    from pck40 import parse
    archive=(baseline.ARCHIVE/'Wingless.pck').read_bytes()
    assert digest(archive)==baseline.PIN
    return parse(archive)[baseline.PREFIX+'lids.bin']


def sample(x,y,c,plates):
    d=c['paired']
    x0,y0,w,h=d['region']
    raw=plates[d['offset']:d['offset']+d['bytes']]
    assert digest(raw)==d['digest']
    rgba=np.frombuffer(raw,dtype='u1').reshape(h,w,4)
    u,v=x-x0-.5,y-y0-.5
    p,q=int(u),int(v)
    sx,sy=u-p,v-q
    weights=np.outer([1-sy,sy],[1-sx,sx])
    patch=rgba[q:q+2,p:p+2]
    share=weights*patch[:,:,3]
    assert share.sum()>0
    return ((patch[:,:,:3]*share[:,:,None]).sum(axis=(0,1))/share.sum()).round(2).tolist()


def check(name, before, after, plates):
    one,i=ids(before)
    two,j=ids(after)
    meta=measure(one,i,two,j)
    a,b=receipt(one)[0][i],receipt(two)[0][j]
    c=CARDS[b['name']]
    assert c['iris_slot'] in SLOTS
    assert all(a[q]==b[q] for q in START+END)
    assert all(a[q]!=b[q] for q in ('p32','half','p68','p80','r68'))
    assert not any(meta['eyes'][1]['peak'])
    x=sheet(one,i,1)[0].astype(int)
    y=sheet(two,j,1)[0].astype(int)
    assert np.array_equal(x[[0,1,2,7,8,9,11]],y[[0,1,2,7,8,9,11]])
    x0,y0,w,h=b['eyes'][0]['box']
    left,top,W,H,_,_=b['geometry']
    V,U=np.mgrid[:h,:w]+.5
    X,Y=(U+x0-left)*800/W,(V+y0-top)*600/H
    toe = (X>=241.) & (X<=270.) & (Y>=329.) & (Y<=349.)
    wing = (X>=314.5) & (X<=334.8) & (Y>=270.) & (Y<=304.)
    diff=np.any(x!=y,axis=3)
    assert not diff[:,~(toe|wing)].any()
    dx,dy=abs(x-x[0]),abs(y-x[0])
    assert np.all(dy<=dx+1)
    assert x[diff][:,1].min()>184
    # Some projection coordinates that were pale in the open eye are
    # already covered by the moving lid at this phase. Count them, and
    # check the actual visible pixels on both sides of the repair.
    was_pale=(x[0,:,:,2]>242)&(x[0,:,:,1]>242)
    was_delta=abs(x-y)[:,was_pale]
    meta['open_light_at_covered_pixels']=dict(samples=int(diff[:,was_pale].sum()),
                                                 peak=int(was_delta.max(initial=0)))
    assert not np.any(diff&np.all(x==x[0],axis=3))
    assert not np.any(diff&((x[:,:,:,2]>242)|(y[:,:,:,2]>242)))
    meta.update(old_run=one.parent.name,run=two.parent.name,slot=c['iris_slot'],
                donor_sha256=c['paired']['digest'],positions=[])
    for u,v in ((110,178),(105,184),(127,178),(241,95),(252,95)):
        # Use the same pixel centres even when the story eye crop is tighter.
        p,q=u+582-x0,v+436-y0
        native=sample(X[q,p],Y[q,p],c,plates)
        meta['positions'].append(dict(x=p,y=q,paint=[round(float(X[q,p]),3),round(float(Y[q,p]),3)],
                                      closed_plate=native,old_rgb=x[:,q,p].tolist(),new_rgb=y[:,q,p].tolist()))
    for geo,label in ((toe,'inner'),(wing,'outer')):
        meta[label] = []
        for t in (3,4,5,6):
            sel=diff[t]&geo
            assert sel.any()
            meta[label].append(dict(phase=PHASES[t],count=int(sel.sum()),max=int(np.max(abs(x[t,sel]-y[t,sel]))),
                                    previous_deviation=int(dx[t,sel].sum()),new_deviation=int(dy[t,sel].sum())))
    p=meta['positions'][0]
    assert p['new_rgb'][5][1]>=p['new_rgb'][0][1]-2
    print(name,meta['eyes'][0]['pixels'],[(s['old_rgb'][5][1],s['new_rgb'][5][1]) for s in meta['positions']])
    return meta


def assess():
    rel,_,_=layers(TARGET)
    assert rel=='r13'
    previous=revision(BASELINE)
    current=revision(TARGET)
    assert previous.keys()==current.keys()
    plates=donor_data()
    samples,aliases={},{}
    for key,item in current.items():
        dst=item['本轮标签']
        if dst not in samples:
            samples[dst]=check(dst,previous[key],item,plates)
        aliases[str(key[0])+'/'+(key[1] or 'gallery')]=dst
    assert len(samples)==6
    result=dict(integrated=TARGET,previous=BASELINE,skin=rel,phases=PHASES[:12],samples=samples,uses=aliases)
    if '--emit' in sys.argv:
        path=TEMP/rel/(TARGET+'-亚衣三图复核.json')
        write(path,result)
        print('evidence',digest(path.read_bytes()))


if __name__=='__main__':
    assert __debug__ and sys.dont_write_bytecode
    assess()
