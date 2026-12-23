"""Offline replay of the sealed UI observations. No launcher, cache or image output."""
from pathlib import Path
import hashlib
import json
import struct
from functools import lru_cache

F = Path(__file__).resolve().parents[2]
I = F.parents[5] / "临时/Wingless-FullMotion-20261219/formal"
V = I / "interface-tests/uiint01"
T = F / "title/project/motion/title"
PROOF = I / "reviews/title-r01/result.json"
REV = "e81d59ba768b0c5547bc12cebcedc6106f988b445eb356a8f26f2fd9fb25e896"
INDEPENDENT = "2e2dcdc60129c0f499ed68252ee4982197664bbf0dbe4694d296bd19b551d533"
UI_SUMMARY = "5ac298f5c85ae2e99ae7d499926fad7db3db6067871dfe1996120a4acc3013fe"
UI_INPUTS = "f636bd34831d702d4500e271dd9b45b93eac9926f869d82c68e8e5d14cbeb861"
TIMINGS = {
    "base04-event":"f8af3d80fc6a27f632efbf6b29752584e5211c29376d5a9ddbbfc8e1349939c8",
    "motion01-event":"5d27ad1239e6243324198014cf1e9c264692bb070b3b1a7709571a94148b1c81",
}


def require(condition, why):
    if not condition:
        raise ValueError(why)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path, expected=None):
    data = path.read_bytes()
    if expected:
        require(hashlib.sha256(data).hexdigest() == expected, path)
    return json.loads(data)


@lru_cache(maxsize=1)
def sealed():
    """Read only sealed programs, their metadata and the four ordinary menu alpha planes."""
    folder = I/"release/interface01"
    inputs = read(V/"inputs.json", UI_INPUTS)
    delta = read(folder/"delta.json", inputs["delta"])
    require(digest(folder/"Wingless.pck") == inputs["pck"] == delta["pck"], "sealed package")
    index = I/"base/members.jsonl"
    require(digest(index) == delta["index"], "UI source list")
    original = {m["path"]:m for m in map(json.loads,index.read_bytes().splitlines())}
    subset = {k:r for k,r in delta["overlay"].items() if r["owner"] == "title" or k in
              ("motion/bridge.gd", "motion/resources.gd", "motion/asset_io.gd")}
    for k in ["formal/ui/title_menu.gd"]+["r40/parasol/"+s+".png" for s in
                                       ("mist","garden","normal_0","selected_0")]:
        subset[k] = original[k]
    data = {}
    with (folder/"Wingless.pck").open("rb") as src:
        src.seek(32)
        src.seek(struct.unpack("<Q",src.read(8))[0])
        require(struct.unpack("<I",src.read(4))[0] == delta["members"], "PCK index count")
        for i in range(delta["members"]):
            path = src.read(struct.unpack("<I",src.read(4))[0]).rstrip(b"\0").decode()
            off,n,_,flags = struct.unpack("<QQ16sI",src.read(36))
            if path not in subset:
                continue
            entry = subset[path]
            require(not flags and n == entry["bytes"] and path not in data, path)
            pos = src.tell()
            src.seek(112+off)
            blob = src.read(n)
            src.seek(pos)
            require(hashlib.sha256(blob).hexdigest() == entry["sha256"], path)
            data[path] = blob
    require(data.keys() == subset.keys(), "selected members")
    return data


def identity():
    audited = read(PROOF, INDEPENDENT)
    bundle = I/"release/interface01"
    inputs = read(V/"inputs.json", UI_INPUTS)
    delta = read(bundle/"delta.json", inputs["delta"])
    sealed()
    modules = {}
    for module in ("title", "resources", "bridge", "options", "endings"):
        old = audited["seals"][module]
        seal = read(bundle/"seals"/(module+".json"), old["sha"])
        require(module+":"+old["rev"]+":"+old["sha"] in delta["modules"], module)
        for key, item in seal["files"].items():
            require(delta["overlay"][key] == dict(item, owner=module), key)
            if key in inputs["runtime"]:
                require(inputs["runtime"][key] == item["sha256"], key)
        modules[module] = old["sha"]
    require(modules["title"] == REV, "wrong title revision")
    return audited, modules


def verified_ui(path, expected_summary, expected_inputs):
    inputs = read(path/"inputs.json", expected_inputs)
    summary = read(path/"summary.json", expected_summary)
    require(all(summary[k] for k in ["complete", "intact", "cleanup", "ok"]), "UI run")
    require(inputs["pck"] == inputs["package"]["Wingless.pck"], "UI packaging")
    script = path.parent/"archived-scripts"/path.name/"interface.gd"
    sha = next(v for k, v in inputs["tools"].items() if k.endswith("/interface.gd"))
    require(digest(script) == sha, "watcher")
    records = {}
    for verifier in summary["cases"]:
        case = verifier["case"]
        folder = path/case
        require(verifier == read(folder/"verification.json") and verifier["ok"] and verifier["private"], case)
        require(digest(folder/"seat.json") == verifier["seat"], case)
        raw = read(folder/"result.json", verifier["report"])
        require(raw["case"] == case and not raw["leaks"] and raw["ok"] and raw["complete"], case)
        require(case not in records, "duplicate case")
        records[case] = raw
    return inputs, records, {x["case"]: x["report"] for x in summary["cases"]}


def unique(iterable):
    [item] = list(iterable)
    return item


def snapshot(r, name):
    return unique(x for x in r["states"] if x["tag"] == name)


def first(r, back, view, after):
    marker = unique(e[0] for e in r["events"] if e[1] == "mouse" and e[-1] == back)
    cue = unique(e[0] for e in r["cues"] if e[1] == "return" and e[-1] == back)
    draw, frame, old, name = r["title_changes"][0]
    post = snapshot(r, view)
    follow = unique(e[0] for e in r["events"] if e[1] == "mouse" and e[-1] == after)
    require(old == "" and name == post["painting"] == "tl2_bg1", view)
    require(marker < cue <= draw <= post["ms"] <= follow and frame <= post["frame"], "order")
    require(post["bridge"]["mode"] == "low" and post["title"]["hz"] == 12 and
            not post["title"]["paused"] and post["title"]["clock"] < post["clock_after"]["clock"], "clock")
    rs = post["resources"]
    require(rs["decoded"] == 1 and not any(rs[k] for k in ("pending","held_title","worker_count")), "handoff")
    return dict(pointer_marker_ms=marker, return_signal_ms=cue, first_visible_post_ms=draw,
                post_number=frame, signal_to_post_ms=draw-cue, pointer_marker_to_post_ms=draw-marker,
                next_pointer_marker_ms=follow, first_snapshot_ms=post["ms"], decoded=rs["decoded"],
                dispatch_release_time=None, maximum_frame_gap=None, input_test_in_preparation=False)


def retired(r):
    signals = [e for e in r["events"] if e[1] == "progress_signal"]
    changes = r["title_changes"]
    require(len(signals) == 8 and len(changes) == 4, "switch count")
    out = []
    for (start, stop), change in zip([(signals[2],signals[3]),(signals[6],signals[7])],
                                     [changes[1],changes[3]], strict=True):
        require(start[2:5] == ["cleared",True,""] and stop[2:5] == ["personal",False,""]
                and start[6] == stop[6] == 0, "permission and visibility")
        require(change[2:] == ["tl2_bg1",""] and start[0] <= change[0] < stop[0], "old title")
        out.append(dict(busy_observation_already_empty_ms=start[0], empty_post_ms=change[0],
                        post_number=change[1], new_domain_ms=stop[0],
                        busy_to_empty_post_ms=change[0]-start[0],
                        empty_post_before_new_domain_ms=stop[0]-change[0]))
    again = signals[5]
    pending, final = snapshot(r, "again_clear_mode"), snapshot(r, "cleared_restored")
    require(again[2:5] == ["cleared",False,""] and again[5]["title_id"] == "tl2_bg1"
            and again[6] == 15 and pending["title"]["pending"] and not pending["painting"]
            and changes[2][2:] == ["","tl2_bg1"] and final["resources"]["decoded"] == 2, "reentry")
    return out, dict(authorization_ms=again[0], pending_sample_ms=pending["ms"],
                     visible_post_ms=changes[2][0], authorization_to_post_ms=changes[2][0]-again[0],
                     cumulative_decode_count=2)


def control():
    comparison = {}
    for key, sha in TIMINGS.items():
        timing = read(I/"metrics"/key/"timing.json", sha)
        require(timing["ok"] and not timing["failures"], key)
        calls = [x for x in timing["calls"] if x.get("to") == "s04_13b.sob/line-89"]
        lines = [x for x in timing["lines"] if x["stage"] == "OT:PIC.LPK/ai_07.elg"]
        require(len(calls) == len(lines) == 2, "event replay")
        stats = []
        for call, line in zip(calls, lines):
            require(call["input"]+call["state"] == line["state"] and
                    call["input"]+call["draw"] == line["t"], "time base")
            stats.append(dict(input_to_state_us=call["state"], input_to_draw_us=call["draw"],
                              state_to_draw_us=line["t"]-line["state"]))
        comparison[key] = dict(sha256=sha, first=stats[0], repeat=stats[1])
    event_shader = digest(F/"events/project/motion/events/paper.gdshader")
    require(event_shader == "7623c4619b104e76bb4f1bf02d5a184537dd13f1e5642ec52a8be226bb104b83", "AI_07 source")
    require(event_shader not in [hashlib.sha256(b).hexdigest() for p,b in sealed().items()
                                 if p.endswith(".gdshader")], "shader source identity")
    return comparison


def collect():
    audited, modules = identity()
    inputs, records, reports = verified_ui(V, UI_SUMMARY, UI_INPUTS)
    require(hashlib.sha256(sealed()["motion/title.gd"]).hexdigest() == inputs["runtime"]["motion/title.gd"], "title")
    require(not records["cold"]["title_changes"], "cold default")
    early, dom = records["early"], records["domain-empty"]
    p = snapshot(early, "early_ready")
    require(p["title"]["pending"] and p["title"]["paused"] and not p["resources"]["decoded"]
            and not p["painting"] and p["bridge"]["title_id"] == "tl2_bg1", "early")
    require(len(early["title_changes"]) == 1, "early changes")
    points = [first(early,"early_ready_leave","boot","first_enter"),
              first(dom,"clear_leave","cleared_active","return_to_mine_enter")]
    removed, repeat = retired(dom)
    return dict(title_and_peers=modules,
                provenance=dict(ui_summary=UI_SUMMARY, ui_inputs=UI_INPUTS, package=inputs["package"],
                                ui_reports=reports, independent=INDEPENDENT),
                title_id="tl2_bg1", rate=12, early=points[0], domain_empty=points[1], repeat=repeat,
                old_layer=removed, prior_doubles=audited["extra_interleavings"], event_control=control())


if __name__ == "__main__":
    print(json.dumps(collect(), ensure_ascii=False, indent=2))
