"""Offline checks of the narrow native Aya06 handoff. Never opens a picture or starts an engine."""
from __future__ import annotations

import hashlib
import itertools
import json
import re
import zipfile
from pathlib import Path

from cases import _compact, _expression, _vary


def verify_aya06(bridge, fn, require, temp):
    def pinned(p, key):
        data = p.read_bytes()
        require(hashlib.sha256(data).hexdigest() == key, p.name)
        return json.loads(data)

    root = temp.parents[2]
    media = root / "成品/我们没有翅膀 重制版/formal_data"
    capture = temp / "regression/handoff07/handoff"
    current = pinned(capture.parent / "run.json", "07591a6c85f760aac50dfc42bb6065bc925ec61886ea1a70dc0e5334ef2283ca")
    require(current["version"] == "combined07", "capture version")
    witness = pinned(capture / "otr.json", "e026e2cde4e9b994cf6b8cbf0435bcf7ee6fab56a9d185ad4a684cd7b13ff3f4")
    for key, frame, fast, held in [("direct", 640, False, ["0:0"]), ("fast", 729, True, [])]:
        group = witness["runs"][key]["frames"]
        row = next(v for v in group if v["clock"]["on"])
        require(row["frame"] == frame and row["fast"] == fast and row["where"] == ["OTR", "s03c_06a.tob", "line-76"]
                and row["clock"]["site"] == 10972 and row["clock"]["slots"] == held, key)
        delay = [v["frame"] for v in group if any(a["wait"] > 0 for a in v["actors"])]
        require(delay == ([733,734,735,736] if fast else []), "clock restarted")
    require([["OTR", "s03c_06a.tob", "line-76"], "action", 729] in witness["path"], "action before line")
    # A later wait is visible in the same frame in both OT examples. This is not a token observation.
    for key, pin, frames, offset, following, success in [
        ("filter", "dca237f1d7be6ffc0064a536fc28c4261869a197686fcf2f7f0684b6dbd90db3", (1114,1169),3668,3708,False),
        ("mixed", "74aa6796632528381d93f27ce0055241e1052cee9310935bf5ce0eedb3cd335a", (911,996),8880,8920,True)]:
        result = pinned(capture / (key+".json"),pin)
        for label, number in zip(("direct","fast"),frames):
            actions = [q[0][-1] for q in result["path"] if q[1]=="action" and q[2]==number]
            first = next(v for v in result["runs"][label]["frames"] if v["clock"].get("on"))
            require(first["frame"]==number and first["clock"]["site"]==offset and bool(first["clock"]["slots"])==success
                    and first["where"][-1].endswith(":"+str(following))
                    and any(q.endswith(":"+str(offset)) for q in actions),key)

    old = Path(__file__).resolve().parent / "archive/r07/project/motion/bridge.gd"
    require(hashlib.sha256(old.read_bytes()).hexdigest()=="8a2f685acde7f0032c72e255625d6a70ddea9f4deabed4df49b190ba968a444e",
            "r07 reference")
    before = old.read_text("utf8")
    for name in ("_stock_clock", "_watch_stock", "watch_stock", "_reading_cut", "_live_cut", "_story_live", "_request"):
        expected=fn(before,name)
        if name=="_request":
            # r13 adds only a conditional first-draw callback after the unchanged service guard.
            hook = ('\tif key == "actors" and _portrait_drawn != 3 and not RenderingServer.frame_post_draw.is_connected(_portrait_post_draw):\n'
                    '\t\tRenderingServer.frame_post_draw.connect(_portrait_post_draw, CONNECT_ONE_SHOT)\n')
            marker = '\tif _live.has(key):\n'
            require(expected.count(marker)==1,"unique service guard")
            expected=expected.replace(marker,hook+marker)
        require(expected==fn(bridge,name), "changed "+name)
    # Exact old body, excluding the new branch and adjacent comments.
    previous = fn(before,"_stock_context").split("\n",1)[1].split("\n\treturn result")[0]
    shared = fn(bridge,"_page_context").split("\n",1)[1].split("\n\treturn result")[0]
    shared = re.sub(r"\tif runtime != null:.*?\telif cut and \(ref.source", "\tif cut and (ref.source",shared,flags=re.S)
    require(shared==previous, "OT/stock gates changed")

    source = _compact(fn(bridge, "_aya06_page"))
    head = re.search(r"if (ref.source .+?):\n\t\treturn false",source)[1]
    reject = _expression(head.replace('state.get("kind")','kind')
                         .replace('state.get("action") is Dictionary','typed')
                         .replace('state.action.get("command")','cmd').replace('"otr.aya06_program"','real')
                         .replace('render is Dictionary','valid').replace('.tob','_tob'))
    valid_scenes = ["s03c_06a.tob", "s03c_06b.tob", "s03c_06c.tob"]
    scenarios = 0
    for src, scene, kind, typed, cmd, site, valid in itertools.product(
            ("OTR","OT","Prelude"), valid_scenes+["s03c_07a.tob", ""], ("action","line","choice"),
            (False,True), ("otr.aya06_program","otr.aya06_donor_tail","ot.stage_approx"), (-1,10972), (False,True)):
        expected = (src=="OTR" and scene in valid_scenes and kind=="action" and typed and cmd=="otr.aya06_program" and site>=0 and valid)
        require(reject(ref__source=src,ref__scene=scene.replace(".tob","_tob"),kind=kind,typed=typed,cmd=cmd,real="otr.aya06_program",
                       site=site,valid=valid) != expected,"scene guard")
        scenarios += 1
    owner = re.search(r"if (runtime != presentation.+?):\n\t\treturn false",source)[1]
    checks = _vary(owner, {'runtime._owner.get("generation")':'stamp'}, {
        "runtime":(21,13), "presentation___otr_aya06":(21,22), "runtime___active":(False, True),
        "runtime___fault":(False, True), "stamp":(3,4,None), "presentation___generation":(3,2)},
        False,require,"owner")
    scope = re.search(r"if (running.is_empty.+?):\n\t\treturn false",source)[1]
    checks += _vary(scope, {'is_same(running, state.action.get("aya06_scope"))':'same',
        'running.get("id")':'identity', 'state.action.get("id")':'action_id',
        '"otr-aya06:%s:%s" % [ref.scene, ref.step]':'locator',
        'running.get("source_owner") is String':'typed', 'runtime._owner.get("source_owner")':'origin'},
        {"running":(True,False),"same":(True,False),"identity":("i","x"),"action_id":("i","z"),
         "locator":("i","x"),"typed":(True,False),"running__source_owner":("a","","x"),"origin":("a","y",None)},
         False,require,"active scope")
    live_ref = re.search(r"if (not ref.has.+?):\n\t\t\treturn false",source)[1]
    for field in ("scene","epoch","visit_id"):
        checks += _vary(live_ref,{"ref.has(field)":"has","ref[field]":"v","running.get(field)":"ongoing",
             "runtime._owner.get(field)":"initial"}, {"has":(True, False),"v":("a","b"),
             "ongoing":("a","c",None),"initial":("a","d",None)},False,require,field)
    require('if ref.step != running.get("step"):' in source,"step")
    require('if not is_same(row.get("render"), render):' in source,"render identity")
    gate = re.search(r"if (origin.get.+?):\n\t\t\treturn false",source)[1]
    checks += _vary(gate,{'origin.get("start")':'start','render.get("from")':'before','render.get("to")':'after'},
                    {"site":(10972,10973),"start":(10972,10971,None),"before":(21,22),"after":(22,21)},False,require,"pair")
    data = pinned(media/"presentation-otr-aya06-r01.json","ce2916752a1db21e2ef6c9a2583a15a8c41f27503f51026519fe33a003688dd9")["scenes"]
    data["s03c_06c.tob"] = pinned(media/"presentation-otr-aya06c-opening-r05.json",
                         "251b19238693e569d00d2268c4aa29d574018e5e1a452b6202a853454d45c42e")["program"]
    def accept(raw):
        return _expression(raw.replace('effect.get("type")','effect').replace('== -1','== normal_cross').replace('render.get("ms")','ms')
                           .replace('origin.get("native")','native')
                           .replace('s03c_06a.tob','A').replace('s03c_06b.tob','B'))
    plain = accept(re.search(r'return (effect.get\(.+)',source)[1])
    special = accept(re.search(r'return (origin.get\(.+)',source)[1])
    require('if origin.get("native") == "op103":' in source,"exact opcode")
    totals = {}
    for name, program in data.items():
        passed, other, refused = [], [], []
        for step, group in program["groups"].items():
            for row in group:
                if "render" not in row:
                    continue
                render, site = row["render"], row["origin_site"]
                op, pc = site["native"], site["start"]
                values = dict(normal_cross=-1,effect=render["effect"]["type"],ms=render["ms"],native=op,site=pc,ref__scene=name[7].upper())
                if render["from"]==render["to"] or not (plain(**values) if op=="op103" else special(**values)):
                    refused.append(pc)
                elif op == "op103":
                    passed.append(pc)
                else:
                    other.append(pc)
                if pc==10972 and name=="s03c_06a.tob":
                    require(step=="line-76" and pc in passed and render["from"]==21 and render["to"]==22,"actual case")
        totals[name] = [len(passed),sorted(other),len(refused)]
    require(list(totals.values())==[[20,[8090],15],[32,[3767,3996],10],[20,[],36]],totals)
    seal=pinned(temp/"release/combined07/seals/actors.json","4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667")
    with zipfile.ZipFile(temp/"actors/versions/r04.zip") as archive:
        k="formal/otr_aya06_runtime.gd"
        raw=archive.read("project/"+k)
        require(hashlib.sha256(raw).hexdigest()==seal["files"][k]["sha256"],"runtime")
    runtime = raw.decode("utf8")
    require('_running = scope' in fn(runtime,"run") and '_submit(row.render,int(site.start),host,_skip(provider))' in fn(runtime,"run")
            and fn(runtime,"_submit").index("_begin_poses(host,before,after)") < fn(runtime,"_submit").index('_active = {"pc":site')
            and 'PortraitHooks.classify(host._stage' in fn(runtime,"_begin_poses"),"original submit")
    return {"modes":scenarios, "negative_and_positive_checks":checks, "programs":totals,
            "captures":"combined07 metadata: OTR old delay 733..736, OT filter and mixed comparison"}
