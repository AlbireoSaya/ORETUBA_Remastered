"""Keep a sealed main journey and the subsequent QA result separate, including failures."""
from pathlib import Path
import argparse
import regress
from regress import WORK, exact, leaf, read, sha, need, emit


def status(label):
    root=exact(WORK/leaf(label),WORK)
    job=exact(root/"poses",root)
    run=read(root/"run.json")
    receipt=read(job/"seat.json")
    terminal=receipt["terminal"]
    need(terminal["desktop_mode"]=="private" and terminal["desktop_name"].startswith("d77_private_") and
        all(terminal[x] for x in ("desktop_owned","desktop_closed","desktop_handle_closed","cleanup_ok")) and
        not any(terminal[x] for x in ("observer_errors","launch_error","timed_out")) and not receipt["faults"]
        and terminal["returncode"] in (0,19),"missing real seat or safety check")
    need(run["cases"]==["poses"] and run["mode"]=="live","case")
    expected=run["host_files"]
    need(all(sha(exact(root/"host"/f,root/"host"))==h for f,h in expected.items()),"host changed")
    need(expected["actors_qa.gd"]==run["actors_qa"] and expected["Wingless.pck"]==run["pck"],"signed QA")
    log=(job/"game.log").read_text("utf8",errors="replace")
    need(not any(token in log for token in ("ERROR:","SCRIPT ERROR","Parse Error")),"runtime log error")
    evidence={p.name:sha(exact(p,root)) for p in
              [root/"run.json",*(job/f for f in ("seed.json","seat.json","launch.json","game.log","result.json","actors-qa.json"))]}
    principal=read(job/"result.json")
    cards=regress.verify_case(principal,"poses","live",run["pck"])
    qa=read(job/"actors-qa.json")
    need(qa["prior"]==evidence["result.json"] and qa["script"]==run["actors_qa"] and qa["all_ages"],"wrong predecessor")
    tests=qa["test"]
    need(tests["ok"]==(terminal["returncode"]==0)==(not tests["errors"]),"secondary outcome")
    details={k:{n:c[n] for n in ("actor_count","motion_voice","live_nodes","pixels_changed","position","body","order","layers")}
              | {"cache":c["policy"]["cache_bytes"]} for k,c in cards.items()}
    turns=tests.get("turns",{})
    return dict(label=label,pck=run["pck"],version=run["version"],evidence=evidence,main_story=details,
                story_checks=principal["checks"],previous_hash_bound=True,after_home=run["actors_qa"],
                independent_post_story_ok=tests["ok"],post_story_faults=tests["errors"],
                native_templates=sum(v["instantiated"] for v in turns.get("classes",{}).values()),
                combined_success=terminal["returncode"]==0,exit_code=terminal["returncode"])


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    opts=cli.parse_args()
    data=status(opts.label)
    data["tool"]=sha(Path(__file__))
    path=WORK/(opts.label+"-separated.json")
    emit(path,data)
    need(read(path)==data,"readback")
    print(path.name,sha(path),data["combined_success"],data["post_story_faults"])


if __name__=="__main__":
    main()
