"""Cumulative patches against rev12, without writing the game or test tree."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from measure import *
from transport import changes
from anchor import first

def freeze(path,obj):
    data=(json.dumps(obj,ensure_ascii=False,separators=(',',':'),allow_nan=False)+'\n').encode()
    if path.exists():
        assert path.read_bytes()==data,path
    else:
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('xb') as out:out.write(data)
    return sha(data)

def make(rev,guides,stats=None,extra=None,patch=None):
    assert re.fullmatch(r'r\d\d',rev) and __debug__ and sys.dont_write_bytecode
    edits=changes(guides,rev)+(extra or [])
    shaders={}
    for r in edits:
        for f in r['files']:
            s=shaders.get(f,pin(f).decode())
            assert s.count(r['before'])==1 and r['before']!=r['after']
            shaders[f]=s.replace(r['before'],r['after'])
    counts={}
    for key,values in guides.items():
        count=len(eyes(cards[key]))
        counts[key]=count
        assert len(values)==65*4*4*count and np.all(np.isfinite(values))
    d=G/rev
    m={'revision':rev,'base':base['base'],'cards':len(guides),'eyes':sum(counts.values()),'slots':sorted({active[k] for k in guides})}
    m['guides']=freeze(d/'guides.json',guides)
    m['edits']=freeze(d/'edits.json',edits)
    if stats:m['registration']=freeze(d/'registration.json',stats)
    if patch:m['patch']=freeze(d/'patch.json',patch)
    print(rev,'checks',freeze(d/'checks.json',m),'cards',m['cards'],'eyes',m['eyes'],'programs',list(shaders))

def run(rev):
    pts=[Shot(Q/'gallery06/lids','NAR16',i) for i in [1,2]]
    guides={pts[0].card_id:np.array([first(s) for s in pts]).round(5).ravel().tolist()}
    if rev=='r01':
        make(rev,guides)
        return
    from fit import make_guides
    if rev=='r02':
        selected={11,16,17,175,176,184,186,187,188,190,192,193,195,196,197,232,233,234,467,485,486,577,578,615,652,653,654,656,658,683,776,777,933,935,977,984,994,996,997,999,1068,1070,1111,1143}
        guides,stats=make_guides(selected)
        make(rev,guides,stats)
        return
    if rev=='r03':
        import donor
        guides,stats=make_guides()
        make(rev,guides,stats,donor.changes())
        return
    if rev=='r04':
        import donor
        previous=read(G/'r03/guides.json')
        stats=read(G/'r03/registration.json')
        for k,body in previous.items():
            if active[k] in base['owners']['g3']:
                values=np.array(body).reshape(-1,4,65,4)
                values[:,0,:,2]=0.
                previous[k]=values.reshape(-1).tolist()
        for r in stats:
            if r['slot'] in base['owners']['g3']:
                r.update(restore=0,clean='details')
        make(rev,previous,stats,donor.changes())
        return
    if rev=='r05':
        import donor,weft
        guides={}
        stats=[]
        for k,r in weft.all_ridges():
            vals=weft.adjust(r)
            guides.setdefault(k,[]).extend(np.round(vals,5).reshape(-1).tolist())
            stats.append(weft.report(r)|dict(card=k,ink=round(float(vals[3,:,3].max()),2),restore=int(np.count_nonzero(vals[0,:,2]>.32)),owner=weft.entries[k]['负责人']))
        make(rev,guides,stats,donor.changes())
        return
    if rev=='r06':
        import seam
        return seam.run(rev)
    if rev=='r07':
        import spans,donor
        return make(rev,*spans.plot(),donor.changes())
    if rev=='r08':
        import forelocks,blend
        return make(rev,read(G/'r07/guides.json'),read(G/'r07/registration.json'),blend.changes()+forelocks.hairs().patch())
    if rev=='r09':
        import tracks,corners
        return make(rev,*tracks.build('r08',tracks.brush),corners.edits())
    if rev=='r10':
        import tint,tracks
        return make(rev,*tracks.build('r09',tint.address),tint.details())
    if rev=='r11':
        import expose,tracks
        return make(rev,*tracks.build('r10',expose.address),expose.edits())
    if rev=='r12':
        import walls,tracks
        return make(rev,*tracks.build('r11',walls.address),walls.edits())
    if rev=='r13':
        import scope
        return make(rev,read(G/'r12/guides.json'),read(G/'r12/registration.json'),scope.edits())
    if rev=='r14':
        import courses,tracks
        return make(rev,*tracks.build('r13',courses.address),courses.edits())
    if rev=='r15':
        import hues
        return make(rev,read(G/'r14/guides.json'),read(G/'r14/registration.json'),hues.edits())
    if rev=='r16':
        import joins
        return make(rev,read(G/'r15/guides.json'),read(G/'r15/registration.json'),joins.edits())
    if rev=='r17':
        import reveal
        return make(rev,read(G/'r16/guides.json'),read(G/'r16/registration.json'),reveal.edits())
    if rev=='r18':
        import marginal
        return make(rev,read(G/'r17/guides.json'),read(G/'r17/registration.json'),marginal.edits())
    if rev=='r19':
        import brow
        return make(rev,read(G/'r18/guides.json'),read(G/'r18/registration.json'),brow.edits())
    if rev=='r20':
        import horizon
        return make(rev,read(G/'r19/guides.json'),read(G/'r19/registration.json'),horizon.edits())
    if rev=='r21':
        import veils
        return make(rev,read(G/'r20/guides.json'),read(G/'r20/registration.json'),veils.edits())
    if rev=='r22':
        import combroot
        return make(rev,read(G/'r21/guides.json'),read(G/'r21/registration.json'),combroot.edits())
    if rev=='r23':
        import trailing
        return make(rev,read(G/'r22/guides.json'),read(G/'r22/registration.json'),trailing.edits())
    if rev=='r24':
        import incline
        return make(rev,read(G/'r23/guides.json'),read(G/'r23/registration.json'),incline.edits())
    if rev=='r25':
        import grays
        return make(rev,read(G/'r24/guides.json'),read(G/'r24/registration.json'),grays.edits())
    if rev=='r26':
        import temples
        return make(rev,read(G/'r25/guides.json'),read(G/'r25/registration.json'),temples.edits())
    if rev=='r27':
        import returnedge
        return make(rev,read(G/'r26/guides.json'),read(G/'r26/registration.json'),returnedge.edits())
    if rev=='r28':
        import rimstop
        return make(rev,read(G/'r27/guides.json'),read(G/'r27/registration.json'),rimstop.edits())
    if rev=='r29':
        import ash
        return make(rev,read(G/'r28/guides.json'),read(G/'r28/registration.json'),ash.edits())
    raise ValueError(rev)
if __name__=='__main__':run(sys.argv[1])
