"""Offline evidence checks. Images are read at native resolution with no resampling."""
import collections
import hashlib
import json
import wave
from pathlib import Path
import numpy as np
from PIL import Image

LABELS = ['开始游戏','继续游戏','读取存档','流程图','鉴赏模式','系统设置','退出游戏']
ROIS = {'full':(0,0,1440,1080),'brand':(80,75,418,196),'quest':(46,205,406,328),
        'menu':(23,385,438,875),'flower':(28,390,99,452),'version':(82,1020,174,1055),
        'background':(480,0,1440,1080),'continue':(23,455,438,525)}


def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def viewport(p):
    with Image.open(p) as im:
        assert im.size in [(1920,1080),(1440,1080)], (p,im.size)
        offset=(im.width-1440)//2
        return np.asarray(im.convert('RGB'),dtype=np.int16)[:,offset:offset+1440,:]


def compare(dest, here, check):
    reference=here.parents[5]/'UI组/六套界面体验稿-r01/风中的阳伞-初始标题-r05/风中的阳伞.png'
    expected=viewport(reference)
    frame=viewport(dest/'ready.png')
    title=dest/'title.png'
    if title.exists():
        check(np.array_equal(viewport(title),frame),'title equals native viewport')
    delta=np.abs(expected-frame)
    report={'reference':str(reference),'sha256':digest(reference),'regions':{}}
    for name,(x,y,x2,y2) in ROIS.items():
        a=delta[y:y2,x:x2,:]
        report['regions'][name]={'mean_abs':round(float(a.mean()),5),'max':int(a.max()),
                                 'pixels_over_8':int((a.max(axis=2)>8).sum()),
                                 'pixels':int(a.shape[0]*a.shape[1])}
    # Compute a second comparison excluding just the continue row that becomes
    # translucent in a profile with no saved progress.
    delta[455:525,23:438,:]=0
    report['mae_excluding_continue']=round(float(delta.sum()/(3*(1440*1080-415*70))),5)
    check(report['mae_excluding_continue']<=1,'reference MAE outside continue row <=1')
    for name in ('brand','quest','flower','version'):
        check(report['regions'][name]['mean_abs']<4, name+' visual')
    return report


def audio(dest, data, case, check):
    mix=data['mix']
    raw=np.fromfile(dest/'mix.f32',dtype='<f4').reshape(-1,2)
    check(np.isfinite(raw).all() and len(raw)==mix['frames'] and not mix['discarded'],'captured complete stereo mix')
    rate=int(data['rate'])
    if not (dest/'mix.wav').exists():
        with wave.open(str(dest/'mix.wav'),'wb') as f:
            f.setparams((2,2,rate,0,'NONE','not compressed'))
            f.writeframes(np.rint(np.clip(raw*32768,-32768,32767)).astype('<i2').tobytes())
    modes={'keyboard':'Touch','mouse':'Touch','open':'Open','back':'Return','dialog':'Open',
           'cancel':'Return','logo':'Touch','select':'Open','dismiss':'Return'}
    if case in ('muted','zero'): modes={}
    if case=='nohover': modes={k:v for k,v in modes.items() if v!='Touch'}
    groups=collections.defaultdict(list)
    for p in data['play']:
        groups[p['action']].append(p['path'].split('/')[-1])
        check('/ParasolAudio/' in p['path'],p['action']+' uses title player')
    check({k:[v] for k,v in modes.items()}==dict(groups),'event-specific cue counts')
    check([(p['action'],p['cue'].capitalize()) for p in data['signals']]==list(modes.items()),'signal count matches expected cues')
    windows={}
    events=[e for e in data['events'] if e[2]>=0]
    for (key,t,a),(_,t2,b) in zip(events,events[1:]):
        if b<=a:continue
        clip=raw[a:b]
        peak=float(np.max(np.abs(clip)))
        windows[key]={'peak':round(peak,7),'rms':round(float(np.sqrt(np.mean(clip**2))),7),
                      'frames':b-a,'active':int((np.abs(clip).max(axis=1)>0.0001).sum())}
        check((peak>0.0001)==(key in modes),key+' mix activity')
    check(not set(modes)-set(windows),'mix covers expected events')
    check(float(np.max(np.abs(raw)))<1.,'no digital clipping')
    s=data['states']
    check(s['keyboard']['focus'].endswith('/Button3') and s['mouse']['focus'].endswith('/Button6'),'audio input navigation')
    check(s['settings']['overlay']=='Settings' and not s['returned']['overlay'],'settings open and close')
    check(s['dialog']['confirm'] and not s['cancel']['confirm'],'exit open and cancel')
    check(len(s['select']['products'])==2 and not s['dismiss']['products'],'product open and close')
    return {'mix':mix,'rate':rate,'events':dict(groups),'windows':windows,'wav':digest(dest/'mix.wav'),
            'master_db':s['ready']['master_db'],'ui_db':s['ready']['ui_db'],'ui_mute':s['ready']['ui_mute']}


def assess(dest, case, donor, here):
    checks={}
    def check(value, label):
        checks[label]=bool(value) and checks.get(label,True)
    launch=read(dest/'launch.json')
    terminal=read(dest/'terminal.json')
    report={'case':case,'checks':checks,'pck':launch['pck'],'inputs':{p.name:digest(p) for p in [here/'run.py',here/'assess.py',dest/'launch.json',dest/'terminal.json']}}
    check(terminal['pck']==launch['pck'],'runtime package')
    check(terminal['cleanup_ok'] and terminal['desktop_closed'] and not terminal['observer_errors'] and not terminal['errors'] and terminal['returncode']==0,'native exit and cleanup')
    check(Path(terminal['log']).is_relative_to(dest),'isolated game log')
    check(Path(launch['profile']).is_relative_to(dest/'roaming'),'isolated profile')
    if case in ('cold','saved','menus','installed'):
        report['visual']=compare(dest,here,check)
    if case=='installed':
        check(len(launch['args'])==1 and launch['probe'] is None,'no arguments and no autoload')
        check(len(terminal['stages'])==4 and terminal['stages'][-1]['action']=='click=950,628','exit from confirmation')
        check(float(np.abs(viewport(dest/'quit.png')-viewport(dest/'ready.png')).mean())>5,'confirmation changes screen')
    else:
        data=read(dest/'result.json')
        report['inputs']['result.json']=digest(dest/'result.json')
        report['inputs']['probe.gd']=digest(dest/'probe.gd')
        check(launch['probe']==report['inputs']['probe.gd'],'probe hash')
        check(data['audio']=='Dummy' and data['case']==case and data['ok'],'Dummy and probe status')
        s=data['states']
        if case!='early':
            ready=s['ready']
            check([b[1] for b in ready['buttons']]==LABELS,'seven controls')
            check([b[2] for b in ready['buttons']]==[False, case!='saved',False,False,False,False,False],'continue availability')
            check(ready['visible'] and ready['available'] and not ready['overlay'] and not ready['status'] and not ready['confirm'] and not ready['products'] and not ready['playing'],'title by default')
            check(ready['focus'].endswith('/Button1'),'default focus')
        if case in ('cold','saved'):
            report['rings']=data['rings']
            check(not any(p['action'] in ('boot','title','ready') for p in data['play']+data['signals']),'silent handoff')
            shots=[viewport(dest/(k+'.png')) for k in ('dual','rotate','ready')]
            for key in ('StartRing','ContinueRing'):
                r=data['rings'][key]
                check(r['transparent_input'] and r['loading']<r['on']<r['resolved']<r['hidden'] and 'fade_out' in r and 'fade_in' in r, key+' lifecycle')
                x,y=map(lambda z:round(float(z)),r['center'].strip('()').split(','))
                first,second,stable=[im[y-22:y+22,x-22:x+22] for im in shots]
                changed=int((np.abs(first-second).max(axis=2)>4).sum())
                r['motion_pixels_over_4']=changed
                check(changed>12 and np.abs(stable-first).max()>12,key+' native motion')
            if case=='saved':
                check(report['visual']['regions']['continue']['mean_abs']<4,'active continue visual')
                check([p['path'].split('/')[-1] for p in data['play'] if p['action']=='continue']==['Open'],'single continue cue')
                check(not any(p['path'].endswith('/Back') for p in data['play'] if p['action'] not in ('home','return-accept')),'no automatic back during continue')
                expected=read(donor/'result.json')['frames']['body']
                check(s['restored']['playing'] and all(s['restored'][k]==expected[k] for k in ('line','content')),'exact continue position and text digest')
                check(s['home']['confirm'] and s['returned']['visible'] and not s['returned']['playing'] and not s['returned']['buttons'][1][2],'returned to title with progress')
        elif case=='menus':
            check(not any(p['action'] in ('hide','show','disabled') for p in data['play']),'silent hide and disabled')
            actions={p['action'] for p in data['play']}
            check(all('/ParasolAudio/' in p['path'] for p in data['play']),'title transitions only play new audio')
            check(len(actions)==len(data['play'])==len(data['signals']),'one cue per gesture')
            check(s['disabled']['visible'] and not s['disabled']['confirm'] and not s['disabled']['playing'],'disabled continue ignored')
            for tag,item in [('down','Button3'),('up','Button1'),('tab','Products')]:
                check(s[tag]['focus'].endswith('/'+item),tag+' navigation')
            check(s['hidden']['looking'] and s['hidden']['backdrop'] and not s['hidden']['visible'] and s['unhidden']['visible'] and not s['unhidden']['confirm'],'hide and restore')
            for tag in ('logo1','logo2'):
                check(set(s[tag]['products'])=={'main','prelude-intake'} and not s[tag]['visible'],tag+' choices')
                check(s[tag+'-back']['visible'] and s[tag+'-back']['focus'].endswith('/Button1'),tag+' return')
            for i,overlay in enumerate(['Slots','Navigation','Gallery','Settings',''],3):
                tag='menu'+str(i)
                check(s[tag+'-hover']['focus'].endswith('/Button'+str(i)),tag+' pointer focus')
                check(s[tag]['overlay']==overlay and s[tag]['confirm']==(i==7),tag+' action')
                b=s[tag+'-back']
                check(not b['overlay'] and not b['confirm'] and b['visible'] and b['focus'].endswith('/Button'+str(i)),tag+' return')
            check(s['menu3']['slots']==6 and s['menu3']['mode']=='load','six load slots')
            check(data['photos']['window']['size']=='(1280, 960)' and s['window']['visible'],'windowed view')
        elif case in ('start','early'):
            check([p['cue'] for p in data['signals']]==['open'] and [p['path'].split('/')[-1] for p in data['play']]==['Open'],'single opening cue')
            p=data['poem']
            check(p['scene']=='op.sob' and p['steps'] and p['layers'] and not p['skip'] and (dest/'poem.png').is_file(),'live opening poem')
        else:
            report['audio']=audio(dest,data,case,check)
    report['screens']={p.name:digest(p) for p in dest.glob('*.png')}
    report['issues']=[k for k,v in checks.items() if not v]
    report['ok']=not report['issues']
    return report
