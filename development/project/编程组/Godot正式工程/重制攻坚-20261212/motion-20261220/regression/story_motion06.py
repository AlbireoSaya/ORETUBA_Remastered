"""Offline assembly of the exact runtime observations, including each earlier failed gate."""
import json
from pathlib import Path
from regress import F,I,HERE,WORK,read,sha,need,emit
import readback
import story_cutover_review as original
import story_return03 as extra

def verify():
    need(sha(HERE/"story_cutover_review.py")=="c0c61bb896af5e20ba7529be0b759682bf35a461f2335f06f016f630fc8f2154"
         and sha(HERE/"story_return03.py")=="56741d04468ac32ce72453ecdd2c88f7b062c7256e29f8392e86b94cfc982968","scripts")
    anchor=original.RECEIPT
    need(sha(anchor)=="a2ef7ce0caea46476f68c0d91403241beb6b66393e460d2b29f980163e42eae4"
         and original.review()==read(anchor),"primary verification")
    runs={}
    for i,rc,seat in [(1,11,"fe1efa0fcf5821fad32243fad0d458682b79700c27786e10be4164043554582d"),
                      (2,15,"946452d3d48fc8c31a22f135476a3f620c4e1c07cd2d6c77d0bfc51949a33348"),
                      (3,0,"140cb9f636152014231d8f187c66024eaa26b63be5763ce4643f4a9a8309f616")]:
        label="storyrest%02d"%i
        d=WORK/label/"candidate"
        cfg=read(d.parent/"run.json")
        term=read(d/"seat.json")["terminal"]
        need(sha(d/"seat.json")==seat and term["returncode"]==rc and term["cleanup_ok"]
             and cfg["pck"]==original.CONFIG.sha and cfg["checks"]["production"]==read(anchor)["production"]
             and cfg["probe"]==sha(d.parent/"probe.gd") and cfg["seed"]==sha(d/"inputs.json")
             and read(d/"inputs.json")["formal-saves-cleared/slot-31.a.save"]==original.DONOR_SHA,label)
        runs[label]=dict(seat=seat,probe=cfg["probe"],rc=rc)
    first=read(WORK/"storyrest01/candidate/result.json")
    need(first["errors"]==["hiy-window","store-failure-protection"] and "protected" not in first
         and first["hiy_window"]["failure"]["gate"]=="mode-changed"
         and first["hiy_window"]["last_attempt"]["layout"]["actual"]==[1440,1080],"first gates")
    need('already a variable named "p"' in (WORK/"storyrest02/candidate/game.log").read_text("utf8")
         and not (WORK/"storyrest02/candidate/result.json").exists(),"compilation failure")
    job,r,summary,closure=readback.sealed("storyrest03","candidate")
    need(closure=="76eafabea2465cdcbf0abac552342703b79d940970958774d631a878507895a9"
         and len(r["checks"])==8 and all(r["checks"].values()) and r["navigation_exit"]==475
         and r["fault_host"]["frame"]==477 and r["quality"]["requested_before"]=="auto"
         and r["quality"]["bridge_before"]["mode"]=="standard" and
         json.loads(json.dumps(extra.inspect(job,r)))==summary,"final appendix")
    h=r["hiy_window"]
    manual=I/"voice/visible/hiy-window-storyrest03-review01.json"
    need(sha(manual)=="aa31d2bec6cbb9e184aa186ae0dc5b8c542b1efd679783628bd7a287bf0f8a6f","window evidence")
    return dict(verifier=sha(Path(__file__).resolve()),candidate=original.CONFIG.sha,
                original=sha(anchor),retries=runs,completion=closure,slot=original.DONOR_SHA,
                history_guard=r["protected"],windows={k:[s["voice"]["seconds"],s["actor"]["mouth"],s["sha256"]]
                    for k,s in h["shots"].items()},manual_record=sha(manual),
                excludes=["cold latency correction","all routes","end-to-end disk fault in player UI"])

if __name__=="__main__":
    dst=WORK/"story-motion06-scoped.json"
    result=verify()
    if not dst.exists():emit(dst,result)
    need(read(dst)==result,"frozen receipt changed")
    print("VERIFIED scopes only",sha(dst))
