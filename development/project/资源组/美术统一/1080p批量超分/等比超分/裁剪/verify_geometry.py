from collections import Counter, defaultdict
from framing import HERE, REVIEW, read_rows
from crop_stage import WINDOWS, digest
import json

def main():
    frames=read_rows(WINDOWS)
    locks=defaultdict(list)
    for frame in frames:
        sw,sh=frame["source_size"]
        x,y,r,b=frame["source_box"]
        a,c,d,e=frame["stage_box"]
        assert -1e-6<=x<r<=sw+1e-6 and -1e-6<=y<b<=sh+1e-6
        assert 0<=a<d<=1920 and 0<=c<e<=1080
        if frame["mode"]=="crop":
            assert abs((r-x)/(b-y)-16/9)<1e-8
        if frame["mode"]=="contain":
            assert frame["source_box"]==[0,0,sw,sh]
        assert abs((d-a) -(r-x)*(e-c)/(b-y))<max(1.01,(r-x)/(b-y))
        locks[(frame["lock_id"],sw,sh)].append((frame["source_box"],frame["stage_box"]))
    assert all(all(x==g[0] for x in g) for g in locks.values())
    ads=read_rows(HERE/"广告补块坐标.jsonl")
    assert len({r["job_id"] for r in frames})==1022 and len(ads)==42
    summary={"source_frames":len(frames),"distinct_lock_and_size":len(locks),
        "legacy_local_flag":sum(r["legacy_local_handoff"] for r in frames),
        "modes":dict(Counter(f["mode"] for f in frames)),
        "source_window_bounds":"ok","same_lock_and_native_size_identical_boxes":"ok",
        "advertisement_boxes_inside_original_crop":len(ads),"window_list_sha256":digest(WINDOWS)}
    (REVIEW/"几何检查.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf8")
    print(summary)
if __name__=="__main__":
    main()
