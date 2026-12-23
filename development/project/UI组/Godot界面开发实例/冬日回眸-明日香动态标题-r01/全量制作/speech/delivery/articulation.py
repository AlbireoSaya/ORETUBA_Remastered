"""Compare within-frame articulation against the same position without speech."""
from measure import *
import numpy as np

def compare(label):
    labels=['set05','set06b',label]
    items={x:{r['id']:r for r in lines(U/x/'mouth.jsonl')} for x in labels}
    readers={x:(U/x/'mouth.rgb').open('rb') for x in labels}
    def pixels(tag,key,phase):
        row=items[tag][key]
        f=readers[tag]
        r=row['states'][phase]
        f.seek(r['offset'])
        data=f.read(r['bytes'])
        return np.frombuffer(data,dtype=np.uint8).reshape(row['roi'][3],row['roi'][2],3).astype(np.int16)
    old=items[labels[0]]|items[labels[1]]
    assert list(old)==list(items[label]) and len(old)==1667
    moved=[]
    identical=[]
    common={}
    different={}
    for key in old:
        tag='set06b' if key in items['set06b'] else 'set05'
        a,b=old[key],items[label][key]
        if (a['roi'],a['actual_center'])!=(b['roi'],b['actual_center']):
            moved.append(key)
            continue
        x,y,w,h=a['roi']
        shifts={}
        silence=pixels(label,key,'end')-pixels(tag,key,'end')
        assert not (pixels(label,key,'art')-pixels(tag,key,'art')).any()
        for phase in ('mute','rest','weak','half','peak'):
            delta=pixels(label,key,phase)-pixels(tag,key,phase)-silence
            if delta.any():
                shifts[phase]=[int(abs(delta).max()),int(np.any(delta,axis=2).sum())]
        if shifts:
            different[key]=shifts
        elif silence.any():
            yy,xx=np.where(np.any(silence,axis=2))
            common[key]=[len(yy),int(abs(silence).max()),int(yy.max())+y-a['actual_center'][1]]
        else:
            identical.append(key)
    for f in readers.values():f.close()
    pins={q:{k:sha(U/q/k) for k in ('result.json','mouth.jsonl','mouth.rgb')} for q in labels}
    return dict(inputs=pins,identical=identical,moved=moved,invariant_speech_delta=common,other=different,
        method='Per-channel difference to end at each of five other dynamic states. Common changes are present whether speaking or silent. Value is pixel count, max amplitude and bottom edge relative to mouth centre.')
if __name__=='__main__':
    label=sys.argv[1]
    check=compare(label)
    persist(label+'-signal',check)
    print({k:len(v) for k,v in check.items() if k!='method'},list(check['other'].items())[:3])

