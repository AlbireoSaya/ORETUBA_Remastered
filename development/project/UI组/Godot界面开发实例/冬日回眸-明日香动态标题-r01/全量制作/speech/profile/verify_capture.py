"""Bind full and incremental stage captures to actual per-drawing Delta.

Usage: python -B verify_capture.py set05 set06
The earlier recording remains valid only for identical rows, dependencies and
speech code. Also handles a more recent standalone full capture.
"""
from argparse import ArgumentParser
from collections import Counter
from sources import *

PHASES={"art","end","mute","rest","weak","half","peak"}
def record(name):
    assert Path(name).name==name
    folder=TEMP.parent/"release"/name
    probe=load(folder/"probe.json")
    assert not probe["errors"]
    check=probe["details"]["visibility"]
    group=load(folder/"actual.json")["overlay"]["overlay"]
    assert group["motion/faces/speech.json"]==check["speech"]
    for script in ("speech.gd","speech.gdshaderinc"):
        assert group["motion/faces/"+script]==digest(OUT.parent/script)
    version=TEMP/(check["speech"]+".json")
    assert digest(version)==check["speech"]
    table=load(version)
    path=folder/"mouth.jsonl"
    assert digest(path)==check["index"]
    h=hashlib.sha256()
    with (folder/"mouth.rgb").open("rb") as f:
        while chunk:=f.read(2**20):h.update(chunk)
    assert h.hexdigest()==check["rgb"]
    lines=path.read_text("utf-8-sig").splitlines()
    rows={r["id"]:r for r in map(json.loads,lines)}
    assert len(rows)==len(lines)==check["count"] and not check["mute_different"]
    return folder,dict(name=name,count=len(rows),speech=check["speech"],
          rgb=check["rgb"],index=check["index"],probe=digest(folder/"probe.json")),table,rows

def compatible(k,table,final):
    if table.get(k)!=final.get(k):return False
    source=final.get(k,{}).get("donor")
    return not source or table[source]==final[source]

def main():
    ap=ArgumentParser()
    ap.add_argument("captures",nargs="+")
    ap.add_argument("--reference",help="Recheck an older physical test by its original table SHA256")
    args=ap.parse_args()
    sha=args.reference or digest(OUT)
    assert len(sha)==64 and all(c in "0123456789abcdef" for c in sha)
    source=TEMP/(sha+".json")
    assert digest(source)==sha
    final=load(source)
    inputs=[record(n) for n in args.captures]
    ids={r["id"] for r in ROWS.values()}
    assert set(final)==ids-{"portrait:"+k for k in HELD}
    assert all(set(c[3])<=ids for c in inputs)
    assert inputs[-1][1]["speech"]==sha
    voices=BASE/"voices/index.json"
    assert digest(voices)=="128573828c74deed05a93fb1fb6ab30afbda5e8f01d0947cfe176ed0f783519b"
    available=set(load(voices))
    missing={r["id"] for r in ROWS.values() if r["character_id"] not in available}
    assert missing=={"portrait:y0301"+suffix for suffix in ["",*"abcdefghi"]}
    chosen={}; reuse=Counter()
    for k in sorted(ids):
        for folder,meta,table,rows in reversed(inputs):
            if k in rows and compatible(k,table,final):
                chosen[k]=(folder,rows[k])
                reuse[folder.name]+=1
                break
    assert set(chosen)==ids,sorted(ids-set(chosen))
    results={}
    for folder,meta,table,rows in inputs:
        with (folder/"mouth.rgb").open("rb") as f:
            for k,r in rows.items():
                if chosen[k][0]!=folder:continue
                assert r["ready"] and set(r["states"])==PHASES
                assert r["available"]==(k in final)
                def pixels(phase):
                    state=r["states"][phase]
                    f.seek(state["offset"])
                    data=f.read(state["bytes"])
                    assert len(data)==r["roi"][2]*r["roi"][3]*3
                    return np.frombuffer(data,dtype=np.uint8).reshape(-1,3).astype(np.int16)
                end=pixels("end");rest=pixels("rest");peak=pixels("peak")
                assert np.array_equal(end,pixels("mute")),k
                delta=np.abs(peak-rest).max(axis=1)
                if k in final:
                    p=final[k]
                    source=k if p["kind"]=="cavity" else p.get("donor","")
                    for phase in PHASES-{"art"}:
                        face=r["states"][phase]["face"]
                        assert face["speech_source"]==source and face["speech_kind"]==p["kind"],(k,phase)
                    if k not in missing:
                        assert r["states"]["peak"]["voice"] and delta.max()>5,k
                if k in missing or k not in final:
                    for phase in PHASES-{"art"}:
                        state=r["states"][phase]
                        assert np.array_equal(end,pixels(phase)),(k,phase)
                        if k in missing:
                            assert not state["voice"] and state["mouth"]==0,k
                            assert state["face"]["speech"]==state["face"]["mouth"]==0,k
                results[k]=dict(capture=folder.name,pixels_gt5=int((delta>5).sum()),
                                max_channel_delta=int(delta.max()))
    counts=[d["pixels_gt5"] for k,d in results.items() if k in final and k not in missing]
    summary=dict(table=sha,stages=[c[1] for c in inputs],coverage=reuse,
            available=len(final),driven=len(counts),unvoiced=sorted(missing),protected=len(HELD),minimum_pixels_gt5=min(counts),
            visible_above5=sum(n>0 for n in counts),muted_changes=0)
    print(compact(summary))
    out=TEMP/(sha+"."+"-".join(args.captures)+".capture.json")
    put(out,compact(dict(summary=summary,items=results))+"\n")
if __name__=="__main__":main()
