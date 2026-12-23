"""Run the exact phase01 observer in a fresh private-seat process on a pinned combined QA pack."""
import argparse
import hashlib
from pathlib import Path
import profile_event as clock
import read_trace
from profile_event import combined, isolate, event, track, read, sha, base, exact, need

BASE_SOURCE="11680128158ffec59121af2474e1cb8c3811fd008f5ea174e748389dd7b5489d"
PROFILE="a642877fecdbde2c5002f99fa4a603ceafa125e4c8b904be21fe2c9ebf38b767"
TRACE="43c8108137713570a3473fc4f19fb4dfc796353c7b303a58cd680f38a496c08c"
HERE=Path(__file__).resolve().parent


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("version",type=base.leaf)
    cli.add_argument("delta")
    cli.add_argument("sha")
    cli.add_argument("--scheduled",metavar="OBSERVER_SHA256")
    args=cli.parse_args()
    args.mode="live"
    need(args.label.startswith("phase") and args.version.startswith("combined"),"QA label required")
    core={HERE/"profile_event.py":PROFILE,HERE/"read_trace.py":TRACE}
    need(all(sha(exact(path))==pin for path,pin in core.items()),"changed harness")
    ref=exact(base.I/"release"/args.version/"delta.json",base.I/"release")
    need(sha(ref)==args.delta and read(ref)["pck"]==args.sha and read(ref)["diagnostic"],"QA delta required")
    clock.DELTA=args.delta
    checks=clock.authorize()
    body=clock.source()
    combined.parse_gd(body)
    need(hashlib.sha256(body).hexdigest()==BASE_SOURCE,"observer drift")
    checks.update(generated=BASE_SOURCE, attribution=sha(exact(Path(__file__).resolve())),trial="cold",
                  replay={k.name:v for k,v in core.items()})
    base.candidate(args.version,args.sha,args.mode)
    print("AUDIT",args.version,args.delta,args.sha,checks["attribution"],BASE_SOURCE)
    if not args.scheduled:
        return
    need(args.scheduled==BASE_SOURCE,"use the same observer")
    def seed(job,env):
        event.seed(job,env,"event01")
        env["EVENT_LATENCY"]="cold"
    job,r=isolate.launch(args,"event",body,checks,seed,timeout=160)
    summary=event.inspect(job,r)
    summary.update(audio=track.summarize(r),scope="Same phase01 observer. See read_trace.py for mesh.draw intervals.")
    isolate.close(job,summary)
    data=read_trace.timings(args.label)
    print("COLD",data["startup_to_89_engine_ms"],data["at81_to_text_ms"],data["phase_ms"],data["voice"])


if __name__=="__main__":
    main()
