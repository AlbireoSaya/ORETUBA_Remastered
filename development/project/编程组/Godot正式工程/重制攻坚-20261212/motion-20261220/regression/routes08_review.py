"""Offline command-level review of the frozen 08 receipts. Never import a game launcher to run it."""
import hashlib
import json
import sys
from pathlib import Path
import cross, cross_turns, nested_review, readback
from regress import F, WORK, USER, PACK, emit, read, sha, need
sys.path.insert(0,str(F/'release'))
from motion_pack import pk

def pin(path, expected):
    need(sha(path)==expected,path.name)
    return expected

def synchronized(pair,side,ids):
    need([v["actor"]["id"] for v in pair]==ids,"pair identity")
    a,b=(pair[int(side)]["surface"],pair[int(not side)]["surface"])
    need(a["visible"] and b["visible"] and b["donor_visible"] and b["own"]==0
         and b["target"]==b["node"] and b["donor"]==a["node"]
         and b["borrowed"]==a["texture"] and a["texture"]!=b["texture"],"layer correspondence")

def np_check(res,rows,actions):
    member=res["formal/np_r10_data/a03_a0.json"]
    gd=res["formal/np_r10_presentation.gd"]
    need(hashlib.sha256(member).hexdigest()=="1a5681bfb1eacdd9ad854e5b518a978c308a615a74e04d8411f0702861d7449b"
         and b'const STAGE_TRANSITION_SCALE := 1.5' in gd,"NP graph")
    nodes={v["id"]:v.get("np_node") for v in json.loads(member)["steps"]}
    old=rows[0]["clock"]
    need([old["front"][z]["actor"]["id"] for z in ("3","5")]==[717517,717515]
         and old["pending"]["5"]["id"]==717321 and old["pending"]["5"]["site"]["CODE"]==14980,"preloaded")
    base="a03_a0/CODE/"
    sites=[(a["frame"],a["where"][-1]) for a in actions if a["phase"]=="np-return"]
    out={}
    for code,after,count in [(47264,47400,15),(47400,47472,18)]:
        k=base+str(code)
        n=nodes[k]
        args=n["semantics"]["source_push_order"]
        need(n["operation"]=="np.call._DrawScene" and n["next"]==base+str(after)
             and args[1:]==[0,2,8,-1,-1,0,500,0],k)
        if code==47264:
            need(args[0]["sha256"].encode() in gd and args[0]["sha256"].startswith("07ee686b"),"white literal")
        else:
            need(args[0]=="BG30A" and 717522 in n["semantics"]["asset_uses"],"background")
        indexes=[i for i,row in enumerate(rows) if row["where"][-1]==k]
        start=indexes[0]
        need(len(indexes)==count and indexes==list(range(start,start+count))
             and (rows[start]["frame"],k) in sites and (rows[start+count]["frame"],n["next"]) in sites,k)
        samples=[]
        for i in indexes:
            row=rows[i]; c=row["clock"]; t=(1-c["fader"])*750
            dt=rows[i-1]["clock"]["clock"]-rows[start-1]["clock"]["clock"]
            need(c["id"]==k and c["owner_visible"] and c["old"] and not c["wipe"] and
                 not c["pending"] and abs(dt-t)<.005 and c["current"]["alpha"]==1 and
                 c["retired"]["alpha"]==c["fader"],(k,row["frame"],t,dt))
            if code==47264:
                need(c["bg_color"]==16777215 and c["bg"]["id"]==-1 and c["changed"]==(t>=375)
                     and list(c["pairs"])==["5"] and c["front"]["5"]["actor"]["id"]==717321,"pair")
                pair=c["pairs"]["5"]
                synchronized(pair,c["changed"],[717515,717321])
                destination=pair[1]["surface"]["texture"]
                key="portrait:asu03a" if c["changed"] else "portrait:asu03j"
                need(row["stock"]==len(row["tokens"])==1 and all(
                    a["id"]==a["target"]==key and a["mode"]=="dynamic" and a["pose_wait"]==0
                    for a in row["tokens"]),"single live actor")
            else:
                need(c["bg"]["id"]==717522 and not c["pairs"] and not c["changed"] and not c["front"]
                     and not row["stock"] and not row["tokens"] and c["old5"]["actor"]["id"]==717321
                     and c["old5"]["surface"]["texture"]==destination,"background-only new page")
            samples.append([row["frame"],round(t,4),c["changed"]])
        need(samples[0][1]==0 and samples[-1][1]>650 and
             all(b[1]>a[1] for a,b in zip(samples,samples[1:])),k)
        out[k]=samples
    tail=[row for row in rows if row["where"][-1]==base+"47472"]
    need(len(tail)==34 and all(not row["stock"] and not row["tokens"] and
         not any(row["clock"][key] for key in ("old","front","pairs","pending")) for row in tail),"settled")
    return {"samples_frame_ms_new":out,"tail":len(tail),"overlap":False,"image_readback":False}

def main():
    d,x,r,h=readback.sealed("cross08","full")
    need(h=="62fed249463209b2d57212d793f4d98c5cb740fe32bf92771b5188947073691c","cross")
    v=pin(d/"verified.json","b2e1c96cd5d6979808137bbc5b94a767e29d267c24cf06dc2a92b5f9277537ff")
    p=pin(d/"post.json","b127edb524986af3af6f77cd4169c91aab2b4a8ce27ed737bb3365cf520e1011")
    run=read(d.parent/"run.json")
    need(cross.inputs("full")==run["checks"]["scene"] and
         json.loads(json.dumps(cross.inspect(x)))==r and not r["pixels_read"],"unchanged legacy")
    need(cross_turns.verify_post(d)==read(d/"post.json") and read(d/"post.json")["post_ok"],"post")
    res=pk.parse((d.parent/"host"/PACK).read_bytes())
    a=read(d/"actors-qa.json")["test"]["turns"]
    u=a["strict"]
    need(u["sha"]==hashlib.sha256(res["motion/identity/source-OTV.json"]).hexdigest()
         and u["registered"]==u["pair_count"]==u["kind_ok"]==850 and u["old_registered"]==0
         and u["wrong_sizes"]==3400 and not u["mismatches"] and a["probe"]["rejected"]==10
         and a["sizes"]["truncate_first"]==182,"OTV")
    report={"script":sha(Path(__file__)),"pack":run["pck"],"cross08":h,"original":v,"post":p,
            "turns06b":u,"legacy_errors":[],"cases":{}}
    for tag,rr in x["frames"].items():
        orig=r["cases"][tag]
        report["legacy_errors"]+=[tag+"/"+k for k,val in orig.items() if val is False]
        if tag=="np-return":
            report["cases"][tag]=np_check(res,rr,x["actions"])
            continue
        for_ota=tag.startswith("ota-")
        active=[(row["frame"],row["clock"]) for row in rr if row["clock"]["duration" if for_ota else "active"]]
        need(len(active)=={"ota-wave":27,"ota-return":26,"entrance":6,"same":6}[tag],tag)
        for frame,c in active:
            if for_ota:
                need(c["shader"]==c["blend"] and c["duration"]==1 and c["kind"]==7 and
                     orig["settled"] and orig["correct_sides"],tag)
                if tag=="ota-wave":
                    need(c["changed"]==(c["blend"]>=.5),frame)
                    synchronized(c["pairs"]["1"],c["changed"],[61893,61897])
                else:
                    need(not c["pairs"] and [c["pages"][c[k]]["actors"][slot]["actor"]["id"]
                         for k,slot in (("outgoing","1"),("incoming","0"))]==[61914,61923],tag)
            else:
                need(orig["native"] and not orig["tail_delays"] and c["duration"]==300 and
                     c["draw"]==c["phase"]==c["elapsed"]/300 and not c["slots"] and
                     c["entries"]==(["0"] if tag=="entrance" else []),tag)
        report["cases"][tag]=dict(frames=len(rr),active=len(active),first=active[0][0],last=active[-1][0])
    need(sorted(report["legacy_errors"])==["np-return/correct_sides","np-return/dual_consistency"],"scope")
    for name,pin0 in {"restores08":"bc6421b0c4a52603590412d1200318ae70419570e4064b2fed3db0f02472e7b2",
                      "journey08b":"547692e42f90647be90116dbc893c041f5b6d471d1f7b942422ba50653483c42"}.items():
        o=WORK/name
        pin(o/"complete.json",pin0)
        analysis=nested_review.analyze(name)
        need(all(analysis[k] for k in ("process_ok","assertions_ok","observations_ok")),name)
        need(read(o/"run.json")["pck"]==run["pck"],name)
        folder=o/("journey" if name=="journey08b" else "restores")
        report[name]=dict(pin=pin0,members=read(folder/"verified.json")["summary"])
    old=WORK/"journey08/journey"
    report["failed_branch"]=pin(old/"result.json","ccfc027732e918b004c22075ea6f54a5690f03d24b6d5dfffe04ec126102e9d1")
    report["cleared_menu"]=pin(old/"roaming"/USER/"formal-saves-cleared/auto-02.a.save",
                               "0b33bf0aced28acdfecb6705e3c5a10d8335dd8cad6b32aaa57abe4512fc7ca7")
    need(read(old/"result.json")["errors"]==["branch0"] and read(old/"seat.json")["terminal"]["returncode"]==11,"old")
    b=read(WORK/"journey08b/journey/branch.json")
    need([i["button"] for i in b["inputs"]]==["Option1","PreviousChoice","Option2"] and
         all(i["hit"] and i["sent"]==["window-local-click"] and len(i["signals"])==1 and
             i["before"]["cleared"] for i in b["inputs"]),"real UI")
    report["clicks"]={i["button"]:i["signals"][0] for i in b["inputs"]}
    dst=WORK/"routes08-review-v1.json"
    if not dst.exists():emit(dst,report)
    need(read(dst)==report,"receipt")
    print("VERIFIED",sha(dst))

if __name__=="__main__":main()
