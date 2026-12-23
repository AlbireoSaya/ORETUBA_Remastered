"""Create a portable record of the profile only, with optional captured proof."""
from argparse import ArgumentParser
from collections import Counter
import platform
import PIL
from build import *

def main():
    ap=ArgumentParser()
    ap.add_argument("captures",nargs="+")
    args=ap.parse_args()
    sha=digest(OUT)
    data=load(OUT)
    current=TEMP/(sha+".json")
    audit=TEMP/(sha+".audit-v2.json")
    body=TEMP/(sha+".evidence.json")
    capture=TEMP/(sha+"."+"-".join(args.captures)+".capture.json")
    assert sha==digest(current)
    a=load(audit)["summary"]
    b=load(body)["stats"]
    c=load(capture)["summary"]
    assert sha==a["sha256"]==b["sha256"]==c["table"]
    assert b["special"]==FINAL_SPECIAL_SHA
    assert b["signed"]==SIGNED
    assert sum(c["coverage"].values())==a["rows"]
    assert c["available"]==a["visible"]==b["items"]
    assert c["protected"]==len(HELD)
    assert c["muted_changes"]==0
    assert c["visible_above5"]==c["driven"]==c["available"]-len(c["unvoiced"])
    all_rows={r["id"]:r for r in ROWS.values()}
    voices=BASE/"voices/index.json"
    playback=set(load(voices))
    counts={}
    for r in all_rows.values():
        ident=r["id"];actor_id=r["character_id"]
        target=counts.setdefault(actor_id,dict(actor=r["actor"],records=0,
                voice=actor_id in playback,kinds=Counter(),source=Counter()))
        target["records"]+=1
        if ident not in data:
            target["source"]["covered"]+=1
            continue
        p=data[ident]
        target["kinds"][p["kind"]]+=1
        mode="native" if p["kind"]=="cavity" else "same_character" if p.get("donor") else "stroke"
        target["source"][mode]+=1
    reference=load(TEMP/(c["stages"][0]["speech"]+".json"))
    changes=[k for k in data if data[k]!=reference.get(k)]
    borrowed=[k for k in data if data[k].get("donor") in changes and k not in changes]
    required=[*changes,*borrowed]
    binding=load(capture)["items"]
    if len(c["stages"])>1:assert all(binding[k]["capture"]!=args.captures[0] for k in required)
    # A borrowed mouth can depend on a changed drawing's geometry. Compare
    # the exact original readback of all dependent states when the geometry
    # has remained unchanged. Do not count an unobserved state as a match.
    same=[k for k in borrowed if all(reference[data[k]["donor"]][f]==data[data[k]["donor"]][f]
             for f in ("x","upper","lower"))]
    stable=[]
    def states(name,wanted):
        stage=TEMP.parent/"release"/name
        out={}
        if not wanted:return out
        with (stage/"mouth.rgb").open("rb") as stream:
            for line in (stage/"mouth.jsonl").read_text("utf-8-sig").splitlines():
                row=json.loads(line)
                if row["id"] in wanted:
                    for key,state in row["states"].items():
                        stream.seek(state["offset"])
                        buf=stream.read(state["bytes"])
                        assert len(buf)==state["bytes"]
                        out[row["id"],key]=hashlib.sha256(buf).hexdigest()
        return out
    before=states(args.captures[0],same)
    after={}
    for name in args.captures[1:]:
        after.update(states(name,[k for k in same if binding[k]["capture"]==name]))
    assert before==after and len(before)==7*len(same)
    stable=[dict(variant=k,phase=phase,sha256=h) for (k,phase),h in sorted(before.items())]
    def hashes(files,base):
        return {str(f.relative_to(base).as_posix()):digest(f) for f in sorted(files)}
    tools=[*HERE.glob("*.py"),HERE/"inspection.tsv",HERE/"README.md"]
    inputs=[FIXTURE,BASE/"portraits/index.json",BASE/"catalog/index.json",voices,
        P/"catalog/portraits.jsonl",P/"catalog/portraits.extra.jsonl",
        P/"catalog/portraits.prelude.jsonl",checked_special(FINAL_SPECIAL)]
    samples=[TEMP/"pilot-compare.json",audit,body,capture,current]
    report=dict(work="WINGS-SPEECH-03",component="profile",
        inputs_relative_to_study=hashes(inputs,STUDY),
        scripts_relative_to_profile=hashes(tools,HERE),
        runtime_relative_to_speech=hashes([OUT,OUT.parent/"speech.gd",OUT.parent/"speech.gdshaderinc"],SP),
        temporary_relative_to_profile=hashes(samples,TEMP),
        python=platform.python_version(),numpy=np.__version__,pillow=PIL.__version__,
        table_bytes=OUT.stat().st_size,
        method=b["method_counts"],statistics=a,by_actor=counts,
        explicit_change=changes,additional_dependents=borrowed,stable_reads=stable,
        capture=c)
    file=TEMP/(sha+".manifest.json")
    put(file,json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False,sort_keys=True)+"\n")
    print(digest(file),len(changes),len(borrowed))
if __name__=="__main__":main()
