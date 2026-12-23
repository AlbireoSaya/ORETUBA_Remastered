"""Verify recorded C3 receipts, including the known RC02 failure as a negative control."""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json,sys

runs=Path.cwd()/'临时/翼重制攻坚-20261212/C3/tests'
base="cd9a9e9281356a3cce31677ec34e992310a2b18483c4560f870df7e315f9608f"
fixed="a14d4d6839b2f8a25b814e33dbba5e3d49793e3fcb673b595c5ab83c394ea246"
failure="source_opening_transition_modifier_snapshot_unavailable"
opening="OT:s00_00.sob@SOB_CODE:756:opening_movie"
def check(name):
    root=runs/name
    proof=json.loads((root/"receipt.json").read_bytes())
    events=[json.loads(x) for x in (root/'events.jsonl').read_bytes().splitlines()]
    assert events==proof['events'] and proof['valid'] and proof['desktop_closed'] and proof['cleanup_ok']
    assert proof['desktop_name'].startswith('d77_private_') and proof['windows']
    assert proof['pid']==events[0]['pid'] and Path(events[0]['user']).is_relative_to(root/'APPDATA')
    assert proof['probe']==sha256((root/'host/observe.gd').read_bytes()).hexdigest()
    if (root/'executed.py').exists():assert proof['launcher']==sha256((root/'executed.py').read_bytes()).hexdigest()
    assert proof['pck']==(base if name.startswith('rc02') else fixed)
    log=(root/'game.log').read_text("utf8",errors="replace")
    assert "SCRIPT ERROR:" not in log and "ERROR:" not in log
    def many(key):return [e for e in events if e['key']==key]
    def one(key):
        rows=many(key)
        assert len(rows)==1,(name,key,len(rows))
        return rows[0]
    assert one("pressed")["ms"]<one("opening")["ms"]
    movie=many("movie_done")
    poem=next(r for r in many("receipt") if r["stages"])
    result=dict(case=name,mode=proof["mode"],pck=proof["pck"],seen=one("opening")["seen"],
        pcs=len(poem["pcs"]),stages=len(poem["stages"]),breaks=Counter(b["phase"] for b in poem["breaks"]),
        movie=[e["status"] for e in movie])
    if proof["mode"]!="right":
        assert one("held")["ms"]<one("released")["ms"] and "down" in proof["sent"] and "up" in proof["sent"]
    if name in ["rc02-a","rc02-early"]:
        assert proof["returncode"]==2 and one('blocked')['reason']==poem["status"]==movie[0]["status"]==failure
        assert one('blocked')['step']==opening and not poem["ok"]
        result["blocked"]=opening
        return result
    assert proof["returncode"]==0 and not many("blocked") and not many("timeout")
    assert all(e.get("ok",True) for e in events)
    assert len(movie)==2 and one("video_started")["ms"]<movie[1]["ms"]<=one("line")["ms"]
    assert one("line")["step"]=="line-13" and one("advanced")["step"]=="line-15"
    result.update(read_only=one("line")["read_only"],line=one("line")["hash"],advanced=one("advanced")["hash"])
    assert result["read_only"]==proof["read"] and result["line"]!=result["advanced"]
    if name.startswith("rc02"):return result
    assert one("line")["children"]==3
    assert movie[1]["frames"]>0
    result.update(submissions=movie[1]["frames"],op_ms=movie[1]["ms"]-one("video_started")["ms"],
                  sync_warnings=[line for line in log.splitlines() if "out of sync" in line])
    if proof['mode'] in ['video','hold','poem','postload']:
        assert result['movie'][0]=='ended' and result['pcs']==40 and result['stages']==20
        assert result["breaks"]==dict(text=40,group_fade=8,transition=8)
    if proof["mode"]=='hold':
        assert result["seen"] and result["read_only"] and one("released")["ms"]>one("line")["ms"]
    if proof["mode"]=='video':
        assert movie[1]["status"]=="ended" and "video" not in proof["sent"] and result["submissions"]>100
    else:
        assert movie[1]["status"]=="cancelled" and movie[1]["cancel"]=="player_skip"
    if proof['mode'] in ['right','rule','brief']:
        assert movie[0]['status']=='cancelled' and movie[0]['cancel']=='player_skip'
    if many("white"):
        assert all(w["position"]=="(0.0, 0.0)" and w["size"]==w["surface"]=="(1280.0, 960.0)" for w in many("white"))
        sweep=many("white")[-1]["sweep"]
        assert many("pinned") and all(row["sweep"]==sweep for row in many("pinned"))
        result.update(sweep=sweep,pinned_frames=len(many("pinned")))
    if proof['mode']=='rule':
        result["remaining_at_8716_text"]=one("continued")["frozen"]
        if name=="r02-tap":
            assert one("continued")["held"] is False and result["remaining_at_8716_text"]==0
            assert 0.1<result["sweep"]<0.9 and result["pinned_frames"]>=2 and not many("pinned")[-1]["held"]
    return result

if __name__=="__main__":
    if not __debug__:raise RuntimeError("Assertions required")
    checks=[check(c) for c in ["rc02-a","rc02-early","rc02-normal","r02-poem","r02-hold","r02-rule","r02-right","r02-tap","r02-video",*sys.argv[1:]]]
    assert len({(c["line"],c["advanced"]) for c in checks if "line" in c})==1
    print(json.dumps(checks,ensure_ascii=False,indent=2))

