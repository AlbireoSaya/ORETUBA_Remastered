"""Read-only preparation by default. A designated private-seat operator may execute one named run."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
REG = HERE.parents[1] / "regression"
sys.path.insert(0, str(REG))
import regress as base
import isolate
import event
import combined
import track
from regress import exact, need, read, sha

WORK = base.I / "events/latency"
PCK = "710a674a56c9b0ab6ee107bb7da185fc208010d670c2cd4d3c2017eebc9635b2"
DELTA = "4309dbb16c5d175ef6638fc61bb2ae8d188981a5b121ed0c6b770b5b678557c6"
DONOR = "fa928bd70c4fd899de3d8224782ef48fb66eb155af72e33052660ecd567e024b"
OBS = HERE / "observer.gdpart"
PINS = {
    REG/"track.py": "a31d940cf4fdb81be8796bb057b5f83deca2f0e5d6573497092c7596686b1a5d",
    REG/"track.gdpart": "5acf92e9c21b35a25f0f73b89bf957c33006d39cd560bf96835695925ae354db",
    REG/"combined.py": "712e476bc0df1a2bda8c8215b09faf52bff8a9488a7eecfab889e827d2d4b1fe",
    REG/"event.gdpart": "cbd1af89d34ead49f3a14117720f596b84b6a4ba66c4dae9c85fc4004452d7aa",
    REG/"event.py": "6f24f00691244fc788887ccd5024e6430ff80fca1232963540bb88325bd58f9a",
    REG/"isolate.py": "a341a65b869fec2ca3d7fc3e2f7517521b841ac1b8f164250369f8493661ea44",
    OBS: "ebd3992a2795da8f1bf014dc95461be5ff36f0f400c46ce49169d67f7a236141",
}


def authorize():
    # Leave event.WORK unchanged for reading its audited donor only.
    exact(WORK, base.I)
    (WORK/"temp").mkdir(exist_ok=True)
    exact(WORK/"temp", WORK)
    base.WORK = isolate.WORK = WORK
    need(all(sha(exact(p)) == digest for p, digest in PINS.items()), "probe fixtures have changed")
    combined.authorize(DELTA)
    audit = event.check_source()
    need(sha(exact(event.WORK/"event01/complete.json")) == DONOR, "different slot")
    need(set(event.donor("event01")[1]) == event.PASS, "donor incomplete")
    audit.update(donor=DONOR, hooks={p.name: digest for p, digest in PINS.items()})
    return audit


def replace(data, old, new):
    need(data.count(old) == 1, old)
    return data.replace(old, new)


def source():
    data = replace(track.source(), b"/formal/regression/", b"/formal/events/latency/")
    data = replace(data, b'\t_trail_begin()\n',
                   b'\tif not check(await _clock_prepare(),"clock_ready"):return\n\t_trail_begin()\n\t_clock_begin()\n')
    data = replace(data, b'\t_trail_end()\n', b'\t_clock_stop()\n\t_trail_end()\n')
    return data+b"\n"+OBS.read_bytes()


def summarize(r):
    seq = r["clock_trace"]
    pick = lambda k: next((p for p in seq if p["hook"] == k), None)
    layer = pick("layer_enter")
    start = next((p for p in reversed(seq) if p["hook"] == "pre" and layer and p["us"] <= layer["us"]), None)
    draw = next((p for p in seq if p["hook"] == "post" and p["extra"]["motion"]), None)
    text = next((p for p in seq if p["hook"] == "post" and p["extra"]["step"] == "line-89" and
                 p["extra"]["message"] and p["extra"]["letters"] != 0), None)
    points = {"added": pick("voice_node"), "pre": start, "enter": layer, "ready": pick("layer_ready"),
              "mesh": pick("mesh_on"), "mesh_draw": pick("mesh_draw"), "post": draw, "text": text}
    stamps = {k: (round(v["us"]/1000, 3) if v else None) for k, v in points.items()}
    elapsed = {}
    for a, b in (("added","pre"), ("pre","enter"), ("enter","ready"), ("ready","mesh"),
                 ("mesh","mesh_draw"), ("mesh_draw","post"), ("mesh","post"), ("pre","post"), ("added","text")):
        if points[a] and points[b]:
            elapsed[a+"_to_"+b] = round((points[b]["us"]-points[a]["us"])/1000, 3)
    blank = r["experiment"].get("blank", {})
    warming = {k: round((v-blank["start"])/1000, 3) for k,v in blank.items() if k not in ("frame","drawn")}
    return dict(experiment=r["experiment"], stamps_ms=stamps, elapsed_ms=elapsed,
                blank_ms=warming, first_motion=draw, first_text=text)


def run():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label", type=base.leaf)
    cli.add_argument("trial", choices=("cold","warm"))
    cli.add_argument("--scheduled", metavar="GENERATED_SHA256")
    args = cli.parse_args()
    args.version, args.sha, args.mode = "combined01", PCK, "live"
    audit = authorize()
    data = source()
    combined.parse_gd(data)
    stamp = hashlib.sha256(data).hexdigest()
    audit.update(attribution=sha(exact(Path(__file__).resolve())), generated=stamp, trial=args.trial)
    base.candidate(args.version, args.sha, args.mode)
    print(json.dumps({k: audit[k] for k in ("generated","attribution","donor","trial")}))
    if not args.scheduled:
        return
    need(args.label.startswith("phase") and args.scheduled == stamp, "unapproved invocation")
    def seed(job, env):
        event.seed(job, env, "event01")
        env["EVENT_LATENCY"] = args.trial
    job, result = isolate.launch(args, "event", data, audit, seed, timeout=160)
    summary = event.inspect(job, result)
    summary.update(audio=track.summarize(result), stages=summarize(result),
                   scope="Original PCK plus isolated observer. Report cold draw and blank costs separately.")
    need(result["experiment"]["trial"] == args.trial, "wrong trial")
    isolate.close(job, summary)
    print("MEASURED", summary["stages"]["elapsed_ms"], summary["stages"]["blank_ms"])


if __name__ == "__main__":
    run()
