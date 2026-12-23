"""Combined07. Run the real fast-read/control regression before the isolated signed post-title actor checks."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

import combined
import control
import guard
import isolate
import relay
import regress as base
from regress import HERE,WORK,I,F,sha,need,exact,read,emit,leaf

MEMBERS=("actors:r04:4c4ec7eddfdaf1be793efbb9273037925bb0d85e383a5972239ec8f6fa70b667",
         "bridge:r07:ff00346e56561c854fb51b4f2bdc6175fe4baf8b5d07f501471d65940acc1978",
         "performance:mix05:8402d880a28790a1e21e26e1322b6f139d6874e35b23d9093bfe549bdf866277")
PIN="c39acb8486995bc6969477357e16b7c8e2debc59c3e9d1d4f8cb5fddeeace649"
QA=F/"actors/tests/turns04.gd"


def source():
    raw=control.source()
    need(hashlib.sha256(raw).hexdigest()=="bb72b83f743359ead85867dd2fa254a394f845302332c12238b0c9987b26c0eb","control probe changed")
    text=raw.decode("utf8")
    for old,new in (('var extra:=OS.get_environment("STORY_ACTORS_QA")',f'var extra:="{PIN}"'),
                    ('scenario!="poses"','scenario!="duet"')):
        need(text.count(old)==1,"post-title guard")
        text=text.replace(old,new)
    return text.encode("utf8")


def evidence(job,body):
    extra=read(exact(job/"actors-qa.json",job))
    need(extra["prior"]==sha(job/"result.json") and extra["script"]==PIN and extra["all_ages"],"post-title predecessor")
    summary=control.verify(job,body)
    summary["after_title"]={"script":PIN,"prior":extra["prior"],"file":sha(job/"actors-qa.json"),
                "ok":extra["test"]["ok"],"errors":extra["test"]["errors"]}
    return summary


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("--scheduled",action="store_true")
    opts=cli.parse_args()
    opts.case,opts.version,opts.mode="duet","combined07","live"
    opts.sha="be9f60fb269b427598fa4ac31bfe1ee5ed1d4c4719efda06e89db839d94f81b2"
    opts.delta="d299a55273076f017717f99f7f901ab6b4c5fc6b10a3cca9f8cd3fba2f81d341"
    need(sha(exact(QA,F/"actors/tests"))==PIN,"post-title component")
    pack,side=combined.candidate(opts.version,opts.sha,opts.mode,opts.delta)
    need(set(MEMBERS).issubset(read(pack.parent/"delta.json")["modules"]),"signed components")
    checks=isolate.configure()
    checks["scene"]=relay.inputs(opts.case)
    generated=source()
    combined.parse_gd(generated)
    checks["trial"]={p.name:sha(exact(p)) for p in (Path(__file__),HERE/"control.py",HERE/"guard.py",HERE/"relay.py",
                                                   HERE/"isolate.py",HERE/"combined.py",relay.EXTRA,guard.PART,QA)}
    checks["trial"]["generated"]=hashlib.sha256(generated).hexdigest()
    if opts.label=="audit":
        print(checks["trial"])
        return
    prepare,actor=base.provision,base.ACTORS_QA
    try:
        base.ACTORS_QA=QA
        base.provision=lambda output,bundle,attachments:prepare(output,bundle,attachments,PIN)
        job,body=relay.launch(opts,generated,checks,pack,side)
    except RuntimeError:
        # The post-title test exits with 19 on a failed assertion. It cannot rewrite result.json.
        job=WORK/opts.label/opts.case
        if (job/"seat.json").is_file() and (job/"actors-qa.json").is_file():
            seat=read(job/"seat.json")
            terminal=seat["terminal"]
            if terminal["returncode"]==19 and terminal["cleanup_ok"] and not seat["faults"]:
                body=read(job/"result.json")
                if body["ok"] and body["pin"]==opts.sha and body["all_ages"] and body["cards"][-1]["tag"]=="home":
                    result=evidence(job,body)
                    need(not result["after_title"]["ok"],"nonzero without actor failure")
                    emit(job/"partial.json",{"status":"post-title failed","run":sha(job.parent/"run.json"),
                        "seat":sha(job/"seat.json"),"story":result})
        raise
    finally:
        base.provision,base.ACTORS_QA=prepare,actor
    result=evidence(job,body)
    need(result["after_title"]["ok"] and not result["after_title"]["errors"],"post-title failure")
    isolate.close(job,result)
    print("CONTROL",result["scope_checks"],result["after_title"]["ok"])


if __name__=="__main__":
    main()
