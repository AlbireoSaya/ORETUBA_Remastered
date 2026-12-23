"""Consume only explicit successful isolated takes. Emit newly ready common chapters."""
import argparse
import json
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from bridges import bridge_jobs
from catalog import DATA, HERE, ROOT, PIN, read, digest

BASE = ROOT / "临时/翼重制攻坚-20261212/J1"
# These counts include extra native source pages absent from the fallback program.
EXTRA_PAGES = {"common-042":2, "common-074":1, "common-085":1}
def unavailable(jobs):
    # Never queue a title-return job before the actual observer can complete it.
    observer = (HERE.parent / "story/recording.gd").read_text(encoding="utf8")
    holds = {}
    for key, job in jobs.items():
        if job.get("completion_return") and '"completion_return"' not in observer:
            holds[key] = "等待本版录制脚本支持小结返回标题"
        if job.get("required_line_steps") and not all(key in observer for key in (
                '"required_line_steps"', '"line_order_verified"', '"matched_line_counts"')):
            holds[key] = "等待本版录制脚本逐句核验正式补行"
    return holds


def require(ok, why):
    if not ok:
        raise ValueError(why)


def ref(node, step=None):
    source, scene = node.split(":", 1)
    return dict(source=source, scene=scene, **({"step":step} if step else {}))


def key(obj):
    return [obj["source"],obj["scene"],obj["step"]]



# The only three non-default inherited tails in the current 468-task plan.
# A log restore reopens an observation window, but does not reproduce a
# fresh whole-scene visit. Keep the original successful takes as witnesses.
FRESH_TAILS = {
    "common-017": ("common-015-seed-174", "common-016-alt-175"),
    "common-025": ("common-023", "common-024"),
    "common-026": ("common-023", "common-024", "common-025"),
}


def fresh_tails(jobs):
    from inherited_entry import allow_preroll
    for ident, (source, *witnesses) in FRESH_TAILS.items():
        job = jobs[ident]
        gate = witnesses[-1]
        require(job["predecessor"] == job["prerequisite"] == gate
                and job["entry"]["replay_confirmed_log_page"], "Stale inherited edge: "+ident)
        first = jobs[witnesses[0]]
        require(first["predecessor"] == source and first["entry"]["kind"] == "slot"
                and first["entry"]["expected_reference"] == key(jobs[source]["checkpoint_at"])
                and not first["entry"].get("replay_confirmed_log_page"), "Stale source: "+ident)
        chain = [source] + witnesses + [ident]
        for left, right in zip(chain, chain[1:]):
            prev, target = jobs[left], jobs[right]
            stop = prev["stop"]
            require(stop["kind"] == "before_scene" and [stop["source"],stop["scene"]] == target["capture_start"]
                    and not target.get("choices")
                    and not target.get("age_replacements")
                    and target["expected_scenes"] == [target["capture_start"]], "Not a linear pre-roll: "+ident)
        job.update(entry=dict(first["entry"]), predecessor=source, preroll_witness=gate)
        allow_preroll(job, sum(jobs[x]["min_dialogue"] for x in witnesses))


def witness_steps(ident, jobs, valid):
    source, *witnesses = FRESH_TAILS[ident]
    job = jobs[ident]
    require(job["preroll_witness"] == job["prerequisite"] == witnesses[-1]
            and job["predecessor"] == source, "Wrong fresh source: "+ident)
    expected = {}
    for left, right in zip([source]+witnesses, witnesses+[ident]):
        end = valid[left][1]["terminal"]["end_reference"]
        pair = jobs[right]["capture_start"]
        require([end["source"],end["scene"]] == pair and end.get("step")
                and not end["step"].startswith("g08:"), "Missing fresh entry: "+right)
        expected[":".join(pair)] = end["step"]
    start = ":".join(job["capture_start"])
    return {"expected_first_steps":{start:expected.pop(start)}, "expected_preroll_first_steps":expected}


def make_jobs(cat, *, supplemental=True):
    arcs, nodes = cat["common"], cat["nodes"]
    children = defaultdict(list)
    for i,a in enumerate(arcs):
        children[a["parent"]].append(i)
    table, done, first, aliases = {}, {}, {}, {}
    for i, a in enumerate(arcs):
        if i < 2:
            job = read(HERE / "jobs" / ("opening.json" if not i else "common-002.json"))
            table[i] = job
            continue
        node, target = a["node"], a["to"]
        meta = nodes[node]
        chapter = meta["id"]
        menu = a["menu"]
        cross = bool(menu and menu.startswith("OTR:"))
        # At an ordinary scene-end choice both forks resume the SAME final line.
        # The alternate chapter includes the real selection and original button.
        if menu and not cross:
            branch_base = first.setdefault(a["state"], i)
            if i != branch_base and children[i] and target and nodes[target]["route"]=="common":
                aliases[i] = branch_base
                continue
        parent = a["parent"]
        seed = aliases.get(parent, parent)
        if not table[seed].get("checkpoint_at"):
            # Two all-ages intermissions have no legal line to save on.
            seed = aliases.get(arcs[parent]["parent"],arcs[parent]["parent"])
        prev = table[seed]
        check = prev["checkpoint_at"]
        incoming = arcs[seed]
        restore = key(check)
        stop = dict(kind="before_scene",**ref(target)) if target else {"kind":"title"}
        count = meta["static_safe_lines"] + EXTRA_PAGES.get(chapter,0)
        last = meta["last"]
        if chapter in ("common-221","common-224"):
            # controls_ot.PRE_MENU_GATES: one of two mutually exclusive last lines.
            require(not menu,"Unexpected non-ordinary terminal choice")
            count -= 1
            last = "line-534" if chapter=="common-221" else "line-694"
        if cross and a["row"]==1:
            # OT host offers a choice and switches directly to a separate R chapter.
            count, last = 102, meta["before_otr_choice"]
        signature = (node, target, menu, a["row"])
        duplicate = signature in done and chapter!='common-011'
        variant = any(s[0]==node for s in done)
        ident = chapter
        title = meta["title"]
        if duplicate or variant:
            ident += f"-{'seed' if duplicate else 'alt'}-{i:03d}"
            if duplicate:
                title += "（同出口前置，待比对）"
            elif menu:
                title += f"（选项{a['row']+1}）"
            else:
                title += f"（前史分支{i}）"
        done.setdefault(signature,ident)
        segments = [] if duplicate else [dict(id=ident, title=title, kind="story", scene_key=node, capture_mbps=4)]
        cap = 1100000000 + count * 17000000
        seconds = min(10800, 420 + count*21)
        job = dict(id=ident,job_id=ident,scope="common",title=title,priority=(10000 if duplicate else 0)+i,
                   release_pck_sha256=PIN, max_bytes=cap,scratch_cap_bytes=cap,
                   max_raster_seconds=seconds,max_wall_seconds=seconds*12+300,
                   predecessor=prev["id"], prerequisite=table[aliases.get(parent,parent)]["id"],
                   entry=dict(kind="slot",key="latest_quick",expected_reference=restore,
                              replay_confirmed_log_page=chapter=="common-003"),
                   capture_start=node.split(":",1),expected_scenes=[node.split(":",1)],stop=stop,
                   required_completed_lines={node:count},min_dialogue=count,
                   required_last_lines={node:last} if last else {},output_segments=segments,
                   delivers=[s["id"] for s in segments],route_arc=i,route_state=a["state"])
        if not target:
            job["completion_return"]=True
        if chapter=="common-011":
            job["review_required"]=["入场眼幕、背景与小鸠表情、末段转场，核两条前驱"]
        if duplicate:
            job["compare_with"] = done[signature]
        if last and children[i]:
            job["checkpoint_at"] = ref(node,last)
        if cross:
            job["inline_scenes"] = {node:["OTR:s03c_01d.tob"]}
        choices = {}
        for edge in (arcs[parent],a):
            if edge["menu"]:
                host, step = edge["menu"].rsplit("@",1)
                if edge is not a and host.startswith("OTR:"):
                    continue  # This in-scene choice precedes its checkpoint.
                choices[step] = dict(**ref(host),row=edge["row"],option_id=f"row-{edge['row']}")
                if edge is not a and parent in aliases:
                    job["lead_choice"] = step
        if choices:
            job["choices"] = choices
        panels = {}
        for n in dict.fromkeys((incoming["node"],arcs[parent]["node"],node)):
            m = nodes[n]
            if m["replacements"] and (n==node or m["id"] in ("common-032","common-149","common-164")):
                panels[n] = m["replacements"]
        if panels:
            job["age_replacements"] = panels
        table[i] = job
    jobs = {v["id"]:v for v in table.values()}
    require(len(jobs)==len(table),"Duplicate task ID")
    for k,v in bridge_jobs(cat).items():
        require(k not in jobs,"Duplicate bridge ID")
        jobs[k]=v
    if supplemental:
        from supplement import install
        install(jobs, cat)
        from line_plan import amend
        amend(jobs, cat)
        from inherited_entry import amend_tails
        amend_tails(jobs, cat)
        fresh_tails(jobs)
    return jobs


def load_take(path, jobs, cat):
    require(path.is_absolute() and path.resolve()==path and path.is_relative_to(BASE),"Unexpected take path")
    receipt = read(path / "receipt.json")
    ident = receipt["job_id"]
    job = jobs[ident]
    require(receipt["status"]=="recorded_review_pending" and receipt["closed"] is True, "Not closed")
    require(receipt["package"]["Wingless.pck"]==PIN and receipt["package"]["Wingless.exe"]==
            "d34d36f3be1a6c49c56525ae86469b92e4f417ddf0b43cf00dd80c385c4b0562","Release mismatch")
    for filename in ("age-rating-r01.json","流程图/route-atlas-r01.json","执行稿/r07/manifest.json",
                     "chapter-entry/chapter-entry-r01.bin","影片合同-r01.json"):
        require(receipt["release_assets"][filename]==cat["inputs"][filename],"Formal data mismatch")
    actual = read(path / "job.json")
    source = read(path / "assignment.json")
    for field in set(source) | set(actual):
        if field not in {"max_wall_seconds","max_bytes"}:
            require(source.get(field)==actual.get(field),"Assignment drift: "+field)
    terminal = receipt["terminal"]
    require(receipt["terminal_sha256"]==digest(path/"terminal.json") and terminal==read(path/"terminal.json"),
            "Terminal drift")
    require(terminal["code"]==0 and terminal["all_ages"] is True and terminal["scenes"]==job["expected_scenes"],
            "Scene or age mismatch")
    for field in ("id","job_id","release_pck_sha256","stop","expected_scenes","delivers","checkpoint_at",
                  "route_arc","choices","capture_start","required_completed_lines","age_replacements",
                  "required_line_steps","required_completed_lines","min_dialogue",
                  "completion_return","lead_choice","required_last_lines","required_movie","required_poem_cues",
                  "predecessor","prerequisite","inline_scenes","output_segments"):
        require(actual.get(field)==job.get(field),"Different task field: "+field)
    entry = dict(actual["entry"])
    seeds = entry.pop("seed_files",None)
    require(entry==job["entry"],"Changed entry")
    if job.get("checkpoint_at"):
        require(terminal["checkpoint_written"] and terminal["checkpoint_key"] and receipt["checkpoint_files"],
                "No checkpoint")
    if job["stop"]["kind"]=="before_scene":
        end = terminal["end_reference"]
        require([end["source"],end["scene"]]==[job["stop"]["source"],job["stop"]["scene"]],"Wrong boundary")
    if job.get("required_line_steps"):
        from line_plan import check_tail
        counts = {key:len(sequence) for key,sequence in job["required_line_steps"].items()}
        require(terminal.get("line_order_verified") is True and terminal.get("matched_line_counts") == counts,
                "Missing or incomplete ordered source-line verification")
        check_tail(path, job, receipt)
    return ident,(path,receipt,seeds)


class BrokenSeed(ValueError):
    """A named checkpoint of an otherwise closed parent is missing or changed."""


def seed_files(take):
    path, r, _ = take
    # Metadata errors require investigation. Never auto-retake a long chapter
    # merely because its receipt was malformed.
    for item in r["checkpoint_files"]:
        f = Path(item["path"])
        relative=Path(item["relative"])
        require(f.is_absolute() and f.resolve()==f and f.is_relative_to(path/"roaming")
                and not relative.is_absolute() and ".." not in relative.parts
                and f.as_posix().endswith("/"+relative.as_posix()),"Bad seed path")
        require(re.fullmatch(r"[0-9a-f]{64}", item["sha256"]), "Bad seed digest field")
    for item in r["checkpoint_files"]:
        f = Path(item["path"])
        try:
            actual=digest(f)
        except (FileNotFoundError,NotADirectoryError,IsADirectoryError) as exc:
            raise BrokenSeed("Missing seed") from exc
        if actual!=item["sha256"]:
            raise BrokenSeed("Bad seed")
    return r["checkpoint_files"]


def frontier(jobs, takes, retry_sources=None):
    if retry_sources is None:
        retry_sources={}
    else:
        retry_sources.clear()
    # The graph is topologically ordered. A take cannot become a valid predecessor
    # unless it used the exact checkpoint supplied by the corresponding parent.
    valid, waiting, ready, failed = {}, {}, [], {}
    for ident,job in jobs.items():
        parent = job.get("predecessor")
        gate = job.get("prerequisite")
        missing = next((x for x in (parent,gate) if x and x not in valid),None)
        if missing:
            waiting[ident]=missing
            continue
        if ident in takes:
            if parent and takes[ident][2]!=valid[parent][1]["checkpoint_files"]:
                failed[ident]="取件档源与本轮前驱不符"
                retry_sources[ident]=ident  # stale child, not a broken parent
                continue
            if ident in FRESH_TAILS and job.get("preroll_witness"):
                try:
                    expected = witness_steps(ident,jobs,valid)
                    folder = takes[ident][0]
                    # load_take always supplies a Path. Offline graph tests use no filesystem.
                    if folder is not None:
                        actual = read(folder/"assignment.json")
                        require(actual.get("preroll_witness") == gate
                                and all(actual.get(k)==v for k,v in expected.items()),"Wrong inherited witnesses")
                except (OSError,ValueError,KeyError,TypeError,RuntimeError) as e:
                    failed[ident]=str(e)
                    continue
            valid[ident]=takes[ident]
            continue
        if parent:
            try:
                files = seed_files(valid[parent])
                job = {**job,"entry":{**job["entry"],"seed_files":files}}
                end = valid[parent][1]["terminal"]["end_reference"]
                if ident in FRESH_TAILS and job.get("preroll_witness"):
                    job.update(witness_steps(ident,jobs,valid))
                elif job.get("preroll_witness"):
                    require(job["preroll_witness"] == gate, "Changed pre-roll witness")
                    require([end["source"],end["scene"]] == jobs[gate]["capture_start"] and end.get("step"),
                            "Missing real pre-roll entry")
                    job["expected_preroll_first_steps"]={":".join(jobs[gate]["capture_start"]):end["step"]}
                    end = valid[gate][1]["terminal"]["end_reference"]
                if [end["source"],end["scene"]]==job["capture_start"] and end.get("step"):
                    job["expected_first_steps"]={":".join(job["capture_start"]):end["step"]}
            except BrokenSeed as e:
                failed[ident]=str(e)
                retry_sources[ident]=parent
                continue
            except (OSError,ValueError,KeyError,TypeError,RuntimeError) as e:
                failed[ident]=str(e)
                continue
        ready.append(job)
    return ready, waiting, valid, failed


def output(out, obj, name=None):
    content = (json.dumps(obj,ensure_ascii=False,indent=2)+"\n").encode()
    path = out / (name or (sha256(content).hexdigest()+".json"))
    if name:
        temp = out / (str(uuid4())+".tmp")
        temp.write_bytes(content)
        temp.replace(path)
    elif not path.exists():
        with path.open("xb") as stream:
            stream.write(content)
    require(path.read_bytes()==content,"Changed output "+str(path))
    return path.name


def plan(inputs, out, *, supplemental=True):
    require(out.resolve()==out and out.is_relative_to(BASE) and out!=BASE,"Output not in J1")
    out.mkdir(exist_ok=True,parents=True)
    cat=read(HERE/"catalog.json")
    require(cat["release_pck_sha256"]==PIN and all(digest(DATA/k)==v for k,v in cat["inputs"].items()),
            "Catalog or release drift")
    jobs=make_jobs(cat, supplemental=supplemental)
    takes, rejected = {}, {}
    for f in inputs:
        try:
            ident,info=load_take(Path(f),jobs,cat)
            require(ident not in takes,"Duplicate successful job")
            takes[ident]=info
        except (KeyError,OSError,ValueError,TypeError) as e:
            rejected[str(f)]="回执不可用 "+str(e)
    retry_sources={}
    ready,waiting,valid,failed=frontier(jobs,takes,retry_sources)
    holds=unavailable(jobs)
    paths=[output(out, job) for job in ready if job["id"] not in holds]
    pending={**holds,**rejected,**failed}
    index=dict(jobs=paths,blocked=pending,unavailable=holds,runtime_errors={**rejected,**failed},
               retry_sources=retry_sources,
               waiting=waiting,complete=not pending and len(valid)==len(jobs),
               normal_root_complete=all(k in valid for k,v in jobs.items() if "natural_lead" not in v),received=len(valid),total=len(jobs))
    output(out,index,"index.json")
    return index


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--takes",required=True,type=Path)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    paths=read(args.takes)
    require(isinstance(paths,list) and all(isinstance(p,str) for p in paths),"Expected JSON path array")
    result=plan(paths,args.out.absolute())
    print(result["received"],len(result["jobs"]),len(result["waiting"]),len(result["blocked"]))


if __name__=="__main__":
    main()

