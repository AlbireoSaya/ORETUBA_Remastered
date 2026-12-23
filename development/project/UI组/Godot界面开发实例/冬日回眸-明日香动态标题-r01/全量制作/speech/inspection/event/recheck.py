"""Verify the new supervised sample against the original 242-card capture.
PNG files are read only. Array slices and digest streams are kept in memory.
"""
from __future__ import annotations
from collections import Counter
import argparse
import hashlib
import io
import re
from evidence import (U,H,RUNS,BASE,ASSET,GUARD,ORDER,PINS,MASTER,pack,read,records,
                      sha,open_run,RUNS_N,load_images,delta,np,box_count,checked,dump,Image)
from recapture import TAGS,complement
from evidence import guard_result

EMPTY='0'*64
PREV={'A':'ef76f741b4c14d6a96693e09312f026b3b62a63b9b50d82a6054504cecaed6ca',
      'B':'eabe4830de9d0958b625c00e3b8f5379c38ed114e525abe05c7055e306966d57',
      'C':'55330aba4d29d1cb54bbf975d012cf6b416ce2f4613452903c123770d8953dd1',
      'D':'e4d2a942d1abfc9b966eec65e22f44ed3fbacd2a5b2236ec30a23853c7c3b47c'}
BLOCKS={'A':(1,62),'B':(63,122),'C':(123,183),'D':(184,242)}


def sight(rows):
    observations={}
    for group,sig in PREV.items():
        path=H.parent/'event_sight'/f'{group}.jsonl'
        assert sha(path)==sig
        data=records(path)
        first,last=BLOCKS[group]
        assert [o['n'] for o in data]==list(range(first,last+1))
        for o in data:
            n=o['n'];q=rows[n-1]
            assert o['id']==q['id'] and o['seen']==list(q['tags'])
            assert o['eyes']==[w['person'] for w in q['windows']]
            assert o['verdict'] in ('ok','watch','issue','uncertain') and o['note'].strip()
            if o['verdict']!='ok':
                x,y,w,h=o['rect']
                assert min(w,h)>0 and min(x,y)>=0 and x+w<=1440 and y+h<=1080
            observations[n]=dict(o,group=group)
    assert len(observations)==len(rows)==242
    assert sum(len(o['seen']) for o in observations.values())==1066
    return observations


def baseline():
    sources={}
    for no,(a,count) in RUNS_N.items():
        path,_,probe,certificate,shots=open_run(no)
        for r in shots:
            assert a<=r['n']<a+count and r['n'] not in sources
            sources[r['n']]=(path,probe,r)
    return sources


def signed(no,run=None):
    folder=U/'revisions'/f'{no:02d}'
    label=run or f'eventtrial{no:02d}'
    assert re.fullmatch('eventtrial[0-9]{2,3}[a-z]?',label)
    path=RUNS/label
    guard_result(path)
    actual=read(path/'actual.json')
    probe=read(path/'probe.json')
    block=probe['details']['event']
    assert actual['baseline']==BASE and actual['assets']==ASSET and actual['guard']==GUARD
    files={k:v for k,v in actual['overlay']['overlay'].items() if k.startswith('motion/cg/')}
    required={'motion/cg/'+k:sha(folder/k) for k in ('paper.gdshader','surface.gd')}
    assert files==required,(files,required)
    script=sha(folder/'candidate.gd')
    assert script in actual['helpers'].values()
    assert probe['window']==[1440,1080] and block['ok'] and not block['failures'] and not probe['errors']
    assert block['manifest']==sha(path/'event.jsonl') and block['cards']==PINS[MASTER] and block['order']==ORDER
    shots=records(path/'event.jsonl')
    accepted=read(folder/'selection.json')
    assert [r['n'] for r in shots]==block['accepted']==accepted
    assert len(accepted)==len(set(accepted))==block['count']
    assert len(probe['records'])==block['shots']==len(list(path.glob('ev-*.png')))
    state=dict(label=label,revision=no,files=files,probe=script,actual=sha(path/'actual.json'),window=probe['window'],
               capture=sha(path/'probe.json'),manifest=block['manifest'],shots=block['shots'],accepted=accepted)
    if no>=6:
        state['switches']=block.get('switches',{})
        if {44,45,47}.issubset(accepted):
            z=state['switches']
            assert z['exit']==block['blank'] and z['seen'][-1]=='cg:cg_asu05' and 'cg:cg_asu02' not in z['seen']
    return path,probe,block,shots,state


def stamp(array):
    return hashlib.sha256(array.tobytes()).hexdigest()


def native(path,doc,entry,label,wh):
    assert entry['file']==label+'.png'
    data=(path/entry['file']).read_bytes()
    assert hashlib.sha256(data).hexdigest()==doc['records'][label]['png']==entry['png'],label
    with Image.open(io.BytesIO(data)) as raw:
        assert raw.size==wh and raw.format=='PNG' and raw.mode in ('RGB','RGBA')
        array=np.asarray(raw)
        if raw.mode=='RGBA': assert array[...,3].min()==255
        rgb=np.ascontiguousarray(array[:,:,:3])
        assert stamp(rgb)==entry['rgb'],label
        return rgb


def margin_stamp(view,windows):
    stream=hashlib.sha256()
    for x,y,w,h in complement([z['box'] for z in windows]):
        stream.update(view[y:y+h,x:x+w].tobytes())
    return stream.hexdigest()


def native_frame(path,doc,q,tag,f,prior,visited):
    k='ev-%03d-%s'%(q['n'],tag)
    if f['reuse']:
        assert not any(key in f for key in ('windows','png','file'))
        return prior
    if 'file' in f:
        assert 'windows' not in f
        assert doc['records'][k]==dict(n=q['n'],id=q['id'],tag=tag,whole=True,png=f['png'])
        visited.add(k)
        return native(path,doc,f,k,(1440,1080))
    assert tag in ('half','shut') and q['windows'] and len(f['windows'])==len(q['windows'])
    # Start with the verified 8-bit reference bytes. Only the signed native
    # rectangles may differ; their union must recover the entire viewport hash.
    result=prior.copy()
    for detail,w in zip(f['windows'],q['windows']):
        actor=w['person']
        key=k+'-p'+str(actor)
        a,b,c,d=w['box']
        assert detail['n']==q['n'] and detail['id']==q['id'] and detail['tag']==tag
        assert detail['person']==actor and detail['rect']==[a,b,c-a,d-b]
        assert doc['records'][key]==detail,key
        visited.add(key)
        view=native(path,doc,detail,key,(c-a,d-b))
        result[b:d,a:c]=view
    assert stamp(result)==f['rgb'],(k,'outside a signed clip')
    for detail,w in zip(f['windows'],q['windows']):
        a,b,c,d=w['box']
        assert stamp(result[b:d,a:c])==detail['rgb'],(k,'overlapping clips')
    return result


def clocks(q,new,old):
    assert [r['person'] for r in new]==[r['person'] for r in old]==[v['person'] for v in q['windows']]
    for trace,baseline,window in zip(new,old,q['windows']):
        i=trace['person']
        x,y,a,b=window['box']
        assert len(trace['peaks'])==len(baseline['peaks'])==2
        for shot,expected in zip(trace['peaks'],baseline['peaks']):
            assert all(shot[k]==expected[k] for k in ('t','closure'))
            assert shot['window']==[x,y,a-x,b-y] and shot['closure'][i]>.999
            values={shot['peak_rgb'],shot['control_rgb']}
            assert len(values)==2 and EMPTY not in values and all(re.fullmatch('[a-f0-9]{64}',s) for s in values)


def analyze_view(q,tag,images,old,body):
    pane=images[tag]
    high=images['high']
    different=np.any(old[tag]!=pane,axis=2)
    moving=delta(high,pane)>2
    mark=np.zeros((1080,1440),bool)
    per_eye=[]
    for w in q['windows']:
        for a,b,c,d in w['eyes']:
            mark[b:d,a:c]=True
            per_eye.append(int(moving[b:d,a:c].sum()))
    assert len(per_eye)==q['eyes'] and min(per_eye)>0,(q['id'],tag,per_eye)
    outside=int(np.any(high[~mark]!=pane[~mark],axis=-1).sum())
    shifted=int(different[~mark].sum())
    return dict(changed=box_count(different),motion=box_count(moving),outside_motion=outside,
                outside_edit=shifted,per_eye=per_eye,includes_paper=body)


def recheck(no,save=False,run=None):
    assert no>=6
    rows,cards,_=pack()
    old_notes=sight(rows)
    base,probe,block,shots,state=signed(no,run)
    metadata=read(U/'revisions'/f'{no:02d}'/'corrections.json')
    targets=set(metadata['eyes'])
    bodies={214} if metadata['paper'] else set()
    partners={int(k):int(v) for k,v in metadata.get('closed_lash_pairs',{}).items()}
    old=baseline()
    if state['switches']:
        assert all(state['switches'][label]==old[n][2]['frames']['first']['rgb']
                   for n,label in ((44,'initial'),(47,'final')))
    reviewed=[]
    visited=set()
    for sample in shots:
        n=sample['n'];q=rows[n-1];oldpath,oldprobe,ref=old[n]
        expected_brush=rows[partners[n]-1]['id'] if n in partners else ''
        assert expected_brush==sample.get('lid_reference','')
        if expected_brush: assert partners[n] in state['accepted'] and sample['lid_us']>0
        for key in ('id','sha256','n','people','eyes','size'):
            assert q[key]==sample[key]==ref[key],(n,key)
        assert not sample['failures'] and sample['mode']==ref['mode']
        assert sample['exit_rgb']==ref['exit_rgb']==block['blank']
        assert set(sample['frames'])==set(ref['frames'])==set(TAGS)
        clocks(q,sample['natural'],ref['natural'])
        changed=[]; whole=[]; clips=0; states=[]
        images={}; record=sample['frames']
        for tag in TAGS:
            f=record[tag];g=ref['frames'][tag]
            assert all(f[k]==g[k] for k in ('state','original')),(n,tag,'pose')
            if not g['original']: assert f['channels']==g['channels'],(n,tag,'timing')
            assert f['reuse']==(f['rgb']==g['rgb'])
            if not f['reuse']: changed.append(tag)
            if 'file' in f: whole.append(tag)
            clips+=len(f.get('windows',[]))
            states.append(f['rgb'])
        assert 'art' not in changed
        if q['mode']=='static': assert len(set(states))==1 and not changed
        assert states[5]==states[7]
        assert len(set(states[2:5]))==(3 if q['eyes'] else 1)
        proof=dict(n=n,id=q['id'],mode=sample['mode'],people=q['people'],eyes=q['eyes'],prior=old_notes[n]['verdict'],
                   changed=changed,full=whole,clips=clips,natural_peaks=2*len(sample['natural']),exit_rgb=sample['exit_rgb'])
        if expected_brush:
            proof.update(lid_reference=expected_brush,lid_us=sample['lid_us'])
        if changed:
            needed=[t for t in ('high','half','shut') if q['eyes']]
            previous,_=load_images(oldpath,oldprobe,ref,dict(q,tags=needed))
            for tag in TAGS:
                if tag in needed or tag in changed:
                    images[tag]=native_frame(base,probe,q,tag,record[tag],previous.get(tag),visited)
            if q['eyes']:
                assert all(margin_stamp(images[t],q['windows'])==record[t]['outside'] for t in needed)
                assert all(record[t]['outside']==record['high']['outside'] for t in needed),(n,'outside eye motion')
                for tag in ('half','shut'):
                    proof[tag]=analyze_view(q,tag,images,previous,n in bodies)
            if n in bodies:
                assert set(whole)==set(TAGS)-{'art'}
                roll=records(RUNS/'eventtrial05'/'event.jsonl')[0]
                assert roll['id']==q['id']
                proof['paper_control']={t:record[t]['rgb']==roll['frames'][t]['rgb']
                                      for t in ('art','low','high','first','second','repeat')}
                assert all(proof['paper_control'].values()),(n,'paper-only control',proof['paper_control'])
        proof['unexpected']=[t for t in changed if n not in bodies and not (n in targets and t in ('half','shut'))]
        proof['outside_eyes']=any(proof.get(t,{}).get('outside_motion',0)>0 or
                                  (n not in bodies and proof.get(t,{}).get('outside_edit',0)>0) for t in ('half','shut'))
        reviewed.append(proof)
    assert visited==set(probe['records'])
    state.update(eyes=sorted(targets),paper=sorted(bodies),changed=[q['n'] for q in reviewed if q['changed']],
                 full=[q['n'] for q in reviewed if q['full']],clips=sum(r['clips'] for r in reviewed),
                 peaks=sum(r['natural_peaks'] for r in reviewed),unexpected=[r['n'] for r in reviewed if r['unexpected']],
                 outside=[r['n'] for r in reviewed if r['outside_eyes']],before=PREV)
    data=dump(reviewed)
    state['review_sha256']=hashlib.sha256(data).hexdigest()
    if save:
        checked(H/f'{base.name}.jsonl',data)
        checked(H/f'{base.name}.json',dump([state]))
    print(base.name,'subjects',len(shots),'changed',len(state['changed']),'whole',state['full'],
          'windows',state['clips'],'natural',state['peaks'],'unexpected',state['unexpected'],'outside',state['outside'],flush=True)
    return state


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('no',type=int)
    cli.add_argument('--label',default=None)
    cli.add_argument('--write',action='store_true')
    opts=cli.parse_args()
    recheck(opts.no,opts.write,opts.label)

