"""Targeted low/off/low controller check. No preferences file or live UI is touched."""
import hashlib
import json
import re
from types import SimpleNamespace as Box

from baseline import I, digest, read, require, sealed, verified_ui, V, UI_SUMMARY, UI_INPUTS
from burst import Trace, constant, gc
from flow_return import plan


def bridge02():
    plan()
    archive = I/"release/combined02"
    seal = read(archive/"seals/bridge.json","6f001278889d775e571915641551ebf47c5055de650ed49a758f065e2c469baa")
    entry = seal["files"]["motion/bridge.gd"]
    with (archive/"Wingless.pck").open("rb") as stream:
        # Immutable member position in the package pinned and verified above.
        stream.seek(35519232)
        blob = stream.read(entry["bytes"])
    require(hashlib.sha256(blob).hexdigest()==entry["sha256"],"combined02 bridge")
    require(digest(archive/"seals/resources.json") ==
            "f86057175848b98ffcaa3ad97c33c1d199b8fccfd5cecd833636ebd25b29d107","resource version")
    return blob


def exercise(blob,stage):
    title_id = "tl2_bg1"
    run = Trace()
    run.initialise(False)
    res,t = run.resources,run.title
    res["Assets"].clear = lambda:None
    gc.bind(sealed()["motion/resources.gd"].decode(),["reset"],res)
    b = blob.decode()
    # Only adapt the syntax, following the sealed branch order. The domain
    # fixture below authorizes one ordinary page. There is no real profile.
    b = b.replace("match values.get(\"motion_quality\", \"off\"):",
                  "quality = values.get(\"motion_quality\", \"off\")")
    b = re.sub(r'^\t\t"(auto|high|low)":$',r'\tif quality=="\1":',b,flags=re.M)
    before,match_body = b.split("quality = values.get(\"motion_quality\", \"off\")",1)
    match_body,after = match_body.split('\n\treturn "static"',1)
    b = before+'quality = values.get("motion_quality", "off")'+re.sub(
        r"^\t\t\t(\t*)",r"\t\t\1",match_body,flags=re.M)+'\n\treturn "static"'+after
    b = b.replace("_live.has(key)","(key in _live)").replace("requested is String","isinstance(requested,str)")
    values = dict(motion_title=title_id,motion_quality="low",reduce_motion=False)
    host = Box(_ui=Box(values=values),_playing=False,_title=Box(visible=True),_title_data_initialized=True,
               _available=True,_progress_modes=Box(busy=False),_session=Box(_profile={}))
    def request(key):
        require(key=="title" and env["_title_id"]==title_id and env["_mode"]=="low", "unexpected service")
        run.select(env["_title_id"])
        env["_live"].update({"title","resources"})
    env = gc.bind(b,["_quality","_resolve_title","_clear","_refresh","_release"],{
        "_host":host,"RESET_ORDER":constant(b,"RESET_ORDER"),"_accepted":False,
        "_mode":"static","_scope":"idle","_title_id":"","_generation":0,"_live":set(),
        "_transition":"","_resetting":False,"_seeking":False,"_sync_pause":lambda:None,
        "_in_gallery":lambda:False,"_domain":lambda:"cleared","_script_for":lambda _:Box(
            resolve=lambda q,p,d:q if q==title_id and d=="cleared" else ""),
        "_nodes":{"title":Box(reset=t["reset"]),"resources":Box(reset=res["reset"])},
        "set_process":lambda _:None, "is_instance_valid":lambda _:True,"_request":request,
    })
    env["_refresh"]("initial")
    if stage=="worker":
        run.frame()
        run.frame()
        require(run.worker is not None,stage)
    else:
        run.finish()
        require(t["_hz"]==12 and t["_visible_id"]()==title_id, "low")
        t["_layout"].holding = stage=="held"
    if stage=="reduce":
        values["reduce_motion"] = True
    else:
        values["motion_quality"] = "off"
    env["_refresh"]("preference")
    require(env["_mode"]=="static" and env["_scope"]=="idle" and env["_title_id"]==""
            and not env["_live"] and values["motion_title"]==title_id, "static policy")
    require(t["_painting"] is None and t["_hz"]==0 and not t["_visible_id"]()
            and t["_layout"].base and not res["_queue"] and res["_ticket"]==-1 and not res["_out"], stage)
    if stage=="held":
        require(t["_restore_pending"] and t["_layout"].position==title_id, "moved mid-press")
        t["_layout"].holding = False
    if run.worker:
        run.worker.run()
    run.frame()
    require(run.worker is None and not t["_layout"].position and not t["_restore_pending"], "reset incomplete")
    require(run.count["late_results"]==int(stage=="worker"), "late worker handoff")
    values.update(motion_quality="low",reduce_motion=False)
    env["_refresh"]("preference")
    run.finish()
    require(t["_visible_id"]()==title_id and t["_hz"]==12 and res["_nonce"]==2, "reopen")
    return dict(source_scenario=stage, old_results_discarded=run.count["late_results"],
                reopened_ticket=res["_nonce"], resumed_hz=t["_hz"])


def collect():
    _,records,_ = verified_ui(V,UI_SUMMARY,UI_INPUTS)
    report = records["early"]
    check = read(V/"early/verification.json")
    photos = {}
    for k in ("boot","display"):
        filename = k+".png"
        require(filename in report["screens"] and report["checks"]["capture_safe_"+k] and
                digest(V/"early"/filename)==check["screens"][filename],k)
        photos[filename] = check["screens"][filename]
    result={"low_photos":photos}
    for key,b in (("interface01",sealed()["motion/bridge.gd"]),("combined02",bridge02())):
        result[key]=dict(bridge_sha256=hashlib.sha256(b).hexdigest(),
                         cases=[exercise(b,stage) for stage in ("shown","held","worker","reduce")])
    return result


if __name__=="__main__":
    print(json.dumps(collect(),indent=2))
