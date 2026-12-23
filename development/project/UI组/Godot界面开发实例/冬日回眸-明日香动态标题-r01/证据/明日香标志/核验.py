"""Audit the ASU21 and ASU20 logo correction with the shared private desktop runner."""
from pathlib import Path
from types import SimpleNamespace
from PIL import Image
import sys, json, re, hashlib
import numpy as np

sys.dont_write_bytecode=True
E=Path(__file__).resolve().parent
R=E.parents[1]
sys.path.insert(0,str(R/'工具'))
import 七景标志验收 as previous
from 七景标志验收 import guard, digest, source, read, receipt, write, IDS, rgb, bbox, PACKAGE, PROJECT
assert sys.flags.optimize==0
assert digest(Path(previous.__file__))=='d257c54e893816bf268273e62210c099ab77be99dc3f0494f92bfd441309e344'
B=previous.E
T=guard.ROOT/'临时/Wingless-15-AsukaLogo/release'
P=previous.T/'logos01'
Q=previous.BEFORE
BASE=B/'冻结清单.sha256'
assert digest(BASE)=='214c93dcbd64fb8a9a18a59f74be66c8da830edb534aa5931484b9586ddd173d'
pins={k:v for v,k in [s.split('  ',1) for s in BASE.read_text('utf8').splitlines()]}
old={k[8:]:v for k,v in pins.items() if k.startswith('project/')}
new=dict(old)
new['menu/layout.gd']='d9d36b6561adce16998ca5b844e76bfb18021ad7369ae0a5238dcc6f0dc184f6'
guard.TEMP=T
guard.BASELINE=pins
guard.MUTABLE={'menu/layout.gd'}
log=E/'运行'
log.mkdir(exist_ok=True)
assert source()==new and len(pins)==156
assert digest(E/'更新前文本/layout.gd.txt')==old['menu/layout.gd']
assert digest(E/'更新前文本/当前版本.md.txt')=='2c5b5d82cc352a6f2c8e612d445d574a35bc0c84aaef87809a045f8c76887089'
guard.validate_base('sample')

def run(mode,label,verified='',actions=()):
    opts=SimpleNamespace(mode=mode,label=label,actions=actions,frames=390,
        scenes=','.join(str(n) for n in range(15)),cases='title,at-207',script="",
        verified=verified,timeout=120,capture=False)
    guard.run(opts)
    info=receipt(T/label,mode)
    if mode!='native':write(log/(label+'.json'),info)
    return info

def compare(label):
    baseline=read(B/'同相位核对.json')
    assert digest(B/'同相位核对.json')=='376e92db4dfa98a0da51a08f5f193f8d6248ace5ea1be35dedc2b9d84aa95f77'
    report=receipt(T/label,'sample')
    assert read(P/'launch.json')['before']==read(P/'result.json')['after']==old
    prev=read(P/'probe.json')['records']
    current=report['data']['records']
    assert len(current)==30 and current==prev
    rows={}
    for idx,name in enumerate(IDS):
        pair=[]
        for k in ['-title','-at-207']:
            former=P/(name+k+'.png')
            revised=T/label/(name+k+'.png')
            assert digest(former)==baseline[name]['after_title' if k=='-title' else 'raw']
            pair.append((former,revised))
        (a,b),(c,d)=pair
        assert c.read_bytes()==d.read_bytes()
        assert (a.read_bytes()==b.read_bytes())==(idx>=2)
        rows[name]=dict(old=digest(a),new=digest(b),raw=digest(d),visible_same=idx>=2,hidden_same=True)
        if idx<2:
            prev_img,now_img,raw=rgb(a),rgb(b),rgb(d)
            delta=np.any(prev_img!=now_img,axis=2)
            assert not delta[549:,1038:].any()
            # The old summer emblem extended below the menu rule at the far left.
            allowed=np.zeros_like(delta)
            allowed[300:549,1150:]=True
            if idx==0:allowed[350:610,:310]=True
            else:allowed[:190,:730]=True
            assert not (delta & ~allowed).any()
            assert np.array_equal(now_img[:,:1038],raw[:,:1038]) if idx==0 else np.array_equal(now_img[:549,1038:],raw[:549,1038:])
            logo=np.any(now_img!=raw,axis=2)
            logo[549:,:]=False
            box=bbox(logo)
            rows[name].update(bounds=box,changed=int(delta.sum()),unchanged_menu=True)
            if idx==0:
                assert 1160<=box[0]<=1200 and 303<=box[1]<=339 and box[2]<=1439 and 510<=box[3]<549
                assert logo[330:415].any() and logo[440:525].any()
            else:
                winter=Q/'asu20-title.png'
                assert digest(winter)==baseline[name]['before_title'] and winter.read_bytes()==b.read_bytes()
                rows[name]['restored']=digest(winter)
    write(E/'同相位核对.json',rows)
    print('Matched 13 titles, 15 hidden and winter original',rows['asu21']['bounds'],rows['asu20']['bounds'])

def freeze(label):
    info=receipt(T/label,'export')
    guard.verify_pack(PACKAGE/'AsukaMotion.pck',source())
    pack={'Windows/'+k:v for k,v in info['package'].items()}
    fixed={'project/'+k:v for k,v in source().items()}|pack
    assert fixed.keys()==pins.keys()
    assert sorted(k for k,v in pins.items() if fixed[k]!=v)==['Windows/AsukaMotion.pck','project/menu/layout.gd']
    data=''.join(f'{v}  {k}\n' for k,v in sorted(fixed.items())).encode()
    dest=E/'冻结清单.sha256'
    if not dest.exists():dest.write_bytes(data)
    assert dest.read_bytes()==data
    print(digest(dest),pack['Windows/AsukaMotion.pck'],(PACKAGE/'AsukaMotion.pck').stat().st_size)

def stills(label):
    # Keep the existing launcher, observer, private desktop, polling and cleanup.
    # Request PNG output. The release template chooses its own capture size.
    original=guard.LAUNCH['run_private_observed']
    def png_output(cmd,cwd,env,**kw):
        assert cmd[0]==str(PACKAGE/'AsukaMotion.exe') and cwd==PACKAGE and '--script' not in cmd
        assert env['ASUKA_CASE']=='native' and env['ASUKA_OUTPUT']==str(T/label)
        frames=T/label/'png'
        frames.mkdir()
        actual=cmd+['--borderless','--resolution','1440x1080','--position','0,0',
                    '--write-movie',str(frames/'view.png'),'--fixed-fps','12','--max-fps','12','--','--sample-size']
        write(T/label/'actual-command.json',actual)
        return original(actual,cwd,env,**kw)
    guard.LAUNCH['run_private_observed']=png_output
    try:
        run('native',label,actions=['3.1:key=0x31','1.20:mark','0.20:key=0x32','1.70:mark','0.25:close'])
    finally:
        guard.LAUNCH['run_private_observed']=original
    info=receipt(T/label,'native')
    info['cmd']=[v.replace(str(T/label),'<run>').replace(str(guard.ROOT),'<workspace>') for v in read(T/label/'actual-command.json')]
    write(log/(label+'.json'),info)
    print([e["window"]["title"] for e in info["events"]])

def select_frames(label):
    report=read(log/(label+'.json'))
    assert report['package']=={p.name:digest(p) for p in PACKAGE.iterdir()}
    events=report["events"]
    assert [e["action"] for e in events]==["key=0x31","mark","key=0x32","mark","close"]
    out=E/'Windows'
    out.mkdir(exist_ok=True)
    summary={}
    def scaled(path):
        with Image.open(path) as im:
            return np.asarray(im.convert("RGB").resize((1080,810),Image.Resampling.LANCZOS),dtype=np.int16)
    for j,key in enumerate(['asu21','asu20']):
        n=int(re.search(r'MovieWriter: Frame (\d+)',events[j*2+1]['window']['title'])[1])-1
        raw=T/label/'png'/f'view{n:08d}.png'
        with Image.open(raw) as im:assert im.size==(1080,810)
        a=scaled(raw)
        prev,now=[scaled(f/(key+'-title.png')) for f in (P,T/'asu01')]
        regions=[(880,240,1080,318),(880,325,1080,398)] if not j else [(15,12,280,119),(280,12,535,119)]
        score=[]
        for x,y,u,v in regions:
            mae=[round(float(np.abs((a-b)[y:v,x:u]).mean()),4) for b in (prev,now)]
            assert mae[1]<mae[0],(key,mae)
            score.append(mae)
        full=float(np.abs(a-now).mean())
        assert full<12
        dest=out/(key.upper()+'.png')
        if not dest.exists():dest.write_bytes(raw.read_bytes())
        assert digest(raw)==digest(dest)
        summary[key]=dict(frame=n,sha256=digest(raw),dimensions=[1080,810],regions_xyxy=regions,prior_current_MAE=score,full_MAE=round(full,5))
    write(E/'Windows帧核对.json',summary)
    print(summary)

if __name__=="__main__":
    op,label=sys.argv[1:3]
    if op=='sample':
        run('sample',label)
        compare(label)
    elif op=='export':
        assert guard.app_idle() and digest(PACKAGE/'AsukaMotion.pck')==pins['Windows/AsukaMotion.pck']
        compare(sys.argv[3])
        run('export',label,verified=sys.argv[3])
        freeze(label)
    elif op=='native':stills(label)
    elif op=='frames':select_frames(label)
    else:raise ValueError(op)
