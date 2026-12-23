"""Same measured one-press transition. Let the prior restored voice finish naturally before sampling."""
import argparse
import hashlib
from pathlib import Path
import run as original
from run import HERE,WORK,base,isolate,combined,clock,read,need,sha,exact,scan

SLOT="548dd1850e42f0a793d9a15a46a549b6caace680dd039855190dc3e28d5534f4"
BASELINE="6b07a955bcab59ee474eacf362bf1b091f7acf2a68499e9c987d694c1c4c573b"
RUNNER="c24f9e24c7204ef371cb34edb34bf3a5f0060c6b604c09bc696dcd82d4e73430"
OBSERVER="ad4f281c3d60bf07ca028ca90465474079573b9f24462d571008c55c6cbf64b1"
OLD="f6cf3e9711a314b1843ec269c956221e2447da929b1a0d5cf4bef9292922538f"
CARRY="res://media/f6/"+OLD+".ogg"
BASE_IMAGE="sha256:2bbc67ba5445f9163ce9b1697c128e918e1a565337d9fa3e0b5b0152a4378dc3"
WAIT=b'''	var prior:=voice_state()
	data.carry={"start":Time.get_ticks_usec(),"channel":prior,"sound":_audio()}
	if prior.get("playing",false):
		if not check(_audio().get("voice")=="@@OLD@@" and not prior.paused,"known-carry"):return
	var ended:=await wait_until(func()->bool:return not voice_state().get("playing",false) and game._message.visible_ratio>=1.,6000)
	data.carry.end=Time.get_ticks_usec()
	if not check(ended and _witness_line("line-211") and game._overlay==null,"natural-end"):return
'''.replace(b"@@OLD@@",CARRY.encode("ascii"))


def confirm():
    need(sha(exact(HERE/"run.py"))==RUNNER and sha(exact(WORK/"short01/complete.json"))==SLOT,"original seed")
    prior=exact(WORK/"short02/event/result.json")
    need(sha(prior)==BASELINE and sha(exact(prior.with_name("seat.json")))=="c0e561c0ab8bab21f363335b675fa244b1d8fd7a26cda62a784d54a4d7e4c108","old stop")
    r=read(prior)
    item=r["cards"][0]
    need(r["errors"]==["not-already-present"] and item["voice"]["playing"] and item["audio_keys"]["voice"]==CARRY
         and r["static_reference"]["raster_hash"]==BASE_IMAGE and r["static_reference"]["request"]["use_id"]==9302
         and "9302" not in read(original.event.LINKS)["story"] and sha(exact(base.DATA/CARRY[6:]))==OLD,"carry identity")
    original.original_slot("short01")
    original_code=original.observer()
    need(hashlib.sha256(original_code).hexdigest()==OBSERVER,"observer baseline")
    marker=b'\tif not await mark("before211"):return\n'
    code=clock.replace(original_code,marker,WAIT+marker)
    need(code.replace(WAIT,b"")==original_code and code.count(WAIT)==1,"unexpected change")
    combined.parse_gd(code)
    return code


def verify_result(job,r,mode):
    carry=r["carry"]
    need(r["checks"]["natural-end"] and r["checks"]["not-already-present"] and r["static_reference"]["raster_hash"]==BASE_IMAGE
         and r["static_reference"]["request"]["use_id"]==9302 and 0<=carry["end"]-carry["start"]<6500000
         and carry["end"]<=r["trace_start"] and not r["trail"][0]["voice"].get("playing"),"wrong entry")
    if carry["channel"].get("playing"):
        need(r["checks"]["known-carry"] and carry["sound"]["voice"]==CARRY,"different voice")
    return original.inspect(job,r,mode)|{"pause_before_trace_us":carry["end"]-carry["start"],
        "restored_prior_voice":carry["channel"].get("seconds")}


def compare(left,right,code):
    result={}
    for label,mode in [(left,"base"),(right,"live")]:
        root=exact(WORK/base.leaf(label),WORK)
        job=exact(root/"event",root)
        complete=read(exact(root/"complete.json",root))
        run=read(exact(root/"run.json",root))
        v=read(exact(job/"verified.json",job))
        need(complete["run"]==v["run"]==sha(root/"run.json") and complete["verified"]==sha(job/"verified.json")
             and all(sha(exact(job/n,job))==d for n,d in v["evidence"].items()),"evidence")
        need(run["probe"]==sha(exact(root/"probe.gd",root))==hashlib.sha256(code).hexdigest()
             and run["seed"]==sha(job/"inputs.json") and run["mode"]==mode and run["checks"]["slot"]==SLOT
             and run["checks"]["runner"]==sha(exact(Path(__file__).resolve())),"run identity")
        base.terminal_ok(read(job/"seat.json"))
        result[mode]=verify_result(job,read(job/"result.json"),mode)
        need(result[mode]==v["summary"],"measurement")
        print(label,sha(root/"complete.json"),run["pck"],result[mode]["transition"])
    a,b=result["base"],result["live"]
    need(all(a[k]==b[k] for k in ("slot","voice","request","body")),"unmatched A/B")
    first,second=a["transition"],b["transition"]
    print("LOST_OVERLAP",first["playing_at_text"] and not second["playing_at_text"],
        "change_ms",round(second["voice_to_text_ms"]-first["voice_to_text_ms"],3))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("kind",choices=["base","live","compare"])
    cli.add_argument("--package",nargs=3,metavar=("VERSION","DELTA","PCK"))
    cli.add_argument("--scheduled",metavar="OBSERVER_SHA")
    cli.add_argument("--reference",default="short04",type=base.leaf)
    a=cli.parse_args()
    base.WORK=isolate.WORK=WORK
    need(a.label.startswith("short") and (a.kind=="live")==bool(a.package),"case")
    if a.package:
        a.version,delta,a.sha=a.package
        sheet=exact(base.I/"release"/base.leaf(a.version)/"delta.json",base.I/"release")
        need(a.version.startswith("combined") and sha(sheet)==delta and read(sheet)["pck"]==a.sha
             and read(sheet)["diagnostic"] and not read(sheet)["publishable"],"package")
        combined.authorize(delta)
        a.mode="live"
    else:
        a.version,a.sha,a.mode="settings02",base.BASE_SHA,"base"
    code=confirm()
    if a.kind=="compare":
        need(not a.scheduled,"replay only")
        return compare(a.reference,a.label,code)
    checked=isolate.configure()
    checked["asu"]=scan.check()
    pin=hashlib.sha256(code).hexdigest()
    checked.update(scenario=a.kind,slot=SLOT,observer=pin,runner=sha(exact(Path(__file__).resolve())))
    base.candidate(a.version,a.sha,a.mode)
    print("AUDIT",a.version,a.sha,checked["runner"],pin)
    if not a.scheduled:return
    need(a.scheduled==pin,"witness")
    def prepare(job,env):
        env.update(SHORT_CREATE="0",EVENT_LATENCY="cold")
        original.copy_existing("short01",job)
    job,r=isolate.launch(a,"event",code,checked,prepare,timeout=125)
    summary=verify_result(job,r,a.kind)
    isolate.close(job,summary)
    print("CASE",a.kind,summary["transition"])


if __name__=="__main__":
    main()
