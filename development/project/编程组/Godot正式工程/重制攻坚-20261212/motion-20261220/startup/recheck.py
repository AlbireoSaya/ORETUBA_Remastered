"""Offline audit of original and candidate packs, timing coverage and page focus."""
import json
import re
import sys
from pathlib import Path
from diagnose import B, I, INDEX, PIN, overlay, sha
from order import checked_sources, PREP
from timeline import read_case, BASE

CHAINS = "6ff380f694558f65395fbe367cabad9e1a6066a69ce5e6ed0649c7c0437db54d"
DIAG = {
    "r01":"ae0da837d790d589b07b369e537cf432bab27c2dd858ff9965f0867958c24ae4",
    "r02":"bf92ccff38ce00214231972dbedd13b319c5fd996e72b1002416cb13103b8546",
    "r03":"54c8a00e4f70dbe798d05504cfae8b78ef6ff61cb194776b34beaa7a8da5ad58",
}
CHAIN_KEYS = (
    "formal/ot_approx_scene_catalog.gd",
    "formal/presentation_optional_inputs.gd",
    "formal/main_opening_stage_witness.gd",
    "formal/session_cue_catalog.gd",
)


def identities():
    catalog = (I / "performance/chains01.json").read_bytes()
    assert sha(catalog) == CHAINS
    rules = json.loads(catalog)
    assert set(rules) == set(CHAIN_KEYS)
    native = INDEX.read_bytes()
    assert sha(native) == PIN
    members = {m["path"]:m["sha256"] for m in map(json.loads, native.splitlines())}
    trace = {"r01":overlay(False), "r02":overlay(True), "r03":checked_sources()}
    for v, components in trace.items():
        folder = I / "startup" / v / "diagnostic"
        delta = json.loads((folder / "delta.json").read_bytes())
        assert delta["base"] == BASE and delta["diagnostic"] and not delta["publishable"]
        assert delta["pck"] == sha((folder / "Wingless.pck").read_bytes()) == DIAG[v]
        assert delta["overlay"] == {k:sha(b) for k,b in components.items()}
    assert trace["r01"].keys() == trace["r02"].keys() == trace["r03"].keys()
    assert [k for k,v in trace["r01"].items() if v!=trace["r02"][k]] == ["system/hub.gd"]
    assert [k for k,v in trace["r02"].items() if v!=trace["r03"][k]] == [PREP]
    checks = {}
    for key in CHAIN_KEYS:
        rule = rules[key]
        assert sha((B / key).read_bytes()) == members[key]
        assert not (set(rule["code"]) | {key}) & trace["r03"].keys()
        hashes = []
        for item in rule["code"]:
            assert item + ".remap" not in members and item + "c" not in members
            current = sha((B / item).read_bytes())
            assert current == members[item]
            hashes.append(current)
        identity = sha("\n".join(hashes).encode())
        assert rule["expected_raw"] == identity and identity in (B / key).read_text("utf-8")
        checks[key] = {"raw":identity,"items":len(hashes)}
    return checks


def evidence(tag):
    obj = read_case(tag)
    d = I / "metrics" / tag
    def load(stem):
        return json.loads((d / (stem+".json")).read_bytes())
    timing, seat, summary, launch = map(load, ("timing","seat","summary","launch"))
    case = obj["case"]
    version = {digest:v for v,digest in DIAG.items()}.get(launch["sha256"])
    if version is None:
        assert launch["sha256"] == BASE
        version = "original"
    else:
        assert launch["pack"].replace("\\","/") == f"startup/{version}/diagnostic/Wingless.pck"
    m = timing["marks"]
    assert m["menu_draw"] < m["first_line"]
    config = timing["config"]
    cpus = seat["affinity"][0]["effective"]
    assert not launch["low"] or len(cpus)==2
    env = {k:{x:v.get(x) for x in ("focused","window","fps_cap","vsync","driver","rendering_method")} for k,v in config.items()}
    result = {"version":version, "cpus":cpus, "env":env, "windows":seat["windows"], "summary":obj}
    if case in ("pair","page"):
        assert m["menu_draw"]<=m["full_menu"]<=m["continue_input"]<=m["first_line"]
        if "continue_admitted" in m:
            assert m["continue_admitted"]<=m["continue_input"]
        if case == "page":
            focus = [e[3] for e in timing["events"] if e[0]=="row_focus"]
            x, = [e[3] for e in timing["events"] if e[0]=="page_result"]
            assert x["focus"] and x["page"]==20 and x["bank"]==0 and x["key"] in ["slot-119","slot-120"]
            assert any(ev["key"]==x["key"] and ev["page"]==20 and ev["bank"]==0
                       and ev["row"]==1+ev["index"]%6 and ev["index"]+1==int(x["key"].split("-")[1])
                       for ev in focus)
            result.update(focus=focus,selected=x)
        if version != "original":
            workers = obj["workers_ms"]
            logs = obj["engine_ms"]
            assert len(workers)==5 and all(k in logs for k in ("open","opened","continue","focus","restore"))
            first = logs["continue"][0]
            last = logs["restore"][0]
            result["ranks_in_continue"] = sum(first<=t<=last for t in logs["rank_begin"])
            assert result["ranks_in_continue"] == (4 if version=="r01" else 3 if case=="page" else 2)
            result["worker_order"] = sorted(workers, key=lambda k:workers[k]["begin"])
            result["story_delay_ms"] = round(workers["story"]["begin"]-logs["dispatch"][0],3)
            result["dispatch_to_attach_ms"] = round(logs["attach"][0]-logs["dispatch"][0],3)
            result["join_to_install_ms"] = round(logs["install"][0]-logs["join"][0],3)
            result["group_wait_ms"] = round(logs["join"][0]-logs["staged"][0],3) if "staged" in logs else None
    if case=="opening":
        assert m["menu_draw"]<=m["start_input"]<=m["start_post"]<m["player_added"] and "title_work" not in m
        assert obj["first_line"]["ref"]=="s01_01a.sob/line-13"
        result["click_after_first_menu_ms"] = round((m["start_input"]-m["menu_draw"])/1000,3)
        result["first_click_to_draw_ms"] = obj["spans_ms"]["start_input-start_post"]
        if version != "original":
            assert not set(obj["workers_ms"]) & {"story","media_index"}
    return result


def compare(earlier,later):
    l, r = earlier["summary"], later["summary"]
    assert l["case"]==r["case"] and l["first_line"]==r["first_line"]
    assert l["launch"]["seed"]==r["launch"]["seed"] and earlier["cpus"] == later["cpus"]
    assert earlier.get("selected")==later.get("selected")
    changed = [k for k,v in l["launch"].items() if k!="sha256" and r["launch"].get(k) != v]
    env = earlier["env"]==later["env"]
    matched = not changed and env
    common = set(l["spans_ms"]) & set(r["spans_ms"])
    return {
        "order":[l["tag"],r["tag"]], "changed_conditions":changed, "same_render_config":env,
        "matched_except_pack":matched,
        "after_minus_before_ms":{k:round(r["spans_ms"][k]-l["spans_ms"][k],3) for k in common},
    }


if __name__=="__main__":
    if not __debug__ or not sys.dont_write_bytecode:
        raise SystemExit("Use python -B without -O")
    _, label, *specs = sys.argv
    assert re.fullmatch("[a-z0-9_-]+", label)
    result = {"chains":identities(),"packs":DIAG,"cases":{},"comparisons":[]}
    for spec in specs:
        tags = spec.split(",")
        assert len(tags) in (1,2)
        for tag in tags:
            if tag not in result["cases"]:
                result["cases"][tag] = evidence(tag)
        if len(tags)==2:
            result["comparisons"].append(compare(*(result["cases"][tag] for tag in tags)))
    data = (json.dumps(result,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
    if label != "dry":
        with (I / "startup" / (label+".json")).open("xb") as out:
            out.write(data)
    print(label,sha(data))
    for k,c in result["cases"].items():
        q = c["summary"]
        s = q["spans_ms"]
        print(k,q["process_ms"]["menu_draw"],q["process_ms"].get("full_menu"),q["process_ms"].get("first_line"),
              s.get("dispatch-join"),s.get("continue-restore"),s.get("input-first_line"),c.get("ranks_in_continue"))
