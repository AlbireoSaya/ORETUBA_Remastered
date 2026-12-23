"""OTV M01_03, real cleared entry. Compare gain, pause, native slot return and interruption on the source clock."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

import combined
import isolate
import relay
import regress as base
from regress import HERE, DATA, read, exact, need, sha

EXTRA=HERE/"vita.gdpart"
PINS={
    "执行稿/r07/scenes/OTV-bb63046bb8cad03c22c4.json":"4001de6fa0bc61109dad9b3afbcb0f2159ba0523a78dbec75cd372a34dbe9b3c",
    "image-library/scenes/OTV-859409ee3f72177a132a4f4b.json":"f6a72af5c6efa83538ac2dea1602940df2f50ad7a7193915d271e613c554ec06",
    "character-program.candidate.json":"58376714b5cc64b79456f21d4e8b3e0c8e2969874fb71e4bcafb3d1eb75d221f",
    "stage-program.candidate.json":"9ec28b423de4a6a6610edd1e496bac00aec521d40583573724f55b91d374c57b",
}


def inputs():
    target="OTV:M01_03"
    age=read(DATA/"age-rating-r01.json")
    bank=exact(DATA/"chapter-entry/chapter-entry-r01.bin")
    need(sha(bank)==relay.BANK and target.encode() in bank.read_bytes() and
         target not in age["chapter_ids"] and target not in age["scenes"],"chapter policy")
    paths=[exact(DATA/p,DATA) for p in PINS]
    need(list(map(sha,paths))==list(PINS.values()),"OTV data")
    rows=read(paths[0])["steps"]
    ids=[row["id"] for row in rows if row["kind"] in ("choice","line")]
    need(ids[:19]==["line-"+str(i) for i in range(2,21)],"formal linear path")
    people,stage=[next(z["rows"] for z in read(p)["scenes"] if z["scene"]=="M01_03") for p in paths[2:]]
    picks=read(paths[1])["selections"]
    calls=[]
    for offset,asset,use in ((4684,"CHR.cpk::ST_KAA01E.png",100588),(5841,"CHR.cpk::ST_KAA01F.png",100590)):
        a=next(q for q in people if q["source_site"]["offset"]==offset)
        s=next(q for q in stage if q["site"]["offset"]==offset)
        image=next(q for q in picks if q["request"]["use_id"]==use)
        child=a["children"][0]
        r=image["request"]
        need(r["asset_key"]==asset==child["pose_binding"]["asset_key"] and
             r["source"]+":"+r["scene"]==target and a["source_site"]==s["site"] and
             s["kind"]==a["kind"]=="CharacterOpen" and child["actor_instance"]==100 and
             child["pose_binding"]["use_id"]==use and a["source_fields"]["FadeWait"]==0 and
             asset not in age["gallery_assets"] and image["status"]=="admitted_rendition","native actor")
        for part in image["rendition"]["parts"]:
            need(sha(exact(DATA/"image-library"/part["path"],DATA/"image-library"))==part["sha256"],"approved texture")
        calls.append({"offset":offset,"selection":r,"source":a["source_site"]["site_sha256"]})
    return {"chapter":target,"sequence":ids[:19],"program":PINS,"calls":calls}


def inspect(v):
    def body(row):
        return row["table"].get("100",{})
    def slim(row):
        focus=body(row)
        left=focus.get("old",{})
        return [row["frame"],focus.get("use"),focus.get("gain"),focus.get("alpha"),
                focus.get("fade",{}).get("elapsed"),left.get("left"),row["known"],focus.get("dynamic")]
    def right_pose(row):
        return body(row).get("use")==100590
    p=v["pause"]
    saved=v["stamp"]
    held=[p[q] for q in ("started","during","end")]
    before=body(p["before"])
    pauses=[body(q) for q in held]
    loaded=body(v["loads"]["active"]["state"])
    restored_gain=loaded.get("gain")==saved.get("gain")==before.get("gain")==1
    restored_timer=loaded.get("fade")==saved.get("fade")==before.get("fade")
    evidence=[row for tag in ("change","restored","dynamic") for row in v["passes"][tag] if right_pose(row)]
    arrival=[body(row)["gain"] for row in v["passes"]["arrival"] if body(row).get("use")==100588]
    early=before["fade"].get("elapsed")
    valid={
        "entered_before_end":bool(early is not None and 0<=early<.3),
        "appearance_fades":bool(arrival and min(arrival)<1 and arrival[-1]==1),
        "visible_gain":bool(evidence and all(body(q)["gain"]==body(q)["alpha"]==1 for q in evidence)),
        "old_layer_seen":bool(before["old"]),
        "paused":all(q["paused"] and q["stopped"] and q["overlay"] and not q["available"] for q in held),
        "paused_time_constant":all(a["fade"]==before["fade"] and a["old"].get("left")==before["old"].get("left")
                                   and a["old"].get("stopped") for a in pauses),
        "continued_after_resume":not body(v["stable"])["fade"] and not body(v["stable"])["old"] and v["stable"]["known"]==0,
        "slot_identity":saved==v["loads"]["active"]["wire"] and loaded["use"]==saved["use"]==100590,
        "slot_alpha":restored_gain and loaded["alpha"]==1,
        "slot_progress":restored_timer and early is not None,
        "before_jump_was_held":bool(body(v["before_jump"])["old"]),
        "jump_cleared":all(q["known"]==0 and body(q)["use"]==100588 and not body(q)["old"]
                            for q in (v["loads"]["interrupt"]["state"],v["after_jump"])),
        "title_released":v["home"]["known"]==0,
    }
    by_tag={tag:[slim(q) for q in rows] for tag,rows in v["passes"].items()}
    return {"observations":valid,"entered":slim(p["before"]),"loaded":slim(v["loads"]["active"]["state"]),
            "held":[slim(q) for q in held],"paused_us":held[-1]["stamp"]-held[0]["stamp"],
            "columns":["frame","use","gain","alpha","elapsed","old_remaining","watched","dynamic"],"passes":by_tag,
            "late":slim(v["dynamic_end"]),"initial_gain":arrival,"scope":"Frame and state probe without image output or playback sound."}


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("version",type=base.leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.mode="live"
    checks=isolate.configure()
    combined.authorize(a.delta)
    checks["route"]=inputs()
    raw=isolate.merged(EXTRA,"vita","run_vita",(
        ('if run_mode!="base":prefs["motion_quality"]="off" if run_mode=="off" else "high"','if run_mode!="live":return'),))
    combined.parse_gd(raw)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"isolate.py",HERE/"relay.py",HERE/"combined.py",EXTRA)}
    checks["trial"]["generated"]=hashlib.sha256(raw).hexdigest()
    base.candidate(a.version,a.sha,a.mode)
    if a.label=="audit":
        print(checks["trial"])
        return
    job,r=isolate.launch(a,"vita",raw,checks,timeout=200)
    result=inspect(r)
    isolate.close(job,result)
    print("OTV_CAPTURE",result["observations"])


if __name__=="__main__":
    main()
