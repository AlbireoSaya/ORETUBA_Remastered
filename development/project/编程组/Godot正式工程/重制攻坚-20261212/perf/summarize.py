"""Validate private desktop evidence and summarize timings in milliseconds."""
from pathlib import Path
import json,math,statistics,sys

def require(ok,reason):
    if not ok:raise ValueError(reason)

def measure(run):
    r=json.loads((run/"receipt.json").read_bytes())
    require(r["cleanup_ok"] and r["returncode"]==0 and not r["timed_out"] and not r["observer_errors"]
            and r["desktop_closed"] and r["desktop_owned"] and r["desktop_mode"]=="private","Private launcher")
    events=[json.loads(s) for s in (run/"events.jsonl").read_text("utf8").splitlines()]
    e={ev["key"]:ev for ev in events}
    order=["boot","startup_loaded","startup_added","title_draw","click","pressed","title_out","opening","skip",
        "video","skip_video","line","advanced","end"]
    require(all(k in e for k in order) and all(e[a]["us"]<=e[b]["us"] for a,b in zip(order,order[1:])),"Missing milestone")
    require(r["pid"]==e["boot"]["pid"] and Path(e["boot"]["user"]).is_relative_to(Path(r["profile"])/"APPDATA"),"Profile")
    require(e["opening"]["steps"]==[5308,5500,5572] and e["line"]["step"]=="line-13"
        and e["line"]["visible"]!=0 and e["line"]["hash"]!=e["advanced"]["hash"],"Opening or first line")
    log=(run/"game.log").read_text("utf8",errors="replace")
    require("ERROR:" not in log and "正式剧情停止" not in log,"Game error")
    def elapsed(k,start=""):
        if start:return round((e[k]["us"]-e[start]["us"])/1000)
        return round((e[k]["time"]-(r["creation_time"]/1e7-11644473600))*1000)
    gaps=sorted(e["end"]["gaps_ms"])
    samples=r["samples"]
    return dict(case=run.name,pck=r["pck"],before_files=len(r["before"]),boot=elapsed("boot"),
        before_engine_clock=round(elapsed("boot")-e["boot"]["us"]/1000),engine_to_observer=round(e["boot"]["us"]/1000),
        first_sample=round(samples[0][0]*1000),
        notice=elapsed("notice") if "notice" in e else None,title=elapsed("title_draw"),response=elapsed("pressed"),
        opening=elapsed("opening","click"),skip_to_video=elapsed("video","skip"),skip_to_line=elapsed("line","skip_video"),
        click_to_line=elapsed("line","click"),line_to_next=elapsed("advanced","line"),
        process_to_line=elapsed("line"),first=e["line"]["hash"],next=e["advanced"]["hash"],
        peak_gap=max(gaps),p95_gap=gaps[math.ceil(.95*len(gaps))-1],over_250=sum(ms>250 for ms in gaps),
        private_mib=round(max(x[2] for x in samples)/2**20,1),rss_mib=round(max(x[1] for x in samples)/2**20,1),
        min_free_mib=round(min(x[3] for x in samples)/2**20),cpu_percent=round(statistics.mean(x[4] for x in samples),1))
if __name__=="__main__":
    print(json.dumps([measure(Path("临时/翼重制攻坚-20261212/perf")/case) for case in sys.argv[1:]],ensure_ascii=False,indent=2))
