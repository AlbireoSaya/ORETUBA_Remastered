"""Production r11 only. Compare two separate fresh private processes; transfer just the Godot shader cache."""
import argparse
import json
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from regress import I,F,HERE,USER,WORK,ASSET,PACK,copy,sha,exact,need,emit,read,leaf,terminal_ok
import cold_case as cc
import regress,combined,isolate,readback

FIRST="prod07cold01"
NEXT="prod07warm01"
TOOLS=F/"release/tools07"
PINS={HERE/"cold_case.py":"5b4a39be09106ca7258a6c105cdab3ec35e331cfec0340f6b2faddb04578af75",
      TOOLS/"motion07.py":"caaec2419ffbda443547009fc164896b4352782c44f4c16d8a49a6b5a68c16b9",
      TOOLS/"pair07.py":"592705c9ae560843103b809b38ddaa48de7da4283409b20e1f03d5db1ed679b1",
      TOOLS/"context07.py":"d57a213524b0060325d53d0cfd076e6dcf08f9b30afdadf5f455bed2bb2a5463",
      cc.baseline.VERIFIER:"f0b807ac1ece6dfc00ec25a8d65fc122e444f8cc9f2cb95fb3703f8462fa5a89"}

def source():
    for k,v in PINS.items():need(sha(exact(k))==v,k)
    raw=cc.source()
    need(cc.digest(raw)=="c04f60d529bfb4ed83799c650f215a96af9dcd8a2f41f7f11e26d0e025ea1901","prior probe")
    # Raw metadata only. Do not hash, read back, preload, play or traverse files while timing.
    for old,new in [
        ('\tawait wait_s(.45)\n\tdata.profile=', '''	data["boot"]={"menu_ready":[Time.get_ticks_usec(),Time.get_unix_time_from_system(),Engine.get_process_frames()]}
	await wait_s(.45)
	data.profile='''),
        ('func _cf_state(state:Dictionary)->void:', '''func _cf_state(state:Dictionary)->void:
	if not data.boot.has("line") and state.get("kind")=="line" and _step()=="line-13" and _scene()=="OT:s01_01a.sob":
		data.boot["line"]=[Time.get_ticks_usec(),Time.get_unix_time_from_system(),Engine.get_process_frames()]'''),
        ('func _cf_draw()->void:', '''func _cf_draw()->void:
	if data.boot.has("line") and not data.boot.has("line_draw") and _step()=="line-13":
		data.boot["line_draw"]=[Time.get_ticks_usec(),Time.get_unix_time_from_system(),Engine.get_process_frames()]'''),
        ('"generation":host._generation,"mode":game._ui.mode', '"source_voice":host._voice_path,"generation":host._generation,"mode":game._ui.mode'),
        ('row.voice["player"]=str(v.get_instance_id())','row.voice["volume_db"]=v.volume_db\n\t\trow.voice["player"]=str(v.get_instance_id())')]:
        need(raw.count(old.encode())==1,old)
        raw=raw.replace(old.encode(),new.encode())
    combined.parse_gd(raw)
    return raw

def verify_candidate(opts):
    for key in ("sha","delta","verdict","bridge"):
        need(re.fullmatch("[a-f0-9]{64}",getattr(opts,key) or ""),key)
    need(leaf(opts.preload).startswith("load-") and leaf(opts.version)!=cc.CONFIG.version,"candidate labels")
    sys.path.insert(0,str(TOOLS))
    import motion07
    sys.path.insert(0,str(cc.baseline.VERIFIER.parent))
    import preload_host
    need(Path(motion07.__file__).resolve()==TOOLS/"motion07.py" and
         Path(preload_host.__file__).resolve()==cc.baseline.VERIFIER,"wrong verifier")
    ev,_,_,folder=preload_host.identity(opts.version,opts.delta,opts.sha)
    where=exact(I/"release"/opts.preload,I/"release")
    verdict=preload_host.audit(where,ev)
    need(sha(exact(where/"verdict.json",where))==opts.verdict and read(where/"verdict.json")==verdict
         and verdict["ok"] and verdict["scripts"]==81 and verdict["prelude"]==10
         and ev["markers"] is False,"production template preload")
    meta=read(folder/"delta.json")
    need(meta["format"]=="wingless-motion-candidate/1" and "diagnostic" not in meta
         and "qa_patch" not in meta and len(meta["overlay"])==152
         and "bridge:r11:"+opts.bridge in meta["modules"],"signed production only")
    motion07.modules(meta["modules"])
    seals={s.split(":")[0]:(exact(folder/"seals"/(s.split(":")[0]+".json"),folder)).read_bytes()
           for s in meta["modules"]}
    motion07.check_seals(meta,seals)
    pack,side=regress.candidate(opts.version,opts.sha,"live")
    need(side=={ASSET:cc.baseline.ORIGINAL} and sha(side[ASSET])==cc.baseline.SIDE,"r02 sidecar")
    pk=motion07.m.pk
    current=pk.parse(pack.read_bytes())
    prior=pk.parse((cc.MOTION/PACK).read_bytes())
    need(set(prior)==set(current) and {k for k in prior if prior[k]!=current[k]}==cc.BRIDGE,"three bridge keys only")
    return dict(label=opts.version,delta=opts.delta,pck=opts.sha,preload=opts.preload,verdict=opts.verdict,
                sidecar=cc.baseline.SIDE,modules=meta["modules"])

def cache(job):
    return job/"roaming"/USER/"shader_cache"

def inventory(job):
    folder=cache(job)
    if not os.path.lexists(folder):return {}
    exact(folder,job)
    items={}
    for p in sorted(folder.rglob("*")):
        need(not p.is_symlink() and not p.is_junction() and exact(p,folder)==p,"linked cache")
        if p.is_dir():continue
        info=p.stat()
        need(p.is_file() and info.st_nlink==1,"only ordinary independent cache entries")
        items[p.relative_to(folder).as_posix()]=dict(length=info.st_size,sha256=sha(p),
            creation_ns=info.st_birthtime_ns,mtime_ns=info.st_mtime_ns)
    need(items and sum(row["length"] for row in items.values())<200*1024*1024,"cache bounds")
    return items

def identity(items):
    return {k:(v["length"],v["sha256"]) for k,v in items.items()}

def previous(given,checks):
    need(re.fullmatch("[a-f0-9]{64}",given or ""),"complete SHA required")
    d,r,summary,pin=readback.sealed(FIRST,"cold")
    cfg=read(d.parent/"run.json")
    terminal_ok(read(d/"seat.json"))
    need(pin==given and cfg["mode"]=="live" and cfg["checks"]["production"]==checks["production"]
        and cfg["checks"]["runner"]==checks["runner"] and cfg["probe"]==checks["generated"]
        and cfg["files"]["Wingless.exe"]==sha(d.parent/"host/Wingless.exe")
        and cfg["files"][PACK]==checks["production"]["pck"] and cfg["checks"]["warm"] is None,
        "incompatible predecessor")
    need(r["ok"] and not r["errors"] and all(r["checks"].values())
         and summary["cache_before"]=={} and inventory(d)==summary["cache_after"],"first exit/cache identity")
    return d,summary["cache_after"]

def seed(job,env,checks):
    cc.seed(job,env,"bridge","")
    need(not os.path.lexists(cache(job)),"fresh isolated profile")
    if checks["warm"]:
        origin,files=previous(checks["warm"],checks)
        for key,e in files.items():
            src=exact(cache(origin)/key,cache(origin))
            dest=cache(job)/key
            dest.parent.mkdir(exist_ok=True,parents=True)
            copy(src,dest,e["sha256"])
            need(dest.stat().st_nlink==1 and not dest.samefile(src),key)
        need(inventory(origin)==files and identity(inventory(job))==identity(files),"verified cache only")
    before=inventory(job)
    emit(job/"cache-before.json",before)
    checks["cache_start"]=sha(job/"cache-before.json")

def inspect(job,r,checks):
    result=cc.inspect(job,r,"bridge","")
    cfg=read(job.parent/"run.json")
    need(cfg["checks"]==json.loads(json.dumps(checks)) and cfg["checks"]["cache_start"]==sha(job/"cache-before.json"),
         "bound input")
    before=read(job/"cache-before.json")
    after=inventory(job)
    need(after and bool(before)==bool(checks["warm"]),"cache mode")
    inputs=read(job/"inputs.json")
    same=identity(before)
    output=identity(after)
    if checks["warm"]:
        d,base=previous(checks["warm"],checks)
        need(same==identity(base) and cfg["files"]==read(d.parent/"run.json")["files"] and
             inputs==read(d/"inputs.json")|{"shader_cache/"+k:e["sha256"] for k,e in base.items()},"cache-only difference")
    seat=read(job/"seat.json")
    created=(seat["terminal"]["creation_time"]-116444736000000000)/1e7
    points=r["boot"].copy()
    anchor=[v for v in r["ticks"] if v["op"]=="anchor"]
    stamps={v["label"]:v for v in anchor}
    for key in ("begin","publish","pre-0","post-0","deferred-0","before-card"):
        v=stamps[key]
        points[key]=[v["time"],v["wall"],v["frame"]]
    need({"menu_ready","line","line_draw"}<=points.keys(),"startup observations")
    boundary={k:round((v[1]-created)*1000,3) for k,v in points.items()}
    post=stamps["post-0"]
    onset=next((v for v in anchor if v["voice"].get("playing")),None)
    expected=r["loaded"][0]["cue"]
    frames=[v for v in anchor if v["time"]>=stamps["accepted"]["time"]]
    observ=result["observations"]
    observ["prior_voice_only"]=all(not v["source_voice"] and v["path"]==expected["path"] for v in frames)
    observ["unchanged_volume_offset"]=all(abs(v["voice"]["volume_db"]-expected["volume_db"])<.0001
              and abs(v["voice"]["offset"]-expected["position"])<.0001 for v in frames)
    observ["after_draw"]=onset is not None and onset["time"]>=post["time"]
    result["incomplete"]=[k for k,v in observ.items() if v is not True]
    return result|dict(cache_before=before,cache_after=after,entry_from_process_ms=boundary,
        unchanged=[k for k,v in same.items() if output.get(k)==v],
        changed=[k for k in same if same[k]!=output.get(k)],added=sorted(output.keys()-same.keys()),
        initial_position=expected["position"],draw_us=post["time"]-stamps["pre-0"]["time"],
        first_playing=onset,frame_precedes_play=observ["after_draw"])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("label",choices=[FIRST,NEXT])
    for k in ("version","delta","sha","preload","verdict","bridge"):ap.add_argument(k,nargs="?")
    ap.add_argument("--warm")
    ap.add_argument("--scheduled",metavar="PROBE_SHA256")
    a=ap.parse_args()
    checks=isolate.configure()
    raw=source()
    checks.update(generated=cc.digest(raw),runner=sha(Path(__file__).resolve()),warm=a.warm,fixture=cc.baseline.SLOT)
    print("probe",checks["generated"],"runner",checks["runner"])
    if a.version is None:
        need(not a.scheduled and not a.warm,"no candidate")
        return
    need((a.label==NEXT)==bool(a.warm),"warm mode")
    checks["production"]=verify_candidate(a)
    if a.warm:previous(a.warm,checks)
    print("admitted",a.label,a.version)
    if not a.scheduled:return
    need(a.scheduled==checks["generated"],"actual probe")
    opts=SimpleNamespace(version=a.version,label=a.label,mode="live",sha=a.sha,scheduled=True)
    job,r=isolate.launch(opts,"cold",raw,checks,lambda job,env:seed(job,env,checks),timeout=150)
    out=inspect(job,r,checks)
    isolate.close(job,out)
    print("incomplete",out["incomplete"])
    need(not out["incomplete"],"review observations even when exit is zero")

if __name__=="__main__":main()
