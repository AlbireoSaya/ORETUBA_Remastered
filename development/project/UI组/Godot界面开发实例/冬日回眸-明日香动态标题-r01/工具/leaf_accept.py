"""Verify the fixed ASU-LEAF-01 captures. No Godot process is started here."""
from pathlib import Path
import json
import hashlib
import statistics
import struct
import subprocess
import sys
import shutil

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True
from leaf_test import TEMP, EVIDENCE as E, HOME, ORIGINAL_RUN, BASE, changes, driver
sha = driver.digest

# Centre and half extents from the unaltered 1440 x 1080 view.
POINTS = [('left-cloud',73,567,34,20),('left-sky',123,719,24,10),('top-cloud',1208,81,15,34),('ribbon',1023,200,29,24),('ribbon-hair',1099,178,17,28),('dark-hair',1353,512,42,24),('right-grass',1406,748,13,34),('arm',478,682,38,15),('skirt',586,873,47,16),('fingers',205,961,39,24),('bottom-left',92,1012,50,21)]

def read(path):
    return json.loads(path.read_bytes())


def rgb(path):
    with Image.open(path) as im:
        assert im.size == (1440,1080)
        return np.asarray(im.convert('RGB'),dtype=np.int16)


def leaf_stats(folder):
    neutral = rgb(TEMP/"before/off.png")
    assert sha(folder/"off.png")==sha(TEMP/"before/off.png")
    assert sha(folder/"original.png")==sha(TEMP/"before/original.png")
    folders = (TEMP/"before",folder)
    report = {}
    stamps = sorted(p.name for p in folder.glob('only-*.png'))
    assert len(stamps)==9
    for tag,x,y,w,h in POINTS:
        R,G,B = neutral[y-h:y+h+1,x-w:x+w+1].transpose(2,0,1)
        mask = (G>R+28)&(G>B+12)
        if tag=='right-grass':
            mask &= (B>R+26)&(G<B+56)
        assert int(mask.sum())>100
        report[tag] = {"center":[x,y],"radii":[w,h],"ink_samples":int(mask.sum()),
                       "old_changed":[],"new_changed":[]}
    for name in stamps:
        for directory,column in zip(folders,("old_changed","new_changed")):
            im = rgb(directory/name)
            for tag,x,y,w,h in POINTS:
                box = np.s_[y-h:y+h+1,x-w:x+w+1]
                R,G,B = neutral[box].transpose(2,0,1)
                mask = (G>R+28)&(G>B+12)
                if tag=='right-grass':
                    mask &= (B>R+26)&(G<B+56)
                diff = np.abs(im[box]-neutral[box]).max(axis=2)
                report[tag][column].append(int((diff[mask]>=20).sum()))
    return {"times":[int(s[5:9])/100 for s in stamps],"pixels":report}


def contents(inventory=False):
    pck = HOME/"Windows/AsukaMotion.pck"
    b = pck.read_bytes()
    assert b[:4]==b'GDPC'
    start,idx = struct.unpack_from('<QQ',b,24)
    n, = struct.unpack_from('<I',b,idx)
    idx+=4
    sums = {}
    items = {}
    for _ in range(n):
        size, = struct.unpack_from('<I',b,idx)
        name = b[idx+4:idx+4+size].rstrip(b'\0').decode()
        idx += 4+size
        offset,sz,md,flags = struct.unpack_from('<QQ16sI',b,idx)
        idx += 36
        assert start+offset+sz<=len(b)
        items[name] = hashlib.sha256(b[start+offset:start+offset+sz]).hexdigest()
        bn = name.split('/')[-1].split('-')[0]
        if bn in ('asuka.png','summer.png','summer_a.png','summer_b.png') or (name.startswith('art/') and name.endswith('.png.import')):
            group='art'
        elif bn=='studio.otf' or name.startswith(('art/studio','overlay.')):
            group='panel_font'
        elif name.startswith('menu/') or name.endswith('.ctex'):
            group='menu'
        elif name.endswith(('.gdc','.gdshader','.gd.remap')):
            group='runtime'
        else:
            group='other'
        sums[group]=sums.get(group,0)+sz
    sums['overhead'] = len(b)-sum(sums.values())
    if inventory:
        return items
    baseline=read(TEMP/'before/package-items.json')
    compare={k for k in (set(items)|set(baseline)) if k.startswith(("menu/","art/",".godot/imported/"))}
    assert all(items[k] == baseline[k] for k in compare)
    return dict(bytes=len(b),entries=n,items=sums,without_panel_and_font=len(b)-sums['panel_font'],
                unchanged_art_menu_font_items=len(compare))


def freeze(deploy):
    assert sys.flags.optimize == 0
    diff = changes()
    assert diff
    files = {"project/"+k:v for k,v in driver.source().items()}
    files.update({"Windows/"+p.name:sha(p) for p in (HOME/"Windows").iterdir()})
    assert set(BASE)<=set(files)
    assert {k for k,v in files.items() if BASE.get(k)!=v} == {"project/"+k for k in diff}|{"Windows/AsukaMotion.pck"}
    result = read(TEMP/deploy/"result.json")
    assert result['source_unchanged'] and not result["errors"] and result["after"] == driver.source()
    assert result["deployment"]["current"]==files["Windows/AsukaMotion.pck"] and result["terminal"]["returncode"]==0
    assert result["deployment"]["previous"]==BASE["Windows/AsukaMotion.pck"]
    manifest = "".join(f"{v}  {k}\n" for k,v in sorted(files.items())).encode()
    dest = E/'冻结清单.sha256'
    if dest.exists():
        assert dest.read_bytes()==manifest
    else:
        dest.write_bytes(manifest)
    return files,dest,diff


def validate(leaf,ctrl,win,perf,movie,deploy,native):
    files,dest,diff=freeze(deploy)
    record = {"task":"ASU-LEAF-01","manifest_root":"../..","freeze":sha(dest),"source_diff":diff,
              "package":contents(),"runs":{}}
    runs = {}
    logdir=E/"运行"
    logdir.mkdir(exist_ok=True)
    for label in (leaf,ctrl,win,perf,movie,deploy,native):
        folder=TEMP/label
        a,b=read(folder/'launch.json'),read(folder/'result.json')
        assert a["before"] == b["after"] == driver.source() and b['source_unchanged'] and not b['errors']
        t=b['terminal']
        assert t["desktop_mode"]=="private" and t["returncode"]==0 and not any(t[k] for k in ('errors','observer_errors','timed_out','launch_error'))
        assert all(t[k] for k in ('desktop_owned','desktop_closed','desktop_handle_closed','cleanup_ok'))
        if label in (deploy,native):
            assert {"Windows/"+k:v for k,v in b["package"].items()} == {k:v for k,v in files.items() if k.startswith('Windows/')}
        if label == deploy:
            assert b['deployment'] == dict(previous=BASE["Windows/AsukaMotion.pck"],current=files["Windows/AsukaMotion.pck"],exe_unchanged=True)
        if label == native:
            assert a['cmd'][0]==str(HOME/"Windows/AsukaMotion.exe") and "--script" not in a['cmd']
        probe=read(folder/"probe.json") if (folder/"probe.json").exists() else {}
        if probe:
            assert not probe['errors'] and probe['details']['user_dir'].lower().startswith((folder/"roaming").as_posix().lower())
            probe["details"]["user_dir"]="<run>/roaming/Wingless/AsukaMotion-r01"
            runs[label]=probe
        info=dict(source=sha(dest),terminal=t,probe=probe,events=b['events'],metrics=b['metrics'],errors=b['errors'],
                  cmd=[v.replace(str(folder),'<run>').replace(str(driver.ROOT),'<workspace>') for v in a['cmd']],
                  runner=a['runner'],probe_sha256=a['probe'])
        driver.write(logdir/(label+".json"),info)
        record['runs'][label]=dict(code=t['returncode'],private_closed=t['desktop_closed'],errors=len(b['errors']))
    data=leaf_stats(TEMP/leaf)
    record['source_sites']=data
    assert len(data["pixels"])==11 and all(max(v['new_changed'][1:])>.65*v["ink_samples"] for v in data["pixels"].values())
    assert len([r for r in data["pixels"].values() if max(r['old_changed'])>0]) == 3
    baseline=read(TEMP/'before/launch.json')
    assert {"project/"+k:v for k,v in baseline['before'].items()} == {k:v for k,v in BASE.items() if k.startswith('project/')}
    assert read(TEMP/'before/result.json')['source_unchanged']
    assert baseline['probe']==read(TEMP/leaf/'launch.json')['probe']
    record["baseline_freeze"]=driver.digest(HOME.parent/'夏日风信-明日香动态标题-r02/证据/冻结清单.sha256')
    record["baseline_samples_sha256"]={p.name:sha(p) for p in sorted((TEMP/'before').glob('*.png'))}
    record["current_samples_sha256"]={p.name:sha(p) for p in sorted((TEMP/leaf).glob('*.png'))}
    samples=TEMP/ctrl
    state=runs[ctrl]["records"]
    assert sha(samples/"paused.png")==sha(samples/"held.png")!=sha(samples/"step.png")
    assert state["paused"]["paused"] and state["held"]["paused"] and not state["run"]["paused"]
    assert abs(state["step"]["t"]-state["held"]["t"]-1/60)<1e-7
    assert state["disabled"]["snow"]==0 and state["enabled"]["snow"]==1
    assert sha(samples/"disabled.png") != sha(samples/"enabled.png")
    assert sha(samples/"enabled.png")==sha(samples/"step.png")==sha(samples/"return.png")
    assert sha(samples/"original.png")==sha(TEMP/"before/original.png")
    assert not state["winter"]["summer"] and state["summer"]["summer"]
    assert not state["winter"]["transition"] and not state["summer"]["transition"]
    record["controls"] = {"hold_frames":32,"single_step":1/60,"off":0,"on":1,"original_matches":True,
                          "re_enable_matches_step":sha(samples/"enabled.png")==sha(samples/"step.png"),
                          "after_reference_matches_step":sha(samples/"return.png")==sha(samples/"step.png")}
    ref=ORIGINAL_RUN/"gallery02"
    winter={}
    former=read(ref/"probe.json")['records']
    for name,p in runs[win]["records"].items():
        if name.startswith('winter-'):
            assert former[name]==p
            old=sha(ref/(name+'.png'))
            assert old==sha(TEMP/win/(name+'.png'))
            winter[name]=old
    assert len(winter)==9
    record["winter_state_and_png_identical"]=winter
    record["performance"]={}
    for season in ("summer","winter"):
        d=runs[perf]["details"][season]
        frames=d['frame_us']
        assert sum(frames)==d["elapsed_us"] and len(frames)>=240
        record["performance"][season]=dict(frames=len(frames),fps=round(d["fps"],3),
                median_ms=round(statistics.median(frames)/1000,3),p95_ms=round(statistics.quantiles(frames,n=100,method="inclusive")[94]/1000,3))
    record["timings"]={}
    assert read(TEMP/'clock_before/launch.json')['probe']==read(TEMP/perf/'launch.json')['probe']
    for k in ('clock_before',perf):
        d=read(TEMP/k/'probe.json')['details']
        row={name:d[name] for name in ['ready_us','first_draw_us','first_frame_from_engine_us']}
        for to in ('to_winter','to_summer'):
            assert d[to]['complete_us']>0
            row[to]=dict(complete_us=d[to]['complete_us'],max_interval_us=max(d[to]['frame_us']))
        record["timings"][k]=row
    video=TEMP/movie/'leaves.mp4'
    media=read(video.with_suffix('.json'))
    assert media['sha256']==sha(video) and media['nb_read_frames']=='840' and media["r_frame_rate"]=="60/1"
    seq=runs[movie]['records']
    assert len(seq)==840 and all(v['summer'] and not v['paused'] and abs(v['dt']-1/60)<1e-7 for v in seq.values())
    record['video']={k:v for k,v in media.items() if k!='args'}
    record['video']['hidden_title_frames']=sum(not v["title"] for v in seq.values())
    assert record['video']['hidden_title_frames']>420
    flight=runs[movie]["details"]["flight"]
    assert len(flight)==140 and all(len(p)==11 for p in flight.values())
    travel={}
    for name in flight["0"]:
        path = np.array([flight[str(i)][name] for i in range(0,840,6)])
        visible = (path[:,0]>0)&(path[:,0]<800)&(path[:,1]>0)&(path[:,1]<600)&(path[:,4]>.25)
        assert visible.sum()>20 and np.ptp(path[visible,0])>40 and np.ptp(path[visible,1])>3 and np.ptp(path[visible,3])>.3
        travel[name]=dict(samples_on_screen=int(visible.sum()),start_800x600=path[0,:2].round(1).tolist(),
                          extent_800x600=np.ptp(path[visible,:2],axis=0).round(1).tolist())
    record["leaf_10hz"]=travel
    out=E/'夏日飞叶.mp4'
    if not out.exists():shutil.copyfile(video,out)
    assert sha(out)==sha(video)
    record['native_frames'] = extract(TEMP/native)
    driver.write(E/'验收摘要.json',record)
    print(record['freeze'],record['package'],record['performance'],record['controls'])


def extract(folder):
    frames = E/'Windows'
    frames.mkdir(exist_ok=True)
    names = ['menu','air','paused','still','original','winter','summer']
    idx=[x['movie_frame']-2 for x in read(folder/'result.json')['events'] if x['action']=='mark']
    assert len(idx)==len(names)
    packets=json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v','-show_entries','packet=pts,data_hash','-show_data_hash','sha256','-of','json',str(folder/'native.avi')]))['packets']
    digest={p['pts']:p['data_hash'].split(':')[-1] for p in packets}
    result={}
    for i,(name,number) in enumerate(zip(names,idx)):
        target=frames/f'{i+1:02d}-{name}-{number}.jpg'
        if not target.exists():
            subprocess.run(['ffmpeg','-n','-v','error','-ss',f'{number/30:.6f}','-i',str(folder/'native.avi'),'-map','0:v:0','-frames:v','1','-c:v','copy','-update','1',str(target)],check=True)
        assert sha(target)==digest[number]
        result[target.name]=digest[number]
    assert digest[idx[2]]==digest[idx[3]]!=digest[idx[4]]
    return result


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=='freeze':
        files,dest,diff=freeze(sys.argv[2])
        print(len(files),sha(dest),files["Windows/AsukaMotion.pck"],contents())
    elif len(sys.argv)==2:
        result=leaf_stats(TEMP/sys.argv[1])
        driver.write(TEMP/sys.argv[1]/'sites.json',result)
        for tag,v in result['pixels'].items():print(tag,v['ink_samples'],v['new_changed'])
    else:
        validate(*sys.argv[1:])

