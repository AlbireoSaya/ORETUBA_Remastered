"""Offline recheck of tools03-motion06. The first live exit stays 11 and its HIY gate stays failed."""
from types import SimpleNamespace
import json
from pathlib import Path
import re
import story_cutover as sc
from regress import WORK,HERE,USER,ASSET,sha,read,need,exact,emit
import readback

META={
    "storyprod01":("full",11,"f7e9f8e9e396c3c51cbbb48c1112e0bc7ab86fa1ad823cbb070122cbcce39ede",
                    "26b4c58312c64594f2109ac1ff16881f865d2cd910559c2e796eddf18bed9996",
                    "390e6034d8cb7e085bee30ae58b8e47914c4f02e4dc56211321a73baf8582c86"),
    "storynone01":("missing",0,"f409e0d0f0fc7c51967eb02c1fc50480d274911912a0a19178f7c5a1a4ba4cc4",
                    "4b0b2e261586234a6b867743acf1076126d48d3a988e89b1e8237f1e1dbfef89",
                    "24139517771c2f2b89c0375cd8c4b1b3009f66fc7b56c9f26c5ad33e80f1ae04"),
    "storybad01":("damaged",0,"33dc02b08a2dc82a39eeaa16411fac8aa2bb84ea5a075422e23e397bef82fe84",
                   "e0ba5d6b778da341ee01837ece60e68868a5529f93a8c99959546f854700f588",
                   "59f03e8bd9c46035206bc156936b79eb6c4c3ab3a7dedb065972d42ffd71dcdc"),
}
DONE={"storynone01":"75a6bf954c8bd1d02d4387ad1961607d4a4fed5514f58499acdca8576a6a4825",
      "storybad01":"31014ecf7e86cd6c0b253b3703ab7af0fc86194418c28ba688df81f187c49cd6"}
DONOR=WORK/"storyprod01/candidate/roaming"/USER/"formal-saves-cleared/slot-31.a.save"
DONOR_SHA="7a92614c76b6111d1886db8664e0d648bffeb1b019eb64d6573b440dd866bde6"
RECEIPT=WORK/"story-cutover-observed01.json"
CONFIG=SimpleNamespace(version="tools03-motion06",
     sha="142da67f2513d3abb977c7b3ea6c2cde4b1efdc64fb32b97072e34ed3547086d",
     delta="83f880a42c9001d277e033e2f2740a4139a17ad4a2619b8d930f44b3dc76b765",
     preload="load-motion06",verdict="cf9537a79481b48f4cd44a524f013519e6c7ea8eca3e0dcb69f9a81ac84c84fd",
     actors="6b6a6647bb978c2c8fd7b251bce84118510dbd5ac24734ef79c79647eefeb7b2")

def story(label,production):
    supply,rc,pin,run_pin,seat_pin=META[label]
    folder=exact(WORK/label,WORK)
    d=exact(folder/"candidate",folder)
    run=read(folder/"run.json")
    x=read(d/"result.json")
    seat=read(d/"seat.json")
    terminal=seat["terminal"]
    need(sha(d/"result.json")==pin and sha(folder/"run.json")==run_pin and sha(d/"seat.json")==seat_pin
         and terminal["returncode"]==rc and terminal["desktop_mode"]=="private" and
         terminal["desktop_name"].startswith("d77_private_") and all(terminal[k] for k in
         ("desktop_owned","desktop_closed","desktop_handle_closed","cleanup_ok")) and not any(
         terminal[k] for k in ("observer_errors","launch_error","timed_out")) and
         not seat["faults"] and seat["windows"] and seat["samples"],label)
    source,checks=sc.source(supply)
    checks["production"]=production
    need(run["checks"]==json.loads(json.dumps(checks)) and x["pin"]==run["pck"]==production["pck"] and
         run["version"]==CONFIG.version and x["profile"]=="cleared" and x["case"]==run["case"]=="candidate" and
         run["mode"]==x["mode"]==("live" if supply=="full" else "missing") and x["all_ages"]
         and run["probe"]==checks["generated"] and source==(folder/"probe.gd").read_bytes()
         and sha(d/"inputs.json")==run["seed"] and read(d/"launch.json")["pin"]==run_pin and
         all(sha(exact(folder/"host"/p,folder))==h for p,h in run["files"].items()),"lineage")
    log=(d/"game.log").read_text("utf8",errors="replace")
    need(log and not re.search(r"SCRIPT ERROR|ERROR:|adaptation|正式剧情停止在|Parse Error",log),"log")
    cards={r["tag"]:r for r in x["cards"]}
    home=cards["home"]
    need(x["cards"][-1]==home and home["policy"]["scope"]=="title" and not home["live_nodes"] and
         not home["actor_count"] and not home["voice"].get("playing") and
         all(v["age_ok"] and not v["motion_audio"] for v in x["cards"]),"home or voice")
    out={"rc":rc,"run":run_pin,"result":pin,"seat":seat_pin,"supply":supply,"checks":x["checks"],
         "timeline":sc.timings(x),"errors":x["errors"],"voice_position_at_card":
         {k:cards[k]["voice"]["seconds"] for k in ("anchor","spoken","readback")},
         "meshes":[cards[k]["active_mesh"] for k in ("anchor","spoken","readback")],"process_ok":rc==0}
    if rc==0:
        job,result,summary,seal=readback.sealed(label,"candidate")
        need(seal==DONE[label] and all(x["checks"].values()) and summary==sc.inspect(job,result,supply),
             "sealed fallback")
        out["complete"]=seal
    else:
        need(x["errors"]==["hiy-window"] and not x["ok"] and len(x["checks"])==10 and
             [k for k,b in x["checks"].items() if not b]==["hiy-window"] and
             "protected" not in x and not (folder/"complete.json").exists(),"scope")
        # Re-run every original card assertion up to the failed call without patching or faking a pass.
        try:
            sc.inspect(d,x,supply)
        except RuntimeError as exc:
            need(str(exc)=="HIY07C: ordinary title",str(exc))
            out["failed_postcondition"]=str(exc)
        else:raise RuntimeError("legacy failure changed")
        h=x["hiy_window"]
        need(h["entry_title"] and h["begin_domain"]=="cleared" and h["entry"]==
             ["Prelude","p03_01c.sob","prelude:p03_01c.sob:text:344:0"] and
             h["lead"]=="prelude:p03_01c.sob:text:9152:0" and h["visited"]==68 and
             h["first"]["hash"]==h["first"]["page"]==sc.hiy_window.TRACK and h["first"]["playing"] and
             not h["first"]["paused"] and h["policy"]["mode"]=="high" and not h["shots"] and
             not list(d.glob("hiy07c-*.png")),"HIY boundary")
        need(sc.independent(DONOR) and sha(DONOR)==DONOR_SHA,"slot-31 donor")
        out.update(donor=DONOR_SHA,hiy=h,storage_tail="not reached",
                   coverage=["intro","page-1","page-2","anchor","spoken","readback","home"])
    return out,{k:{v:cards[k][v] for v in ("position","body","layers","background","order")}
                for k in ("anchor","spoken","readback")}

def review():
    need(sha(HERE/"story_cutover.py")=="063fcd0b614aabbcf407d8806ea3280d77515bc2a97d161d5b2784ee41357a12","prior script")
    production=sc.candidate(CONFIG)
    proof={"script":sha(Path(__file__).resolve()),"production":production,"trials":{}}
    same=None
    for name in META:
        trial,stage=story(name,production)
        if same is None:same=stage
        need(stage==same,"same scene and layout")
        proof["trials"][name]=trial
    proof["checked_cast"]=same
    return proof

if __name__=="__main__":
    data=review()
    if not RECEIPT.exists():emit(RECEIPT,data)
    need(read(RECEIPT)==data,"evidence changed")
    print("Prefix verified. Original full exit remains 11.",sha(RECEIPT))
