"""Independent readbacks of Godot RGB captures. Keep input pictures and traces intact."""
from review import *
from collections import Counter
from PIL import Image
import numpy as np
BOXES={'panel':(285,87,1059,667),'full':(0,0,1080,810)}
def image(d,k):
    p=U/d/(k+'.png')
    assert sha(p)==read(U/d/'probe.json')['records'][k]['png']
    with Image.open(p) as im:return np.asarray(im,dtype=np.uint8)[:,:,:3]
def compare(x,y,rect=None):
    if rect is not None:
        left,top,right,bottom=rect
        x=x[top:bottom,left:right]
        y=y[top:bottom,left:right]
    delta=np.max(np.abs(x.astype('i2')-y),axis=2)
    yy,xx=np.where(delta>=12)
    return dict(peak=int(delta.max()),pixels=len(yy),rows=len(np.unique(yy)),box=[int(i)for i in (xx.min(),yy.min(),xx.max(),yy.max())]if len(yy)else None)
def originals(new=('second01','second02')):
    old=read(U/'base01/probe.json')['records']
    report={}
    snapshots={}
    for label in new:
        for k,v in read(U/label/'probe.json')['records'].items():
            if k not in old:continue
            assert k not in snapshots
            prev=old[k]
            for field in ['id','voice','tick','source','original','amplitude','center','frame','scale','mode']:
                assert v[field]==prev[field],(k,field)
            snapshots[k]=label
    assert snapshots.keys()==old.keys() and len(old)==140
    for k,r in old.items():
        if not k.endswith('-rest'):continue
        group=k[:-4]
        label=snapshots[k]
        area=BOXES[r['frame']]
        art=compare(image('base01',group+'art'),image(label,group+'art'),area)
        idle=compare(image('base01',k),image(label,group+'end'),area)
        x,y=(round(f)for f in r['center'])
        mouth=(x-85,y-55,x+85,y+55)
        result={'source':label,'art':art,'idle':idle,'center':[x,y]}
        for name,run in [('old','base01'),('updated',label)]:
            rest=image(run,k)
            result[name]={}
            for kind in ('weak','half','peak'):
                result[name][kind]=compare(rest,image(run,group+kind),mouth)
        report[group[:-1]]=result
    return report

def eyes(after='teeth01'):
    results={}
    previous=read(U/'eyesbase/probe.json')['records']
    new=read(U/after/'probe.json')['records']
    assert len(previous)==18
    for label,orig in previous.items():
        item=new[label]
        for key in ('id','amp','t'):assert item[key]==orig[key]
        for key in ('blink','gaze','cut','expression'):assert item['face'][key]==orig['face'][key]
        before,now=image('eyesbase',label),image(after,label)
        eye=compare(before,now,(0,0,1080,250))
        assert eye['peak']<=1,(label,eye)
        results[label]=dict(blink=item['face']['blink'],new=item['face']['speech_kind'],top=eye,frame=compare(before,now))
    return results
def voice(label):
    d=U/label
    data=read(d/'probe.json')['details']['tracks']
    plan=SD/'voice/times.json'
    raw=d/'tracks.rgb'
    assert data['plan']==sha(plan) and sha(raw)==data['rgb']
    tracks=data['entries']
    values=read(plan)['actors']
    index=read(SRC/'motion/voices/index.json')
    checked={}
    spans=[]
    with raw.open('rb') as f:
        for key_name,item in tracks.items():
            actor=key_name
            if key_name.startswith('portrait:'):
                actor=next(x['actor_id']for x in read(SRC/'motion/catalog/index.json')['portraits']if x['id']==key_name)
            if actor=='y0301':
                assert not (item['audio']['available']or item['audio']['active']or item['audio']['playing']or item['audio']['mouth'] or item.get('stage_mouth',0))
                checked[actor]={'id':item['id'],'silent':True}
                continue
            frames=item['frames']
            assert set(frames) in [{'rest','half','peak','tail'},{'rest','weak','half','peak','tail'}]
            assert (item['voice']|{'duration':index[actor]['duration']})==index[actor]
            assert abs(item['voice']['duration']-index[actor]['duration'])<1e-10 and values[actor]['voice_id']==item['voice']['voice_id']
            checks={}
            samples={}
            for key,row in frames.items():
                clock=row['n']/60.0
                assert row['valid'] and abs(row['state']['elapsed']-clock)<1e-5
                reference=values[actor]['points_60fps'].get(key)
                q=reference['level'] if reference else 0
                assert (reference and reference['frame60']==row['n']) or key=='tail'
                assert row['state']['playing']==(key!='tail') and row['state']['active']==(key!='tail')
                for a in ('face','steady_face','state'):assert abs(row[a]['mouth']-q)<1.1e-5,(actor,a,q,row[a])
                for a in ('face','steady_face'):assert (row[a]['speech']>0)==(key!='tail')
                for field in ('live','steady'):
                    p=row[field]
                    x,y,w,h=p['roi']
                    assert w*h*3==p['bytes'] and 0<=x and 0<=y and x+w<=1080 and y+h<=810
                    f.seek(p['offset'])
                    buf=f.read(p['bytes'])
                    assert len(buf)==p['bytes']
                    spans.append((p['offset'],len(buf)))
                    if field=='steady':
                        assert p['roi']==frames['rest']['steady']['roi']
                        samples[key]=np.frombuffer(buf,dtype='u1').reshape(h,w,3)
                checks[key]={'t':clock,'q':q,'speech':row['face']['speech']}
            change=compare(samples['rest'],samples['peak'])
            checked[key_name]=dict(id=item['id'],voice=item['voice']['voice_id'],points=checks,change=change)
        offset=0
        for start,length in sorted(spans):
            assert start==offset
            offset+=length
        assert offset==raw.stat().st_size
    return checked
def roi(label):
    d=U/label
    did=read(d/'probe.json')['details']['visibility']
    assert sha(d/'mouth.jsonl')==did['index'] and sha(d/'mouth.rgb')==did['rgb']
    assert did['speech']==read(d/'result.json')['after']['motion/faces/speech.json']
    index={q['id']:q for q in read(SRC/'motion/catalog/index.json')['portraits']}
    out={}
    with (d/'mouth.rgb').open('rb')as f:
        for row in lines(d/'mouth.jsonl'):
            k=row['id']
            assert k in index and k not in out and row['ready'] and row['expression_mix']==1
            orig=index[k]
            assert row['sha256']==orig.get('sha256','') and row.get('recipe_id','')==orig.get('recipe_id','')
            assert row['parts']==[q['sha256']for q in orig.get('parts',[])]
            out[k]={}
            states=row['states']
            assert set(states)=={'art','end','mute','rest','weak','half','peak'}
            for name,s in sorted(states.items(),key=lambda t:t[1]['offset']):
                width,height=row['roi'][2:]
                assert f.tell()==s['offset'] and s['bytes']==width*height*3
                frame=f.read(s['bytes'])
                assert len(frame)==s['bytes']
                out[k][name]=hashlib.sha256(frame).hexdigest()
            assert out[k]['mute']==out[k]['end']
            context=[row[field] for field in ['center','actual_center','roi','t','mode','scale','rect','source_size','sha256','parts']]
            out[k]['geometry']=hashlib.sha256(json.dumps(context,separators=(',',':')).encode()).hexdigest()
        assert f.tell()==did['bytes'] and len(out)==did['requested']==did['count']
    return out
def describe(before,after):
    a,b=roi(before),roi(after)
    return {k:[x for x in v if b[k][x]!=v[x]] for k,v in a.items() if k in b and v!=b[k]}
def persist(name,value):
    document=U/'reports'/(name+'.json')
    assert document.resolve().parent==U/'reports'
    if document.exists():assert read(document)==value
    else:dump(document,value)
    print(name,len(value),sha(document))
if __name__=='__main__':
    if sys.argv[1]=='first':
        persist('initial-eyes',eyes())
        persist('initial-speakers',originals())
        persist('set01-set02',describe('set01','set02'))
    elif sys.argv[1]=='voice':
        for label in sys.argv[2:]:persist(label+'-samples',voice(label))
    else:
        for label in sys.argv[1:]:persist(label+'-frames',roi(label))

