"""Compare corresponding pixels, independent of one-pixel changes in the sampling rectangles."""
from measure import *

def matched(old,new,keys=None):
    records=[{r['id']:r for r in lines(U/d/'mouth.jsonl')}for d in [old,new]]
    selected=list(records[1]) if keys is None else list(keys)
    assert set(selected)<=records[0].keys()&records[1].keys()
    result={}
    with (U/old/'mouth.rgb').open('rb')as left,(U/new/'mouth.rgb').open('rb')as right:
        for k in selected:
            p,q=[a[k] for a in records]
            x,y,w,h=p['roi'];u,v,r,s=q['roi']
            x0,y0,x1,y1=max(x,u),max(y,v),min(x+w,u+r),min(y+h,v+s)
            assert x0<x1 and y0<y1
            for key in ['parts','recipe_id','actor','sha256','scale','t','voice','id']:
                assert p.get(key)==q.get(key)
            def data(descriptor,stream,name):
                a,b,width,height=descriptor['roi']
                st=descriptor['states'][name]
                stream.seek(st['offset'])
                raw=stream.read(st['bytes'])
                return np.frombuffer(raw,dtype=np.uint8).reshape(height,width,3)[y0-b:y1-b,x0-a:x1-a].astype(np.int16)
            base,trial={},{}
            for key in p['states']:
                base[key]=data(p,left,key)
                trial[key]=data(q,right,key)
            assert np.array_equal(base['mute'],base['end']) and np.array_equal(trial['mute'],trial['end'])
            difference={name:int(np.any(base[name]!=trial[name],axis=2).sum())for name in base}
            relative={name:int(np.any((base[name]-base['end'])!=(trial[name]-trial['end']),axis=2).sum())for name in ['rest','weak','half','peak']}
            result[k]=dict(location=[x0,y0,x1-x0,y1-y0],shift=[u-x,v-y],raw=difference,relative=relative)
    return result

def review(before,after):
    result=matched(before,after)
    counts=Counter(q for row in result.values()for q,v in row['raw'].items() if v)
    same=[k for k,r in result.items()if not any(r['relative'].values())]
    report={'older':before,'newer':after,'ids':len(result),'changes':dict(counts),'same_speech':len(same),'items':result}
    print(before,after,len(result),counts,len(same))
    persist(after+'-overlap',report)
if __name__=='__main__':review(*sys.argv[1:])

