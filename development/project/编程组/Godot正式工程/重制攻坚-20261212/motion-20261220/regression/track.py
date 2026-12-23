"""Read the signed event01 slot once and trace AI_1713 from before the native call through its retirement."""
import argparse
import hashlib
import json
from pathlib import Path

import combined
import event
import isolate
import regress as base
from regress import HERE,WORK,need,sha,read,exact

EXTRA=HERE/"track.gdpart"
VOICE="res://media/67/678e2ed3c871e91df6b79768aea7af35fda3574f92c4cc4479f02b9f69c9a7f5.ogg"
BODY="f5cb2dec39a3b4e68cc9ee0d283cd64b6e9a72c6ea069d6853425968edad8a9d"


def source():
    merged=isolate.merged(event.EXTRA,"event","event_pass")
    begin=b'\tif not check(await _advance_to(chapter,"line-89",1.15),"event"):return'
    end=b'\tif not check(await _record_event(6100),"held"):return'
    need(merged.count(begin)==merged.count(end)==1,"driver changed")
    return (merged.replace(begin,b'\t_trail_begin()\n'+begin)
        .replace(end,b'\tvar finished:bool=await _record_event(6400)\n\t_trail_end()\n\tif not check(finished,"held"):return')
        +b'\n'+EXTRA.read_bytes())


def summarize(r):
    trail=r['trail']
    need(trail[0]["hook"]=="at81" and trail[-1]["hook"]=="last89" and
         [c for c in r["cards"] if c["tag"]=="target89"][0]["body"]==BODY,"wrong line")
    def point(t):
        return None if t is None else [round(t['us']/1000,3),t['process'],t['draw'],t['step'],t['hook'],
            t['voice'].get('playing'),t['voice'].get('seconds'),str(t["sound"].get("voice",""))[15:23],
            str(t["sound"].get("bgm",""))[15:23],t['events']]
    def gap(a,b):
        return None if a is None or b is None else round((b["us"]-a["us"])/1000,3)
    added=[x for x in trail if x["hook"]=="audio_added" and x['item']['bus']=='FormalVoice']
    done=[x for x in trail if x["hook"]=="finished" and x['item']['bus']=='FormalVoice']
    audible=[x for x in trail if x["voice"].get("playing") and x["sound"].get("voice")==VOICE]
    shown=[x for x in trail if x["hook"]=="draw" and x["step"]=="line-89" and x['bg']==event.KEY]
    voiced=[x for x in shown if x["voice"].get("playing") and x["sound"].get("voice")==VOICE]
    diffs=sorted(((b["us"]-a["us"],a,b) for a,b in zip(trail,trail[1:])),key=lambda d:-d[0])
    added0=next(iter(added),None)
    done0=next(iter(done),None)
    shown0=next(iter(shown),None)
    times=[point(x) for x in trail if x["hook"] in ("state","audio_added","finished")]
    return dict(transitions=times,added=[x["item"] for x in added],voice_added=len(added),voice_finished=len(done),
                finished_media=[x["sound"] for x in done],ms_to_first_target_draw=gap(added0,shown0),
                ms_to_finish=gap(added0,done0),expected_stream=VOICE,
                samples_with_expected_voice=len(audible),successful_target_draws=len(shown),voice_draws=len(voiced),
                first=point(shown0),first_voiced_draw=point(next(iter(voiced),None)),last_voiced_draw=point(voiced[-1] if voiced else None),
                largest_gaps_ms=[[round(d/1000,3),point(a),point(b)] for d,a,b in diffs[:6]],
                voice_continuity_observed=bool(len(added)==1 and len(done)==1 and voiced and
                    done[0]["sound"].get("voice")==VOICE and all(
                        t["voice"].get("stream")==added[0]["item"]["stream"] and
                        t["voice"].get("start")==added[0]["item"]["start"] and not t["voice"].get("paused") for t in audible)))


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label",type=base.leaf)
    cli.add_argument("version",type=base.leaf,nargs="?",default="settings02")
    cli.add_argument("sha",nargs="?",default=base.BASE_SHA)
    cli.add_argument("--delta")
    cli.add_argument("--mode",choices=("base","live","off","missing"),default="base")
    cli.add_argument("--scheduled",action="store_true")
    a=cli.parse_args()
    need((a.mode=="base")== (a.delta is None),"candidate needs the approved delta")
    combined.authorize(a.delta)
    checks=event.check_source()
    event.donor("event01")
    need(sha(WORK/"event01/complete.json")=="fa928bd70c4fd899de3d8224782ef48fb66eb155af72e33052660ecd567e024b","wrong donor")
    content=source()
    combined.parse_gd(content)
    checks["trace"]={p.name:sha(exact(p)) for p in
        (Path(__file__),EXTRA,HERE/'combined.py',HERE/'isolate.py',HERE/'event.py',event.EXTRA)}
    checks["trace"]["generated"]=hashlib.sha256(content).hexdigest()
    checks["donor"]="event01"
    base.candidate(a.version,a.sha,a.mode)
    if a.label=="audit":
        print(checks["trace"])
        return
    job,r=isolate.launch(a,"event",content,checks,lambda p,e:event.seed(p,e,"event01"),timeout=160)
    summary=event.inspect(job,r)
    summary["audio"]=summarize(r)
    summary["scope"]="Trace completed. Voice and display overlap are separate results."
    isolate.close(job,summary)
    print("VOICE_DRAW_OVERLAP",summary["audio"]["voice_continuity_observed"])


if __name__=="__main__":
    main()
