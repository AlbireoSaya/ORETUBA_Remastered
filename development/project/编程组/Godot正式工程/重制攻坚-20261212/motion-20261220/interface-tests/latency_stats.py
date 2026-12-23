"""Read stable gallery timings in memory. No engine, file edits or run-time thresholds."""
from statistics import median

from matrix import ALL


def fixed(value, why):
    if not value:
        raise RuntimeError("gallery timing: "+str(why))


def series(raw):
    columns = raw["columns"]
    fixed(raw["timebase"]=="Time.get_ticks_usec" and len(set(columns))==len(columns), "clock or fields")
    fixed([r["id"] for r in raw["runs"]] == ALL+["auto"], "transition order")
    last_id=last_layer=""
    last_stamp=0
    summaries=[]
    for item in raw["runs"]:
        key=item["id"]
        rows=[dict(zip(columns,x,strict=True)) for x in item["rows"]]
        fixed(item["allowed"]==ALL and (item["previous"],item["previous_layer"])==(last_id,last_layer),
              (key,"old painting"))
        fixed(rows[0]["us"]>last_stamp and rows[0]["phase"]=="armed" and all(
            a["us"]<=b["us"] and a["post_count"]<=b["post_count"] for a,b in zip(rows,rows[1:])), (key,"order"))
        last_stamp=rows[-1]["us"]
        fixed(all(not x["busy"] and x["selection"] in ALL+["auto"] and x["visible_id"] in ALL+[""]
                  for x in rows), (key,"scope"))
        def one(phase):
            matches=[x for x in rows if x["phase"]==phase]
            fixed(len(matches)==1, (key,phase))
            return matches[0]["us"]
        edges=("pick_down","pick_up","leave_down","leave_up")
        for edge in edges:
            fixed(one(edge)<=item[edge+"_send_us"]<=item[edge+"_return_us"], (key,edge))
        picked=one("picked")
        hidden=one("hidden")
        fixed(item["pick_down_send_us"]<=picked<=hidden and
              item["pick_up_send_us"]<item["leave_down_send_us"]<=hidden, (key,"input"))
        for stage in ("pre","process","post"):
            fixed(any(x["phase"]==stage for x in rows), (key,stage))
        posts=[x for x in rows if x["phase"]=="post"]
        fixed(all(a["post_count"]+1==b["post_count"] for a,b in zip(posts,posts[1:])), (key,"gaps"))
        after=[x for x in posts if x["us"]>=hidden]
        fixed(len(after)>=4 and all(not x["previous_visible"] for x in after), (key,"stale painting"))
        target="" if key=="auto" else key
        def ready(x):
            return (x["menu"] and not x["settings"] and x["selection"]==key and x["visible_id"]==target
                    and (x["visible"] if target else x["base"] and not x["visible"]))
        visible=[j for j,x in enumerate(after) if ready(x)]
        tail={"asu20":1.30,"kob28a":1.05,"hiy09":2.70}.get(key,0)
        count=1+item["additional_posts"]
        fixed(count>=4 and (tail>0 or count==4) and item["tail_seconds"]==tail and
              visible==list(range(len(after)-count,len(after))), (key,"post-draw frames"))
        first=after[-count]
        fixed(first["us"]==item["first_post_us"], (key,"first frame"))
        fixed(all(x["base"] and not x["visible"] for x in after[:-count]), (key,"preparation fallback"))
        for row in after[-count:]:
            fixed(not row["paused"] and not row["bridge_paused"] and not row["unfocused"] and
                  row["scope"]=="title" and row["shown"]==row["title_id"]==row["requested"]==target and
                  row["layer"]==first["layer"] and row["ticket"]==-1, (key,"visible state"))
            if target:
                fixed(row["primed"] and row["step"]>0 and row["layer"] and row["layer"]!=last_layer,
                      (key,"not primed or retained prior painting"))
            else:
                fixed(not row["layer"], (key,"new default should be static"))
        final=after[-1]
        if tail:
            fixed(final["clock"]>=tail and all(a["clock"]<=b["clock"] for a,b in zip(after[-count:],after[-count+1:])),
                  (key,"late animation window"))
        fixed(not final["previous_alive"] and not final["worker"] and not final["pending"] and not final["held"],
              (key,"not retired"))
        draw=first["us"]
        def find(fn):
            return next((x["us"] for x in rows if x["us"]>=picked and fn(x)),None)
        ticket=find(lambda x:x["ticket"]>=0 and x["requested"]==target)
        layer=find(lambda x:x["layer"] and x["layer"]==first["layer"])
        prime=find(lambda x:x["priming"] and x["layer"]==first["layer"])
        retired=find(lambda x:not x["previous_alive"]) if last_layer else None
        if target:
            fixed(None not in (ticket,layer,prime) and ticket<=layer<=prime<=draw, (key,"missing production phase"))
        else:
            fixed(ticket is layer is prime is None, (key,"unexpected static preparation"))
        gaps=[b["us"]-a["us"] for a,b in zip(posts,posts[1:]) if b["us"]>=hidden and a["us"]<=draw]
        process_frames=[x["us"] for x in rows if x["phase"]=="process"]
        process_gaps=[b-a for a,b in zip(process_frames,process_frames[1:]) if b>=hidden and a<=draw]
        fixed(gaps and process_gaps,(key,"insufficient frame observations"))
        summaries.append({"id":key,"mode":first["mode"],"key_pick":item["pick_method"][0]=="key",
            "key_close":item["leave_method"][0]=="key","picked_us":picked,"hidden_us":hidden,
            "pick_release_us":item["pick_up_send_us"],"close_release_us":item["leave_up_send_us"],
            "old_retired_us":retired,"ticket_us":ticket,"mount_us":layer,"prime_us":prime,"draw_us":draw,
            "hidden_to_draw_ms":round((draw-hidden)/1000,3),
            "release_to_draw_ms":round((draw-item["leave_up_send_us"])/1000,3),
            "preparation_posts":len(after)-count,"max_draw_gap_ms":round(max(gaps)/1000,3),
            "max_process_gap_ms":round(max(process_gaps)/1000,3),
            "max_callback_us":max(x["callback_us"] for x in rows),
            "median_callback_us":median(x["callback_us"] for x in rows),
            "old_layer":last_layer,"new_layer":first["layer"],
            "input_ready_posts":sum(x["menu"] and not x["pressed"] for x in after[:-count]),
            "after_draw_us":[x["us"] for x in after[-count+1:][:3]],
            "final_clock":final["clock"],
            "post_commit_max_gap_ms":round(max(b["us"]-a["us"] for a,b in zip(after[-count:],after[-count+1:]))/1000,3)})
        last_id,last_layer=target,first["layer"]
    return summaries


if __name__=="__main__":
    import argparse
    import json
    from run import OUT,ident,read
    from audit import evidence
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    args=parser.parse_args()
    folder=OUT/ident(args.batch)/"gallery"
    summary=read(folder.parent/"summary.json")
    fixed(summary["intact"] and summary["cleanup"] and read(folder/"verification.json") in summary["cases"],
          "batch or cleanup")
    evidence(folder)
    print(json.dumps(series(read(folder/"result.json")["latency"]),ensure_ascii=False,indent=2))
