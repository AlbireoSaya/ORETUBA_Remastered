"""Numerical observations from the operator's existing approval-filtered frames.
No image creation, modification, conversion, extraction or writes.
"""
import io
import json
import numpy as np
from PIL import Image
from frozen import HERE,TEMP,P,INDEX,ROOT,require,digest,read,archive
from trace import grey

BATCHES={
    'event01':('mis72 asu68 yy_10 hiy71 e_yy_10a','b193df83031bedd5b4eaa54d7f1cb5fa8de936bcb9f8eb14ffa9f22e93e9390f',
               '55210be7931d5270f866f5c5853bc77e0047048e80e82f382999bf508dc504d4'),
    'event02':('mis72 asu68 yy_10 hiy71','73f66f32cdaf6e7a21f62e2e4a55db0ae15602826298a637f57544f0cb802fb0',
               'a22b18e855b8874f5e447637fd37739ef262bded043ad2260e72655f3b86a804'),
    'event03':('mis72 yy_10 hiy71','2c76fbb830028b8598f355e234aea54652bd35beaff8b1c9a30ccfb5fd191200',
               '0cb7a54b365e0468515d1f9cac330de7623d871582fca90ec63e5924712add69'),
}
TRIALS={'event02':('trial.json','8959e3d71dbc3f1b20b0678ee51a8578415e7d2d47604825f581b5132ce4e376'),
        'event03':('trial_second.json','52932a8a8e7aba23becef9e2db0c42a0dc697cab30d08341442911192db13904')}
SELECTED={'mis72':'event03','asu68':'event02','yy_10':'event03','hiy71':'event03','e_yy_10a':'event01'}
# Rectangles use [left,top,right,bottom), coordinates in the actual 1440x1080 captures.
CHECKS={
    'mis72':[('over_hair','shut',(474,315,487,352))],
    'asu68':[('low_210','shut',box) for box in
             ((550,469,559,478),(626,434,635,441),(622,353,628,359),(907,369,923,382))]+
             [('high_100','half',(952,317,956,323))],
    'hiy71':[('over_hair','shut',(941,235,953,256))],
    'yy_10':[('low_175','shut',(593,358,599,362)),('mean','shut',(588,338,604,355))],
}


def metrics(k,frames):
    out=[]
    for kind,phase,box in CHECKS.get(k,[]):
        x,y,u,v=box
        a=grey(frames[phase][y:v,x:u])
        b=grey(frames['normal'][y:v,x:u])
        if kind=='over_hair':
            val=int(((b<118)&(a>192)).sum())
        elif kind=='mean':
            val=round(float(a.mean()),2)
        elif kind.startswith('low_'):
            val=int((a<int(kind[4:])).sum())
        else:
            val=int((a>int(kind[5:])).sum())
        out.append(val)
    return out


def observe(masters,cards):
    require({'cg:'+k for k in SELECTED}<=masters,'capture outside primary selection')
    baseline=json.loads(archive(4)[INDEX])['items']
    baseline_hash={}
    pose={}
    evidence={}
    for tag,(keys,probe,combined) in BATCHES.items():
        root=TEMP/'release'/tag
        require(root.resolve().is_relative_to(ROOT),tag)
        samples=(root/'probe.json').read_bytes()
        config=(root/'combined.json').read_bytes()
        require(digest(samples)==probe and digest(config)==combined,tag)
        probe_data=json.loads(samples)
        require(not probe_data['errors'],tag)
        inputs=json.loads(config)['inputs']
        for name in ('paper.gdshader','surface.gd','stage.gd'):
            file='motion/cg/'+name
            require(inputs[file]==digest((P/'project'/file).read_bytes()),(tag,file))
        trial=baseline
        if tag in TRIALS:
            name,sha=TRIALS[tag]
            raw=(TEMP/'cg/r5'/name).read_bytes()
            require(digest(raw)==sha,(tag,name))
            trial=json.loads(raw)
        batch=dict(index=inputs['motion/cg/index.json'],frames={})
        for k in keys.split():
            label='cg:'+k
            require(cards[label]['sha256']==trial[label]['sha256']==baseline[label]['sha256'],k)
            final=SELECTED[k]==tag
            if final:
                require(cards[label]==trial[label],('selected version changed',label))
            frames={}
            hashes={}
            for phase,closure in [('normal',0.),('half',.5),('shut',1.)]:
                key=k+'-'+phase
                s=probe_data['records'][key]
                ext=s['extra']
                require(ext['requested']==ext['id']==label and ext['size']==cards[label]['size'],key)
                require(ext['ready'] and ext['mode']=='dynamic' and not ext['error'],key)
                require(ext['eyes']==sum(len(p['eyes']) for p in cards[label]['people']),key)
                require([c['closure'] for c in ext['channels']]==[closure]*len(cards[label]['people']),key)
                fixed=[{n:z for n,z in c.items() if n!='closure'} for c in ext['channels']]
                require(pose.setdefault(k,fixed)==fixed,key)
                path=(root/(key+'.png')).resolve()
                require(path.parent==root.resolve(),key)
                data=path.read_bytes()
                require(digest(data)==s['png'],key)
                if phase=='normal':
                    require(baseline_hash.setdefault(k,s['png'])==s['png'],key)
                with Image.open(io.BytesIO(data)) as im:
                    require(im.size==(1440,1080) and im.mode in ('RGB','RGBA'),key)
                    frames[phase]=np.asarray(im)[:,:,:3]
                hashes[phase]=s['png']
            require(len(set(hashes.values()))==3,('no change',tag,k))
            batch['frames'][k]=dict(selected=final,png=hashes,metrics=metrics(k,frames))
        evidence[tag]=batch
    return evidence


def inspect(masters,cards):
    result=observe(masters,cards)
    require(result==read(HERE/'observed.json'),'sampling evidence changed')
    for k in sorted(CHECKS):
        a=result['event01']['frames'][k]['metrics']
        b=result[SELECTED[k]]['frames'][k]['metrics']
        require(b[0]<a[0],('no corner improvement',k))
        if k=='asu68':
            require(all(n>0 for n in a) and not any(b),k)
        if k=='yy_10':
            require(not b[0] and abs(b[1]-a[1])<=1.,k)
        print(k,'event01',a,'selected',SELECTED[k],b)
    print('36 sampled frames, five distinct primary IDs; normal PNG and body channels stable')
