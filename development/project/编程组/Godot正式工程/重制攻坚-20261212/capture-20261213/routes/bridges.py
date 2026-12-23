"""Plan common-only deliveries reached through the release's accessible chapter bookmarks."""
from pathlib import Path


def bridge_jobs(cat):
    by_id = {row["id"]: row for row in cat["nodes"].values()}

    def get(item):
        return by_id[f"common-{item:03d}" if isinstance(item,int) else item]

    def node(item):
        return get(item)["node"]

    def ref(item):
        source, scene = node(item).split(":",1)
        return dict(source=source,scene=scene)

    result = {}
    def chain(prefix, origin, groups, final, keep, priority):
        # Every new entry is a PREDECESSOR. Never publish a chapter directly from
        # a displayed-line bookmark, which would omit its first actions.
        assert get(origin)["age"]=="normal"
        previous = None
        for i, group in enumerate(groups):
            stop_at = groups[i+1][0] if i+1<len(groups) else final
            target = group[-1]
            ident = prefix + "-" + str(i+1)
            rows = [get(v) for v in group]
            previous_count = get(origin)["static_safe_lines"] if not i else 1
            counts = {r["node"]:r["static_safe_lines"] for r in rows}
            total = sum(counts.values())+previous_count
            assert total<535 and all(r["age"]!="excluded" for r in rows)
            seconds=min(10800, 540+total*19)
            cap=1500000000+total*17000000
            if previous:
                p=previous["checkpoint_at"]
                entry=dict(kind="slot",key="latest_quick",expected_reference=[p["source"],p["scene"],p["step"]])
            else:
                entry=dict(kind="chapter",chapter_id=node(origin))
            job=dict(scope="common",release_pck_sha256=cat["release_pck_sha256"],entry=entry,
                     capture_start=node(group[0]).split(":",1),
                     expected_scenes=[r["node"].split(":",1) for r in rows],
                     required_completed_lines=counts,min_dialogue=sum(counts.values()),
                     required_last_lines={r["node"]:r["last"] for r in rows if r["last"]},
                     stop=dict(kind="before_scene",**ref(stop_at)) if stop_at else dict(kind="title"),
                     priority=priority+i,max_bytes=cap,scratch_cap_bytes=cap,
                     max_raster_seconds=seconds,max_wall_seconds=12*seconds+300,
                     prerequisite=previous["id"] if previous else "common-002",
                     natural_lead=node(origin),comparison_pending=[node(v) for v in group if v not in keep])
            if not stop_at:
                job["completion_return"]=True
            if previous:
                job["predecessor"]=previous["id"]
            if i+1<len(groups):
                assert get(target)["last"]
                job["checkpoint_at"]=dict(**ref(target),step=get(target)["last"])
            panels={r["node"]:r["replacements"] for r in rows if r["replacements"]}
            if panels:
                job["age_replacements"]=panels
            for source,step,row in [(152,"native-choice-23036",0),(166,"native-choice-21940",int(168 in group))]:
                if source in group:
                    job.setdefault("choices",{})[step]=dict(**ref(source),row=row,option_id=f"row-{row}")
                    assert target!=source or len(groups)==i+1
            parts=[]
            for v in group:
                if v not in keep:
                    continue
                item=get(v)
                assert item["route"]=="common"
                suffix=keep[v]
                part=dict(id=item["id"]+("-"+suffix[0] if suffix else ""),title=item["title"]+(suffix[1] if suffix else ""),
                          kind="story",scene_key=node(v),capture_mbps=4)
                parts.append(part)
                if v==168:
                    film=next(m for m in cat["media"] if m["native_identity"]=="ot.op2")
                    job["required_movie"]=Path(film["path"]).name
                    split={"event":"movie_begin","fields":{"movie_id":job["required_movie"]}}
                    part["end"]=split
                    parts.append(dict(id=film["id"],title=film["title"],kind="op",capture_mbps=6,
                                      start=split,end=dict(event="boundary",reference=ref(stop_at))))
            job.update(id=ident,job_id=ident,output_segments=parts,delivers=[p["id"] for p in parts],
                       title=" + ".join(p["title"] for p in parts) if parts else f"{prefix} 前置 {i+1}")
            if not parts:
                job["priority"]+=5000
            result[ident]=previous=job

    # 154's released bookmark contains the three prior clearances and G801.
    # 166's own bookmark has no such clearance. Its second row is disabled.
    tail=[[156,157],[158,159],[160,161,162],[163,164,165]]
    chain("common-op2",154,[*tail,[166,168]],"kobato-001",
          {166:("op2","（通往小鸠）"),168:None},510)
    # Naru 50/51 have protected intervals. The last legally selectable
    # predecessor with the required G801=0 is Naru 49.
    chain("common-169-lead","naru-049",[[144],["naru-050","naru-051",147,148],[149,150,151],
          [152,153],*tail,[166,167,169]],"naru-052",
          {144:("naru","（凤鸣前史）"),167:("naru","（凤鸣前史）"),169:None},530)
    # 1100 and 0000 are distinct original latch contexts for the two closures.
    chain("common-215-234","naru-059",[[215,234]],None,{215:None,234:None},501)
    chain("common-233-return","asuka-006",[[233]],None,{233:None},500)
    # G798=1 opens a menu in these same two common scenes. Its alternative
    # final line replaces the ordinary last line. The personal successor begins
    # past the cut. Both choices consume the same source checkpoint.
    for scene,origin,first,menu,targets in [
            (221,"kyo-002",220,"native-choice-23796",["kyo-003","kyo-004"]),
            (224,"kyo-004",223,"native-choice-31744",["kyo-005","kyo-006"])]:
        prefix=f"common-{scene}-kyo"
        chain(prefix,origin,[[first],[scene]],targets[0],{scene:("kyo-1","（山科京选项1）")},550)
        base=result.pop(prefix+"-2")
        k=node(scene)
        for row,target in enumerate(targets):
            index=prefix+f"-choice-{row+1}"
            count=get(scene)["static_safe_lines"]-1
            part=dict(base["output_segments"][0],id=prefix+"-"+str(row+1),
                      title=get(scene)["title"]+f"（山科京选项{row+1}）")
            result[index]=dict(base,id=index,job_id=index,title=part["title"],
                stop=dict(kind="before_scene",**ref(target)),required_completed_lines={k:count},
                min_dialogue=count,choices={menu:dict(**ref(scene),row=row,option_id=f"row-{row}")},
                delivers=[part["id"]],output_segments=[part])
    return result

