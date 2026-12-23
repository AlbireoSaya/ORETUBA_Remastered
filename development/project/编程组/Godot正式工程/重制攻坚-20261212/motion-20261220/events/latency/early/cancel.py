"""Real cold trace followed by clearly marked service invalidation probes. C only."""
from pathlib import Path
import argparse
import hashlib
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
import profile_event as clock
from profile_event import base, exact, need, sha, track, combined, isolate, event, read

DELTA="311043f92ceaadc711b8ff1954bf31b8cbc5badd478ae9233c1ab416269037a9"
PCK="cb1be6d8ff8c758a6e9001967af18b36526e8e43c522a99f3d021b75089747b1"
FIXTURE=HERE/"cancel.gdpart"


def source():
    data=clock.source()
    anchor=b'"raster"):return\n\tawait home()'
    block=b'"raster"):return\n\tif not check(await _early_cancel(key),"lifecycle"):return\n\tawait home()'
    changed=clock.replace(data,anchor,block)
    changed=changed.replace(b'It never invokes a motion service or writes pixel/audio data.',
                            b'The final isolated phase exercises event lifecycle callbacks without media export.')
    return changed+b'\n'+FIXTURE.read_bytes()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("--scheduled",metavar="SHA")
    args=cli.parse_args()
    args.version,args.sha,args.mode="combined-eventbench02",PCK,"live"
    clock.DELTA=DELTA
    checks=clock.authorize()
    need(sha(exact(FIXTURE))=="1d840972bf0dc13fc5060dc9803716edf603e417091bb28d0993af95296f7fb5","lifecycle script drift")
    need(sha(exact(HERE/"project/motion/events.gd"))=="eb142a195989efee9f0a25243eb3164eefe2da9e7ae90345d85fde29cbde5332","C changed")
    need(sha(exact(HERE.parent/"profile_event.py"))=="a642877fecdbde2c5002f99fa4a603ceafa125e4c8b904be21fe2c9ebf38b767","host drift")
    content=source()
    combined.parse_gd(content)
    signature=hashlib.sha256(content).hexdigest()
    checks.update(generated=signature,trial="cold",extra={q.name:sha(exact(q)) for q in
        (FIXTURE,HERE.parent/"profile_event.py",Path(__file__).resolve())})
    base.candidate(args.version,args.sha,args.mode)
    print("AUDIT",signature,checks["extra"])
    if not args.scheduled:
        return
    need(args.scheduled==signature and args.label.startswith("cancel"),"unverified trial")
    def seed(job,env):
        event.seed(job,env,"event01")
        env["EVENT_LATENCY"]="cold"
    job,result=isolate.launch(args,"event",content,checks,seed,timeout=160)
    summary=event.inspect(job,result)
    trail=result["lifecycle"]
    need([x["label"] for x in trail]==["real-before","queued","seek","reset","latest-only","rebind","real-restore"],"incomplete lifecycle")
    need(all(x["all_ages"] for x in trail) and [x["arrivals"] for x in trail]==[0,0,0,0,1,2,2],"unexpected activation")
    need(trail[-1]["active"]==0 and not trail[-1]["has_layer"] and trail[-1]["step"]=="line-81","restore leak")
    summary.update(audio=track.summarize(result),lifecycle=trail,
                   scope="Native load and advance. Post-hold event-service cancellation simulation. Native restore at end.")
    isolate.close(job,summary)
    print("LIFECYCLE",[(r["label"],r["arrivals"],r["active"]) for r in trail])


if __name__=="__main__":
    main()
