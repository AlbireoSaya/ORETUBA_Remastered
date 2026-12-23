"""Independent checks in a shared real process. Each member starts from title and closes to an independently hashed receipt."""
from __future__ import annotations
import argparse
import hashlib
from pathlib import Path

import combined
import isolate
import regress as base
import r04
import rewind
import speaking
import vita
from regress import HERE,I,sha,need,exact,read,leaf

EXTRA=HERE/"bundle.gdpart"
KINDS={"talk":("bok","ban"),"restores":("vita","choices"),"journey":("branch","anchors","front")}
SOURCES={"talk":(speaking.EXTRA,),"restores":(vita.EXTRA,rewind.EXTRA),"journey":()}
CALL={
    "talk":'''	_spoken_path=[]
	_focus_frames=[]
	_native_utterances=[]
	await speaker_run()''',
    "restores":'''	if job=="vita":await run_vita()
	else:await choice_prelude()''',
    "journey":'''	match job:
		"branch":await branch()
		"anchors":await anchors()
		"front":await opening()''',
}


def source(group):
    raw=r04.source()
    need(sha(r04.PROBE)==hashlib.sha256(raw).hexdigest()=="5fc77ea3d2de9d4a31a16e1cf5931b6368a70a0b27f46b4416a7c6c2ebbf6c1d","r04 probe")
    text=raw.decode("utf8")
    anchor='\t\t"front":await opening()'
    need(text.count(anchor)==1,"driver")
    text=text.replace(anchor,anchor+f'\n\t\t"{group}":await run_bundle()')
    for path in (*SOURCES[group],EXTRA):
        addition=path.read_text("utf8")
        if path==speaking.EXTRA:
            key="var slot:String=game.Storage.slot_key(1)"
            need(addition.count(key)==1,"voice slot")
            addition=addition.replace(key,'var slot:String=game.Storage.slot_key(1 if scenario=="bok" else 2)')
        text+="\n"+addition
    text+="\nfunc _execute_part(job:String)->void:\n"+CALL[group]+"\n"
    need(text.count(".save_png(")==(1 if group=="talk" else 0),"image boundary")
    return text.encode("utf8")


def inspect(job,v,checks):
    expected=KINDS[v["case"]]
    need(sorted(v["frozen"])==sorted(expected),"lost receipt")
    result={}
    for key in expected:
        path=exact(job/(key+".json"),job)
        record=read(path)
        need(sha(path)==v["frozen"][key] and record["pin"]==v["pin"] and not record["errors"] and
             all(record["checks"].values()) and record["all_ages"] and record["profile"]=="cleared"
             and record["case"]==key and record["ok"] and record["cards"][-1]["tag"]=="home" and
             all(c["age_ok"] and not c["motion_audio"] for c in record["cards"]),"invalid member")
        if key in ("bok","ban"):
            summary=speaking.assess(key,job,record,checks["speakers"][key])
            summary["eyes_and_mouth_review"]="Automated signed identity and live mouth timing only."
        elif key=="vita":summary=vita.inspect(record)
        elif key=="choices":summary=rewind.assess("choices",record)
        else:
            cards=base.verify_case(record,key,"live",v["pin"])
            summary={"marks":{tag:c["position"] for tag,c in cards.items()},"checks":record["checks"]}
        result[key]={"sha256":v["frozen"][key],"analysis":summary}
    return result


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=leaf)
    cli.add_argument("case",choices=tuple(KINDS))
    cli.add_argument("version",type=leaf)
    cli.add_argument("sha")
    cli.add_argument("--delta",required=True)
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    a.mode="live"
    checks=isolate.configure()
    combined.authorize(a.delta)
    if a.case=="talk":checks["speakers"]={k:speaking.inputs(k) for k in KINDS["talk"]}
    if a.case=="restores":checks["otv"]=vita.inputs()
    content=source(a.case)
    combined.parse_gd(content)
    scripts=[Path(__file__),EXTRA,*SOURCES[a.case],*(HERE/(s+".py") for s in
             ("speaking","rewind","vita","r02","r04","isolate","combined","relay"))]
    checks["trial"]={p.name:sha(exact(p)) for p in scripts}
    checks["trial"]["generated"]=hashlib.sha256(content).hexdigest()
    base.candidate(a.version,a.sha,a.mode)
    if a.label=="audit":
        print(a.case,checks["trial"]["generated"],sha(Path(__file__)),sha(EXTRA))
        return
    job,r=isolate.launch(a,a.case,content,checks,timeout=365)
    report=inspect(job,r,checks)
    isolate.close(job,report)
    print("OBSERVED",list(report))


if __name__=="__main__":
    main()
