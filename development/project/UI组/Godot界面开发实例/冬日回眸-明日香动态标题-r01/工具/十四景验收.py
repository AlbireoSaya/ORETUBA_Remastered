"""WINGS14 · 十五景. Verify staged private runs and the single in-place export."""
from pathlib import Path
import argparse
import json
import shutil
import statistics
import subprocess
import sys
import re
import math

sys.dont_write_bytecode=True
from 十四景运行 import BASELINE, STUDY, PROJECT, EVIDENCE_ROOT as E, TEMP as T, ROOT, PACKAGE, SEED, IDS
from 十四景运行 import digest, source, inventory, verify_pack, write, validate_base

def read(p):
    return json.loads(p.read_bytes())

def run_receipt(label, mode, package=False):
    d=T/label
    first=read(d/'launch.json')
    last=read(d/'result.json')
    assert first['mode']==mode and first['before']==last['after']==source() and last['source_unchanged']
    terminal=last['terminal']
    assert terminal['desktop_mode']=='private' and terminal["desktop_name"].startswith("d77_private_")
    assert all(terminal[k] for k in ('desktop_owned','desktop_closed','desktop_handle_closed','cleanup_ok'))
    assert not any(terminal[k] for k in ('errors','timed_out','launch_error','observer_errors','returncode'))
    assert not last['errors'] and last['samples']>0
    log=(d/'godot.log').read_text('utf8')
    assert 'SCRIPT ERROR' not in log and 'ERROR:' not in log and 'Missing stage component' not in log
    if package:
        assert last['package']=={p.name:digest(p) for p in PACKAGE.iterdir() if p.is_file()}
        if mode=='native':
            assert first['cmd'][0]==str(PACKAGE/'AsukaMotion.exe') and '--script' not in first['cmd']
            assert any('我们没有翅膀 · 十五景' in e.get('window',{}).get('title','') for e in last['events'])
        if mode=='export':
            assert last['deployment']==dict(previous=BASELINE['Windows/AsukaMotion.pck'],current=last['package']['AsukaMotion.pck'],exe_unchanged=True)
    q=read(d/'probe.json') if (d/'probe.json').exists() else {}
    if q:
        assert not q['errors'] and q['details']['profile'].lower().startswith((d/'roaming').as_posix().lower())
        q['details']['profile']='<run>/roaming/Wingless/AsukaMotion-r01'
    return dict(mode=mode,cmd=[s.replace(str(d),'<run>').replace(str(ROOT),'<workspace>') for s in first['cmd']],
                terminal=terminal,metrics=last['metrics'],samples=last['samples'],runner=first['runner'],
                external_probe=first['probe'],probe=q,events=last['events'],package=last.get("package",{}))

def required(idx):
    return set((['summer','summer_pose','summer_air'] if idx==0 else ['hair','face','pose','air'] if idx==1 else
               ['group','group_body','group_air'] if idx==14 else ['locks','eyes','body','light'])+['menu'])

def settled(p,idx):
    assert p['scene_index']==idx and p['scene_id']==IDS[idx] and p['scene_count']==15
    assert not p['transition'] and not p['retiring_scenes']
    assert sorted(p['resident_scenes'])==([0,1] if idx<2 else [0,1,idx]), p
    assert set(p['ready_modules'])==required(idx) and p['overlay'],(idx,p['ready_modules'])

def controls(label,q):
    d=T/label
    rec=q['records']
    menu=q['details']['menu_trace']
    for op in ('hover','press','release'):
        seq=[v for v in menu if v[0]==op]
        assert len(seq)==8
        for _,i,a,b,y in seq:
            w=min(i/6,1)
            assert abs(a-(w if op=='hover' else 1))<1e-5
            assert abs(b-(0 if op=='hover' else w if op=='press' else 1-w))<1e-5
            assert abs(y-1.5*b)<1e-5
    assert rec["menu-release"]["notice"]==1
    assert rec["group-panel"]["panel"] and rec["rapid-end"]["scene_index"]==8
    assert rec["panel-keys"]["panel"] and rec["panel-keys"]["scene_index"]==3
    assert len([k for k in rec if k.startswith('key-')])==15
    for k,p in rec.items():
        if k in ("requested","halfway") or k.startswith('reveal-'):
            assert p['transition'] and len(p['resident_scenes'])<=4
        else:
            settled(p,p['scene_index'])
    assert all(rec[k]['scene_index']==rec[k]['target_index']==0 and rec[k]['loading_index']==-1 for k in ('cancelled','reversed','expression-cancelled'))
    assert q["details"]["pending_expression"]["target_index"]==7
    assert q["details"]["expression_cache"]==[],q["details"]["expression_cache"]
    items={}
    for i,name in enumerate(IDS):
        rows=[rec[k+'-'+name] for k in ['switch','paused','held','step','ref','back']]
        switched,pause,held,step,ref,back=rows
        assert switched['scene_index']==i and switched["title"]
        assert pause['paused'] and pause['t']==held['t'] and abs(step['t']-pause['t']-1/60)<1e-7
        assert ref['original'] and not back['original'] and not ref['title'] and back['t']==step['t']
        hashes={k:digest(d/(k+'-'+name+'.png')) for k in ['paused','held','step','ref','back']}
        assert rec["panel-"+name]["panel"] and rec["panel-"+name]["scene_index"]==i and not rec["panel-"+name]["menu_enabled"],name
        assert hashes['paused']==hashes['held']!=hashes['step']==hashes['back'],(name,hashes)
        assert q['details']['reference'][name]['equal'],name
        items[name]=hashes
    return dict(menu_100ms=True,pressed_px=1.5,quick_advance=20,panel_keys="F1,Down,Down,Right,Enter → miy05",refs_and_freeze=items)

def asu(label,q):
    prev=ROOT/'临时/Wingless-AsukaLeaves/release/compare03'
    old=read(prev/'probe.json')['records']
    items={}
    for k,v in q["records"].items():
        prev_key=k.replace('asu21','summer').replace('asu20','winter')
        image=digest(T/label/(k+'.png'))
        baseline=digest(prev/(prev_key+'.png'))
        delta=[key for key,value in old[prev_key].items() if value!=v.get(key)]
        assert image==baseline and not delta,(k,image,baseline,delta)
        items[k]=image
    assert len(items)==18
    return items

def performance(q):
    report=[]
    variants={"miy05":["miy05a"],"nar25":["nar25a"],"nar13":["nar13b","nar13c"],"kob28a":["kob28"],"kob27":["kob27a"]}
    series=q["details"]["trace"]
    assert len(series)==16
    for n,row in enumerate(series):
        idx=n%15
        settled(row['state'],idx)
        if n>=3:
            assert row['released_stage'] and row['released_texture'],row
        if n:
            assert row['reveal_us']>0 and row['peak_stages']<=4
        allowed=set(([IDS[idx]] if idx>=2 else [])+variants.get(IDS[idx],[]))
        assert not set(row["cached_routes"])-allowed,(idx,row["cached_routes"])
        if idx>=2: assert IDS[idx] in row["cached_routes"]
        times=row['frame_us']
        assert len(times)>=60
        report.append(dict(id=IDS[idx],fps=round(row['fps'],3),frames=len(times),
                           p95_ms=round(statistics.quantiles(times,n=100,method='inclusive')[94]/1000,2),
                           reveal_ms=round(row.get("reveal_us",0)/1000,2),
                           worst_reveal_interval_ms=round(max(row.get("intervals_us",[0]))/1000,2),
                           render_bytes=row['render_bytes'],nodes=row["nodes"],resources=row["resources"],cached_routes=row["cached_routes"],
                           previous_stage_freed=row.get("released_stage"),previous_image_freed=row.get("released_texture")))
    return report

def inventory_check(deployment):
    validate_base('export')
    manifest={"project/"+k:v for k,v in source().items()}
    manifest.update({"Windows/"+p.name:digest(p) for p in PACKAGE.iterdir() if p.is_file()})
    assert len([k for k in manifest if k.startswith("Windows/")])==5
    verify_pack(PACKAGE/'AsukaMotion.pck',source())
    inv=inventory(PACKAGE/'AsukaMotion.pck')
    data=''.join(f"{v}  {k}\n" for k,v in sorted(manifest.items())).encode()
    filename=E/'冻结清单.sha256'
    if filename.exists(): assert filename.read_bytes()==data
    else: filename.write_bytes(data)
    return dict(freeze=digest(filename),baseline=digest(SEED),files=len(manifest),entries=len(inv),
                exe=manifest['Windows/AsukaMotion.exe'],pck=manifest['Windows/AsukaMotion.pck'],
                package_bytes=sum(p.stat().st_size for p in PACKAGE.iterdir()),pck_bytes=(PACKAGE/'AsukaMotion.pck').stat().st_size,
                changed=sorted(k for k,v in BASELINE.items() if v!=manifest[k]),added=sorted(set(manifest)-set(BASELINE)))

def posture(label,q):
    from 十四景位移 import measure,GROUP
    coords=read(E/'身体抽样点.json')|GROUP
    assert sorted(coords)==sorted(IDS[2:])
    checks={}
    for k,points in coords.items():
        idx=IDS.index(k)
        observed=measure(T/label,k,points)
        for extreme in ('inhale','exhale'):
            row=q["records"][k+"-"+extreme]
            settled(row,idx)
            assert not row["title"] and not row["original"]
            target=1 if extreme=='inhale' else -1
            assert row["breath"]==row["hand_breath"]==row["neck_breath"]==target
        if idx<14:
            top,bottom=[q["records"][k+"-"+v]["mesh"] for v in ("inhale","exhale")]
            mesh={key:[round((x-y)*1.8,4) for x,y in zip(val,bottom[key])] for key,val in top.items()}
            assert set(mesh)==set(points)
            assert all(math.hypot(*v)>0.1 for key,v in mesh.items() if key!="support"),(k,mesh)
            observed["mesh_1440x1080"]=mesh
        else:
            assert all(v["xy"][1]<-1 for key,v in observed["points"].items() if key.startswith("shoulder"))
        checks[k]=observed
    return checks

def native(label,details):
    from PIL import Image,ImageChops,ImageStat
    d=T/label
    marks=[v['movie_frame']-2 for v in details['events'] if v['action']=='mark']
    assert len(marks)==19,len(marks)
    names=IDS+["no-title","paused","held","original"]
    packets=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts,data_hash','-show_data_hash','sha256','-of','json',str(d/'native.avi')]))['packets']
    hashes={p['pts']:p['data_hash'].split(':')[-1] for p in packets}
    stills=E/'Windows'
    stills.mkdir(exist_ok=True)
    result={}
    identification={}
    # Match each actual package image to its source painting independently
    # of the private-key schedule. Downsampling suppresses thin layout text.
    def rgb(path):
        with Image.open(path) as im:return im.convert('RGB').resize((100,75),Image.Resampling.BOX)
    cg={k:rgb(PROJECT/"art"/((["summer","asuka"][i] if i<2 else "routes/"+k)+".png")) for i,k in enumerate(IDS)}
    for i,(name,n) in enumerate(zip(names,marks)):
        dest=stills/f'{i+1:02d}-{name}-{n}.jpg'
        if not dest.exists():
            subprocess.run(['ffmpeg','-n','-v','error','-ss',f'{n/30:.6f}','-i',str(d/'native.avi'),'-map','0:v:0','-frames:v','1','-c:v','copy','-update','1',str(dest)],check=True)
        assert digest(dest)==hashes[n]
        result[dest.name]=hashes[n]
        actual=rgb(dest)
        distances=sorted((round(sum(ImageStat.Stat(ImageChops.difference(actual,val)).mean)/3,3),id_) for id_,val in cg.items())
        assert distances[0][1]==IDS[min(i,14)],(dest.name,distances[:2])
        identification[dest.name]=distances[:2]
    assert hashes[marks[-3]]==hashes[marks[-2]]!=hashes[marks[-1]] and len(set(result.values()))==18
    return dict(sha256=result,nearest_two_rgb_mae=identification)

def movie(label,info):
    d=T/label
    q=info["probe"]
    n=q["details"]["frames"]
    snaps=q["records"]
    assert q["details"]["scenes"]==list(range(2,15))
    counts=[]
    for i in range(2,15):
        rows=[p for p in snaps.values() if p['scene_index']==i]
        assert len(rows)>=60 and all(not p["paused"] and not p["original"] and abs(p["dt"]-1/60)<1e-7 for p in rows)
        counts.append(len(rows))
    assert all(p["scene_index"]>=2 for p in snaps.values())
    assert any(p["title"] for p in snaps.values()) and any(not p["title"] for p in snaps.values())
    assert len(list((d/"frames").glob("frame*.jpg")))==n
    target=d/'preview.mp4'
    marks=[]
    names=["山科京","玉泉日和子","凤鸣","香田亚衣","羽田小鸠","林田美咲","初晴"]
    scene_titles="烟店窗口 夕照微笑 灯下围巾 躲在身后 清晨扎发 低头浅笑 肩后回望 带泪的笑 敲门重逢 雪光心愿 一怀传单 天台午餐 四人".split()
    lines=[";FFMETADATA1"]
    for i,id_ in enumerate(IDS[2:]):
        begin=6500*i
        end=begin+(7500 if id_=="tl2_bg1" else 6500)
        title=" · ".join(s for s in [names[i//2],scene_titles[i],id_.upper()] if s)
        marks.append(dict(start_ms=begin,end_ms=end,title=title))
        lines.extend(["[CHAPTER]","TIMEBASE=1/1000",f"START={begin}",f"END={end}","title="+title])
        tick=int(begin*60/1000)+36
        assert snaps[str(tick)]["scene_id"]==id_
    assert n==5130
    actors={}
    g=sorted((int(tick),state["people"]) for tick,state in snaps.items() if state["scene_index"]==14 and not state["transition"])
    for j,key in enumerate(["upper","left","right","front"]):
        shoulders=[row[j][0] for tick,row in g]
        assert max(shoulders)-min(shoulders)>0.8
        peak=max(row[j][4] for tick,row in g)
        assert peak>.90,(key,peak)
        frame=next(tick for tick,row in g if row[j][4]==peak)
        actors[key]=dict(shoulder=[min(shoulders),max(shoulders)],blink=peak,frame=frame,time=round(frame/60,3))
    assert len(set(row["frame"] for row in actors.values()))==4
    offsets={}
    for key in IDS[2:14]:
        entries=sorted((int(tick),r["mesh"]) for tick,r in snaps.items() if r["scene_id"]==key and not r["transition"])
        assert "primary" in entries[0][1] and len(entries)>50,key
        def describe(tag):
            x,y=zip(*(row[tag] for _,row in entries))
            return dict(dx=round(max(x)-min(x),3),dy=round(max(y)-min(y),3),
                        top=round(entries[y.index(min(y))][0]/60,3),bottom=round(entries[y.index(max(y))][0]/60,3))
        offsets[key]={label:describe(label) for label in entries[0][1]}
        for label,stats in offsets[key].items():
            if label!="support": assert math.hypot(stats["dx"],stats["dy"])>0.05,(key,label,stats)
    meta=d/'chapters.txt'
    meta.write_text("\n".join(lines)+"\n",encoding="utf8",newline="\n")
    if not target.exists():
        subprocess.run(["ffmpeg","-n","-v","error","-framerate","60","-i",str(d/'frames/frame%05d.jpg'),
            "-f","ffmetadata","-i",str(meta),"-map","0:v:0","-map_metadata","1","-map_chapters","1",
            "-vf","scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p",
            "-an","-frames:v",str(n),"-c:v","libopenh264","-b:v","21000k","-g","120","-threads","5",
            "-color_range","tv","-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709",
            "-movflags","+faststart",str(target)],check=True)
    report=read_media(target)
    streams=[s for s in report["streams"] if s["codec_type"]=="video"]
    assert len(streams)==1 and all(s["codec_type"]!="audio" for s in report["streams"])
    assert len(report["chapters"])==13
    for row,mark in zip(report["chapters"],marks):
        assert row["tags"]["title"]==mark["title"]
        assert abs(float(row["start_time"])*1000-mark["start_ms"])<1
        assert abs(float(row["end_time"])*1000-mark["end_ms"])<1
    data=streams[0]
    assert (data["codec_name"],data["width"],data["height"],data["r_frame_rate"],int(data["nb_read_frames"]))==('h264',1440,1080,'60/1',n)
    assert abs(float(data["duration"])-n/60)<1e-5
    copy=E/'新增十三景.mp4'
    if not copy.exists():shutil.copyfile(target,copy)
    assert digest(copy)==digest(target)
    return dict(**data,bytes=copy.stat().st_size,sha256=digest(copy),scene_samples=counts,chapters=marks,group=actors,mesh_800x600=offsets)

def read_media(video):
    return json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-show_entries",
                "stream=width,height,codec_type,codec_name,r_frame_rate,nb_read_frames,duration:chapter=start_time,end_time:chapter_tags=title","-of","json",str(video)]))

def test(label,mode):
    info=run_receipt(label,mode,mode in ("export","native"))
    q=info["probe"]
    if mode=='controls': data=controls(label,q)
    elif mode=='perf': data=performance(q)
    elif mode=='asu': data=asu(label,q)
    elif mode=='export': data=inventory_check(info)
    elif mode=='native': data=native(label,info)
    elif mode=='movie': data=movie(label,info)
    elif mode=='sample': data=posture(label,q)
    else: raise ValueError(mode)
    return data,info

if __name__=="__main__":
    assert sys.flags.optimize==0
    if len(sys.argv)==3:
        data,_=test(sys.argv[2],sys.argv[1])
        print(str(data)[:1450])
    else:
        modes=("controls","perf","asu","sample","export","native","movie")
        assert len(sys.argv)==len(modes)+1
        summary={"task":"WINGS14","engine":"4.7.2","platform":"Windows 11 x64 / OpenGL 3.3","scenes":IDS}
        log=E/'运行'
        log.mkdir(exist_ok=True)
        for mode,label in zip(modes,sys.argv[1:]):
            data,info=test(label,mode)
            summary[mode]=data
            write(log/(label+'.json'),info)
        write(E/'验收摘要.json',summary)
        print(summary['export'],summary['movie'])

