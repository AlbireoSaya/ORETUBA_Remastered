"""Build a cumulative, immutable eyes/rNN overlay. Run python -B -I -X utf8."""
from pathlib import Path
import sys,json,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reference import G, OUT, r16, sha, scope, meta
from fringe import anchors
from lines import first
import numpy as np

def compiled(rows):
    result={}
    for file in sorted({f for row in rows for f in row['files']}):
        text=r16(file).decode()
        pieces=[]
        for row in rows:
            if file not in row['files']:continue
            a=row['before']
            assert a and text.count(a)==1 and row['after']!=a
            pieces.append((text.index(a),text.index(a)+len(a),row['after']))
        last=0
        output=''
        for start,end,value in sorted(pieces):
            assert start>=last,(file,start,last)
            output+=text[last:start]+value
            last=end
        output+=text[last:]
        for a,b in ['{}','()','[]']:
            assert output.count(a)==output.count(b)
        result[file]=sha(output.encode())
    return result

def frozen(path,data):
    if path.exists():
        assert path.read_bytes()==data,path
    else:
        path.parent.mkdir(exist_ok=True,parents=True)
        with path.open('xb') as out:out.write(data)
    return sha(data)

def dump(o):
    return (json.dumps(o,ensure_ascii=False,indent=2)+'\n').encode()

def payload(rows,curves,rev):
    assert __debug__ and sys.dont_write_bytecode and re.fullmatch('r[0-9]{2}',rev)
    assert not (({s for r in rows for s in r['slots']}|{c.slot for c in curves})-scope.keys())
    shaders=compiled(rows)
    data=bytearray()
    table={}
    shared={}
    details=[]
    for c in curves:
        assert c.key not in table
        dirty=np.any(c.before!=c.raw,axis=-1)
        assert np.any(dirty)
        assert np.all(c.before[...,3]<=c.raw[...,3])
        payload=c.raw.tobytes()
        d=c.patch
        assert len(payload)==d['bytes']
        if d['offset'] not in shared:
            shared[d['offset']]=(len(data),sha(payload))
            data.extend(payload)
        offset,digest=shared[d['offset']]
        assert sha(payload)==digest
        table[c.key]=dict(d,offset=offset,digest=digest)
        details.append(dict(slot=c.slot,card=c.key,qa=c.label,original=d['digest'],updated=digest,
                            texels=int(dirty.sum()),coverage=int((c.before[...,3]!=c.raw[...,3]).sum()),fits=c.notes))
    summary=dict(revision=rev,baseline='sweep16',shaders=shaders,patch=sha(dump(table)),atlas=sha(data),
                 edits=sha(dump(rows)),calibration=details)
    dest=G/rev
    frozen(OUT/rev/'project/motion/events/iris.bin',data)
    frozen(dest/'edits.json',dump(rows))
    frozen(dest/'patch.json',dump(table))
    checks=frozen(dest/'checks.json',dump(summary))
    touched={s for r in rows for s in r['slots']}|{c.slot for c in curves}
    print(rev,'checks',checks,'program edits',len(rows),'cards',len(table),'patch bytes',len(data))
    print('slots',sorted(touched),'texels',sum(r['texels'] for r in details))

def main(rev):
    rows=first()
    choose=anchors
    if rev>='r02':
        from finish import tuned,retouch,kobota
        rows=retouch(rows)
        choose=tuned
    cards=[choose(k) for k in (192,(192,8548),195,196,197,577,578)]
    if rev>='r02':
        cards+=[kobota(k) for k in (615,(615,69480))]
    if rev>='r03':
        from optics import expand,fair_skin
        from fittings import GUIDES,calibrate
        rows=expand(rows)
        cards=[calibrate(c.which,c) if c.which in GUIDES else fair_skin(c) if c.slot==615 else c for c in cards]
        cards+=[calibrate(k) for k in GUIDES if k!=(192,8548)]
    if rev>='r04':
        from detail import improve,adjust
        from sides import refit
        from motion import sweep
        cards=[refit(improve(c)) for c in cards]
        rows=sweep(adjust(rows))
    if rev>='r05':
        from weave import refine
        rows=refine(rows)
    if rev>='r06':
        from brows import settle
        rows=settle(rows)
    if rev>='r07':
        from brows import blend
        rows=blend(rows)
    assert rev in ('r01','r02','r03','r04','r05','r06','r07')
    payload(rows,cards,rev)
if __name__=='__main__':
    main(sys.argv[1])