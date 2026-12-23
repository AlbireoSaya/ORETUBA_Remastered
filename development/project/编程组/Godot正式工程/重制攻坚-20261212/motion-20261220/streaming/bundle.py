"""Check the same-observer A/B/control runs and the two original-source mixed examples."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import compare
import integrate as job
import report as r

PAIRS = {"stream05-pair":"r02","stream03-pair":"r03","stream04-pair":"r04"}
TARGET = "formal/ot_approx_transition_adapter.gd"
PROVEN = [("s01_10c.sob",8700,8748,8880,8968,9016,9148,200),
          ("s04_11b.sob",23988,24116,24296,24384,24472,24652,500)]


def check_timing():
    output = {}
    controls = set()
    brief = r.read(r.TMP/"comparison-r01.json")
    for label, binding in PAIRS.items():
        folder = r.I/"metrics"/label
        pack = r.TMP/binding/"diagnostic"
        files = ["timing.json","launch.json","verdict.json","host/metrics_observe.gd"]
        hashes = {key:r.sha(folder/key) for key in files}
        hashes["delta.json"] = r.sha(pack/"delta.json")
        control = r.read(folder/"launch.json")
        data = r.read(folder/"timing.json")
        delta = r.read(pack/"delta.json")
        verdict = r.read(folder/"verdict.json")
        assert r.sha(pack/"Wingless.pck") == control["sha256"] == delta["pck"]
        assert control["settings02"] == delta["base"] == r.BASE
        assert control["level"] == "trace" and control["case"] == "pair" and control["loops"] == 3
        assert delta["label"] == binding and delta["diagnostic"] and not delta["publishable"]
        assert control["probe"] == hashes["host/metrics_observe.gd"]
        controls.add(control["probe"])
        r.check_metadata(folder/"host/formal_data")
        assert data["ok"] and not data["failures"] and verdict["ok"] and not verdict["errors"] and not verdict["returncode"]
        assert len(data["calls"]) == 6 and [x["at"] for x in data["lines"]] == [r.START,r.END]*3 + [r.START]
        assert [x["op"] for x in data["runs"]] == ["ui_save","ui_load"]*3
        assert all(x["verified"] for x in data["runs"])
        rows = []
        for n, call in enumerate(data["calls"][::2]):
            assert call["from"] == r.START and call["to"] == r.END and call["actors"] == 2 and not call["changed"]
            assert data["calls"][2*n+1]["revealing"]
            trace = r.trace(data,call,n)
            a,b,c,d,e = trace["markers"]
            meters = trace["click"]
            key = "ot_approx_transition_adapter._prepare_page" if binding == "r02" else "transition._prepare_page"
            assert meters[key][0] == 2 and meters["submit.cross.submitted"][2] == 300
            assert meters["unified_picture_store._existing"][2] == meters["unified_picture_store._existing"][0] - (n==0)
            assert meters.get("unified_picture_store._image", [0])[0] == (2 if n == 0 else 0)
            assert trace["click"].get("session._load_target_scene",[0])[0] == 0
            assert not any(k.startswith("declined.") for k in meters)
            row = {"first_draw_us":call["draw"], "dispatch_us":call["dispatch"],
                   "prepare_both_us":meters[key][1], "stage_us":meters["stage.approx"][1],
                   "resolve_us":meters["approx.resolve"][1],"voice_us":meters["line.voice"][1],
                   "trace_markers":trace["markers"]}
            if binding == "r02":
                assert meters["ot_approx_transition_adapter._asset_image"][0] == 6
                row["control_source_pixels"] = meters["ot_approx_transition_adapter._asset_image"][2]
                row["old_page_us"] = meters["page.old"][1]
                row["new_page_us"] = meters["page.new"][1]
            else:
                assert meters["candidate.pure"][0] == 1
                assert meters["page.image" if binding=="r03" else "page.viewport"][0] == 2
                assert meters.get("transition._asset_image",[0])[0] == (4 if binding == "r03" else 0)
                confirmed = brief["cases"][label]["rows"][n]
                assert confirmed["click"] == meters and confirmed["draw_us"] == call["draw"]
                phases,diff = compare.phases(data["events"],a,d)
                assert phases == confirmed["cross"]["phase"] and phases[0]["age_ms_sum"] == 0
                assert all(t["n"] == 1 and t["status"] == ("old" if t["age_ms_sum"] < 150 else "new") for t in phases)
                assert {t["status"] for t in phases} == {"old","new"}
                row["elapsed_ms"] = [t["age_ms_sum"] for t in phases]
                if confirmed["cross"]["pass"]:
                    row["stop"] = "natural"
                    assert diff["phase.final"][2] == diff["publish.age"][2] >= 300
                else:
                    assert binding == "r04" and row["elapsed_ms"][-1] < 300
                    assert "phase.final" not in diff and "publish.age" not in diff
                    assert trace["restore"]["transition.reset"][0] >= 1
                    row["stop"] = "interrupted_by_test_load"
            rows.append(row)
        output[label] = {"PCK_version":binding,"pck":delta["pck"], "pins":hashes,"clicks":rows,
                         "median_draw_us":r.median(x["first_draw_us"]for x in rows)}
    assert len(controls)==1
    return output


def mixed():
    rows = r.read(r.TMP/"ot-ops-r01.json")
    roots = r.I/"metrics/base01-pair/host/formal_data"
    program = "presentation-ot-source-visual-program-v1.json"
    assert rows["sha256"][program] == r.sha(roots/program)
    programs = {sc["scene"]:sc["actions"] for sc in r.read(roots/program)["scenes"]}
    checks = []
    for scene,bg1,x,t1,bg2,y,t2,duration in PROVEN:
        entries = {z["origin_site"]["offset"]:z for z in programs[scene]}
        chain = set(entries[t2]["approx_chain"]) | {entries[t2]["id"]}
        ordered = [z for p,z in entries.items() if bg1<=p<=t2]
        assert all(z["id"] in chain and z["args"]["source_gate"]=={"flag":905,"equals":0} for z in ordered)
        assert all(entries[t]["operations"][-1]["args"]["spec"]["raw_stack"] == [0,4294967295,duration] for t in (t1,t2))
        assert all(entries[t]["origin_site"]["callee"]==108908 for t in (t1,t2))
        assert all(entries[p]["operations"][0]["method"]=="actor" and entries[p]["operations"][0]["args"]["slot"]==0 for p in (x,y))
        backgrounds = [entries[p]["operations"][0]["args"]["asset_key"] for p in (bg1,bg2)]
        assert len(set(backgrounds))==2
        m, = [q for q in rows["rows"] if q["scene"]==scene and q["site"]==t2 and q["slot"]==0]
        assert m["old"]["site"]==x and m["new"]["site"]==y and m["old"]["pose_id"]!=m["new"]["pose_id"]
        assert m["one_chain"] and m["shared_905_zero"] and m["category"]=="backdrop"
        checks.append({"scene":scene,"chain_pc":[q["origin_site"]["offset"] for q in ordered],
                       "actor":m["actor"],"old":m["old"],"new":m["new"],"backgrounds":backgrounds,"duration_ms":duration})
    return checks


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--save",action="store_true")
    opt = cli.parse_args()
    data = check_timing()
    examples = mixed()
    candidate = job.make()
    assert (r.HERE/"project"/TARGET).read_bytes() == candidate
    changes = r.read(r.I/"performance/chains01.json")
    assert all(TARGET not in row["code"] for row in changes.values())
    files = ["probe.py","trace_pages.py","candidates.py","compare.py","report.py","operation_audit.py","integrate.py","bundle.py","project/"+TARGET]
    pins = {f:r.sha(r.HERE/f) for f in files}
    reports = {f:r.sha(r.TMP/f) for f in ["report-r01.json","comparison-r01.json","ot-ops-r01.json"]}
    result = {"base":r.BASE,"cases":data,"evidence":reports,"files":pins,"mixed":examples,
              "anchors":{scope:r.sha(r.HERE.parent/scope) for scope in ["identity/seals/r01.json","bridge/seals/r03.json"]},
              "pose":r.sha(r.I/"actors/poses01/project/motion/actors/poses.gd")}
    path = r.TMP/"linked-r01.json"
    payload = (json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode("utf8")
    if opt.save:
        with path.open("xb")as f:
            f.write(payload)
    assert payload==path.read_bytes()
    print("linked-r01",r.sha(path))
    for key, value in data.items():
        print(key,value["median_draw_us"],[x.get("stop") for x in value["clicks"]])
    print("source",pins["project/"+TARGET])


if __name__=="__main__":
    main()
