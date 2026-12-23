"""Offline route, frontier and malformed input checks. No game or save creation."""
from collections import Counter
from unittest.mock import patch
from pathlib import Path

from catalog import HERE, read
from supply import make_jobs, frontier, BASE, plan, load_take
import supply


def check_bridges(cat):
    from bridges import bridge_jobs
    from catalog import FLOW, digest, DATA
    bank = read(HERE/"bank-evidence.json")
    assert bank["package"] == cat["release_pck_sha256"]
    assert bank["chapter_bank"] == digest(DATA/"chapter-entry/chapter-entry-r01.bin")
    graph=read(FLOW/"route-atlas-r01.json")["main_reachability"]
    names, states, menus=graph["chapters"],graph["states"],graph["menus"]
    def node(i):
        return names[states[i][0]]
    def advance(indices,j):
        for i in indices:
            for target,m,row in states[i][2]:
                if m<0 or j["choices"][menus[m].rsplit("@",1)[1]]["row"]==row:
                    yield target
    cursors={}
    for ident,j in bridge_jobs(cat).items():
        if j["entry"]["kind"]=="chapter":
            origin=j["entry"]["chapter_id"]
            proof=bank["entries"][origin]
            assert cat["nodes"][origin]["age"]=="normal"
            current={cat["root_states"][proof["root"]]}
            q=list(current)
            for i in q:
                for target,_,_ in states[i][2]:
                    if target not in current:
                        q.append(target)
                        current.add(target)
            current={i for i in current if node(i)==origin}
        else:
            current=cursors[j["predecessor"]]
        for pair in j["expected_scenes"]:
            current={t for t in advance(current,j) if node(t)==":".join(pair)}
        cursors[ident]=current
        stop=j["stop"]
        if stop["kind"]=="before_scene":
            assert any(node(t)==stop["source"]+":"+stop["scene"] for t in advance(current,j)),ident
        else:
            assert any(not states[i][2] for i in current),ident


def check():
    cat=read(HERE/"catalog.json")
    nodes=cat["nodes"]
    assert Counter(m["age"] for m in nodes.values())==dict(excluded=19,partial=21,replacement_only=3,normal=656)
    assert len(nodes)==699 and len(cat["media"])==15 and len(cat["branches"])==56
    assert len([n for n in nodes.values() if n["route"]=="common"])==234
    assert len([s for s in list(nodes.values())+cat["media"] if s["capture_mbps"]==6])==16
    check_bridges(cat)
    jobs=make_jobs(cat)
    first=frontier(jobs,{})
    assert [j["id"] for j in first[0]]==["opening","common-002"]
    assert jobs["common-010"]["age_replacements"]["OT:s01_02f2.sob"][0]["first_safe_line"]=="line-315"
    assert jobs["common-010"]["min_dialogue"]==67 and jobs["common-032"]["min_dialogue"]==72
    assert jobs["common-149"]["min_dialogue"]==jobs["common-164"]["min_dialogue"]==0
    assert jobs["common-003"]["entry"]["expected_reference"]==["OT","s01_01a.sob","line-115"]
    assert jobs["common-003"]["entry"]["replay_confirmed_log_page"]
    assert jobs["common-006"]["predecessor"]==jobs["common-007"]["predecessor"]=="common-005"
    assert jobs["common-006"]["choices"]["native-choice-15612"]["option_id"]=="row-0"
    assert jobs["common-007"]["choices"]["native-choice-15612"]["option_id"]=="row-1"
    outputs=set()
    covers=set()
    for name,j in jobs.items():
        assert j["max_bytes"]==j["scratch_cap_bytes"] and j["max_raster_seconds"]<=10800
        assert not outputs.intersection(j["delivers"])
        outputs.update(j["delivers"])
        assert j["delivers"]==[s["id"] for s in j["output_segments"]]
        if name=="opening":
            assert j["required_poem_cues"]==40 and j["required_movie"]==Path(cat["media"][0]["path"]).name
        else:
            assert j["scope"]=="common"
            assert all(nodes[":".join(s)]["age"]!="excluded" for s in j["expected_scenes"])
        if j["delivers"]:
            covers.update(":".join(s) for s in j["expected_scenes"])
        if j.get("predecessor"):
            p=jobs[j["predecessor"]]["checkpoint_at"]
            assert j["entry"]["expected_reference"]==[p["source"],p["scene"],p["step"]]
    assert len({a["node"] for a in cat["common"]})==229
    assert covers=={n for n,v in nodes.items() if v["route"]=="common"}
    assert "media-ot-op2" in outputs
    assert jobs["common-221"]["required_last_lines"]=={"OT:s01_12b.sob":"line-534"}
    assert jobs["common-224"]["required_last_lines"]=={"OT:s01_13b.sob":"line-694"}
    planned={(c["source"]+":"+c["scene"]+"@"+step,c["row"])
        for j in jobs.values() for step,c in j.get("choices",{}).items()}
    expected={(m,r) for m,r,t in cat["branches"] if not m.startswith("OT:s02_10c.sob@")}
    visible={(c["source"]+":"+c["scene"]+"@"+step,c["row"])
             for j in jobs.values() if j["delivers"] for step,c in j.get("choices",{}).items()
             if step==j.get("lead_choice") or [c["source"],c["scene"]] in j["expected_scenes"]
             or any(c["source"]+":"+c["scene"] in v for v in j.get("inline_scenes",{}).values())}
    assert len(planned)==53 and planned==expected==visible
    for j in jobs.values():
        if j["entry"]["kind"]=="chapter":
            assert nodes[j["entry"]["chapter_id"]]["age"]=="normal"
            assert j["entry"]["chapter_id"]!=":".join(j["capture_start"])
        if j["stop"]["kind"]=="title":
            assert j["completion_return"]
    # Simulate opaque references in memory only. Full dependency/branch traversal.
    accepted={}
    with patch.object(supply,"seed_files",lambda t:t[1]["checkpoint_files"]):
        for depth in range(len(jobs)+1):
            ready,waiting,valid,bad=frontier(jobs,accepted)
            assert not bad and len(valid)==len(accepted)
            if not ready:
                break
            for job in ready:
                name=job["id"]
                stop=job["stop"]
                end=dict(stop,step="sentinel")
                accepted[name]=None,dict(terminal=dict(end_reference=end),checkpoint_files=[name]),job["entry"].get("seed_files")
        assert len(accepted)==len(jobs) and not waiting
        subset={k:v for k,v in accepted.items() if k!="common-006"}
        ready,waiting,valid,bad=frontier(jobs,subset)
        assert "common-007" in valid and "common-008" in waiting
        assert [m["id"] for m in ready]==["common-006"]
        broken=dict(accepted)
        broken["common-003"]=(*accepted["common-003"][:2],["unrelated"])
        assert "common-003" in frontier(jobs,broken)[3]
    try:
        load_take(HERE,jobs,cat)
    except ValueError:
        pass
    else:
        raise AssertionError("Accepted untrusted source")
    test=BASE/"routes-dev"/"dry"
    a=plan([],test)
    b=plan([],test)
    assert a==b
    assert [read(test/p) for p in a["jobs"]]==[read(HERE/p) for p in read(HERE/"index.json")["jobs"]]
    print(dict(nodes=len(nodes),chapters_covered=len(covers),jobs=len(jobs),outputs=len(outputs),
               pending_comparison=sum(not j["delivers"] for j in jobs.values()),rounds=depth))


if __name__=="__main__":
    check()

