"""WINGS15-Logo. Reuse the original guard; never change the previous trial evidence."""
from pathlib import Path
import json, sys, re, subprocess, math
import numpy as np
from PIL import Image

sys.dont_write_bytecode=True
import 十四景运行 as guard
from 十四景运行 import PROJECT, STUDY, PACKAGE, ROOT, TOOLS, IDS, digest, source, write

assert sys.flags.optimize==0
assert digest(TOOLS/'十四景运行.py')=='71bd298bde930a0516de05b5403f1179a5b9874346136a4927eb9866632181b3'
assert digest(TOOLS/'十四景采样.gd')=='9ae090e131ca9018d41c43b8b2e0ac2c487de4ff76d2c0e86ce69577f0ed8c4b'
E=STUDY/'证据/七景标志'
T=ROOT/'临时/Wingless-15-Logo/release'
BEFORE=guard.TEMP/'logo_before'
PREVIOUS=STUDY/'证据/十四景/冻结清单.sha256'
assert digest(PREVIOUS)=='aabc58be3bb643148f13150583c07739bb8ccde378c4247047a7f313edfb7b42'
BASE={k:v for v,k in [row.split('  ',1) for row in PREVIOUS.read_text('utf8').splitlines()]}
OLD={k[8:]:v for k,v in BASE.items() if k.startswith('project/')}
assert len(BASE)==156 and len(OLD)==151
CHANGED=[1,2,3,4,9,11,12]
guard.TEMP=T
guard.BASELINE=BASE
guard.MUTABLE={'menu/menu.gd','menu/layout.gd'}
# The shared portable SDK remains in its original isolated location.
def read(p):
    return json.loads(p.read_bytes())

def preflight():
    guard.validate_base('sample')
    actual=source()
    assert actual==dict(OLD,**{"menu/layout.gd":"cb7673e0970688aa550363f94909df765d6cedf9c9abd9232ef3e39f15c6773c"})
    assert {p.name for p in PACKAGE.iterdir()}=={k[8:] for k in BASE if k.startswith("Windows/")}
    for k in guard.MUTABLE:
        assert digest(E/'更新前文本'/(Path(k).name+'.txt'))==OLD[k]
    assert digest(E/'更新前文本/当前版本.md.txt')=='2960c1101508aa4bdd1c32812a37c05ec92899249078163380a90730eb046f30'

def invoke(mode,label,verified="",actions=()):
    from types import SimpleNamespace
    preflight()
    assert mode in ('sample','panels','export','native')
    if mode=="export":
        assert verified and src_test(verified,False)
        assert guard.app_idle()
    options=SimpleNamespace(mode=mode,label=label,actions=actions,frames=390,
        scenes=','.join(str(n) for n in range(15)),cases='title,at-207',script="",
        verified=verified,timeout=165,capture=mode=='native')
    guard.run(options)

def receipt(d,mode,old=False):
    first=read(d/'launch.json')
    last=read(d/'result.json')
    assert first["mode"]==mode and last["source_unchanged"]
    assert first["before"]==last["after"]==(OLD if old else source())
    assert first['runner']==digest(TOOLS/'十四景运行.py') and first['probe']==digest(TOOLS/'十四景采样.gd')
    assert not last["errors"] and last["samples"]>0
    seat=last["terminal"]
    assert all(seat[k] for k in ('desktop_owned','desktop_closed','desktop_handle_closed','cleanup_ok'))
    assert not any(seat[k] for k in ('errors','timed_out','launch_error','observer_errors','returncode'))
    assert seat["desktop_mode"]=='private' and seat["desktop_name"].startswith('d77_private_')
    assert not re.search('WARNING:|ERROR:',(d/'godot.log').read_text('utf8'))
    if mode in ('native','export'):
        assert last['package']=={p.name:digest(p) for p in PACKAGE.iterdir()}
    if mode=='native':
        assert first['cmd'][0]==str(PACKAGE/'AsukaMotion.exe') and '--script' not in first['cmd']
    data=read(d/'probe.json') if (d/'probe.json').exists() else {}
    if data:
        assert not data['errors'] and data["details"]["profile"].lower().startswith((d/"roaming").as_posix().lower())
        data["details"]["profile"]="<run>/roaming/Wingless/AsukaMotion-r01"
    return dict(mode=mode,terminal=seat,runner=first["runner"],probe=first["probe"],samples=last["samples"],
        cmd=[v.replace(str(d),'<run>').replace(str(ROOT),'<workspace>') for v in first["cmd"]],
        events=last["events"],package=last.get("package"),data=data,metrics=last["metrics"])

def rgb(p):
    with Image.open(p) as im:
        assert im.size==(1440,1080)
        return np.asarray(im.convert("RGB"))

def bbox(diff):
    yy,xx=np.where(diff)
    if not len(xx):return None
    return [int(xx.min()),int(yy.min()),int(xx.max()),int(yy.max())]

def src_test(label,save=True):
    preflight()
    a,b=receipt(BEFORE,'sample',True),receipt(T/label,'sample')
    records=[p['data']['records'] for p in (a,b)]
    assert set(records[0])==set(records[1]) and len(records[0])==30
    verified={}
    for idx,key in enumerate(IDS):
        names=[key+'-title',key+'-at-207']
        for k in names:
            assert records[0][k]==records[1][k],k
            assert records[0][k]['scene_id']==key and records[0][k]['t']==2.07 and not records[0][k]['transition']
        assert records[0][names[0]]['title'] and not records[0][names[1]]['title']
        paths=[[d/(k+'.png') for k in names] for d in [BEFORE,T/label]]
        (old,raw),(new,bare)=[[rgb(p) for p in row] for row in paths]
        assert np.array_equal(raw,bare),key
        delta=np.any(old!=new,axis=-1)
        assert bool(delta.any())==(idx in CHANGED),(key,bbox(delta))
        new_box=None
        if idx in CHANGED:
            # Seven right-hand menus use the same top rule and button area.
            # Compare every pixel under the rule, not just a sample of the glyphs.
            assert not delta[549:,1038:].any(),key
            right=np.any(new!=bare,axis=-1)
            right[549:]=False
            new_box=bbox(right)
            assert new_box and new_box[0]>900 and new_box[3]<549,(key,new_box)
            assert not np.any(new[549:,:1038]!=bare[549:,:1038]),key
            assert np.any(right[:int((new_box[1]+new_box[3])/2)]) and np.any(right[int((new_box[1]+new_box[3])/2):])
        verified[key]=dict(title_changed=idx in CHANGED,raw_equal=True,changed_pixels=int(delta.sum()),
            changed_bounds=bbox(delta),new_logo_bounds=new_box,
            before_title=digest(paths[0][0]),after_title=digest(paths[1][0]),raw=digest(paths[1][1]))
    assert len([k for k,v in verified.items() if v["title_changed"]])==7
    if save:
        write(E/'同相位核对.json',verified)
        log=E/'运行';log.mkdir(exist_ok=True)
        write(log/'原位调前.json',a)
        write(log/(label+'.json'),b)
    return verified

def native_plan():
    # Virtual keys reach only the owned Engine HWND. Hold before each mark.
    plan=['4.0:key=0x32','1.6:mark','0.2:key=0x33','3.6:mark','0.2:key=0x09','1.5:mark',
          '0.2:key=0x34','1.5:mark','0.2:key=0x36','1.4:key=0x09','1.5:mark',
          '0.2:key=0x37','1.4:key=0x09','1.5:mark','0.2:key=0x38','1.5:mark']
    plan+=['0.2:key=0x73','0.6:mark','0.15:key=0x48','0.65:mark','0.15:key=0x48','0.65:mark',
           '0.15:key=0x70','0.8:mark','0.15:key=0x70','0.7:mark','0.2:close']
    return plan

def freeze(label):
    preflight()
    report=receipt(T/label,'export')
    assert read(T/label/'result.json')['deployment']==dict(previous=BASE['Windows/AsukaMotion.pck'],
            current=digest(PACKAGE/'AsukaMotion.pck'),exe_unchanged=True)
    guard.verify_pack(PACKAGE/'AsukaMotion.pck',source())
    manifest={'project/'+k:v for k,v in source().items()}
    manifest.update({'Windows/'+k:v for k,v in report['package'].items()})
    assert set(manifest)==set(BASE)
    changed={k:v for k,v in manifest.items() if BASE[k]!=v}
    assert 'Windows/AsukaMotion.pck' in changed and 'project/menu/layout.gd' in changed
    data=''.join(f"{v}  {k}\n" for k,v in sorted(manifest.items())).encode()
    dst=E/'冻结清单.sha256'
    if not dst.exists():dst.write_bytes(data)
    assert dst.read_bytes()==data
    write(E/'运行'/(label+'.json'),report)
    return dict(sha256=digest(dst),files=len(manifest),changed=changed,pck_bytes=(PACKAGE/'AsukaMotion.pck').stat().st_size)

def read_native(label):
    import hashlib, io
    report=receipt(T/label,"native")
    marks=[ev['movie_frame']-2 for ev in report['events'] if ev['action']=='mark']
    assert len(marks)==12
    video=T/label/'native.avi'
    frames=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
        '-show_entries','packet=pts,pos,size,data_hash','-show_data_hash','sha256','-of','json',str(video)]))['packets']
    table={int(f['pts']):f for f in frames}
    def load(p):
        with Image.open(p) as im:return np.asarray(im.convert("RGB").resize((1080,810),Image.Resampling.LANCZOS),dtype=np.int16)
    tested={}
    samples={}
    out=E/'Windows'
    for i,(n,tag) in enumerate(zip(marks,[IDS[i] for i in CHANGED]+['pause','hide','restore','panel','back'])):
        packet=table[n]
        with video.open('rb') as f:
            f.seek(int(packet['pos'])); jpg=f.read(int(packet['size']))
        h=hashlib.sha256(jpg).hexdigest()
        assert h==packet['data_hash'].split(':')[-1],(n,h,packet)
        assert Image.open(io.BytesIO(jpg)).size==(1080,810)
        row={'frame':n,'sha256':h}
        if i<7:
            actual=load(io.BytesIO(jpg))
            def image(d):return load(d/(tag+'-title.png'))
            old,new=image(BEFORE),image(T/'logos01')
            def loss(ref,a,b):return round(float(np.abs(actual[a:b,881:1078]-ref[a:b,881:1078]).mean()),4)
            for name,top,bottom in [('original',245,314),('quest',325,394)]:
                pair=[loss(v,top,bottom) for v in (old,new)]
                row[name+'_old_new_MAE']=pair
                assert pair[0]>pair[1],(tag,name,pair)
            row['frame_MAE']=round(float(np.abs(actual-new).mean()),4)
            assert row['frame_MAE']<22,(tag,row['frame_MAE'])
            samples[tag]=jpg
        tested[tag]=row
    assert tested['pause']['sha256']==tested['restore']['sha256']==tested['back']['sha256']
    assert len({tested[k]['sha256'] for k in ('pause','hide','panel')})==3
    out.mkdir(exist_ok=True)
    for key,data in samples.items():
        path=out/(key.upper()+'.jpg')
        if not path.exists():path.write_bytes(data)
        assert path.read_bytes()==data
    write(E/'运行'/(label+'.json'),report)
    write(E/'Windows帧核对.json',dict(avi=digest(video),checks=tested))
    return tested

if __name__=='__main__':
    op,label=sys.argv[1:3]
    if op=='sample':
        invoke('sample',label)
        print({k:v['new_logo_bounds'] for k,v in src_test(label,False).items()})
    elif op=='verify':
        print({k:v['new_logo_bounds'] for k,v in src_test(label).items()})
    elif op=='panels':
        invoke('panels',label)
    elif op=='export':
        assert guard.app_idle()
        invoke('export',label,verified=sys.argv[3])
        print(freeze(label))
    elif op=='native':
        invoke('native',label,actions=native_plan())
    elif op=='frames':print(read_native(label))
    else:raise ValueError(op)
