"""Replay the source-preservation and voice hold predicates against the exact overlay."""
import itertools
import re

from check import fn
from build import production, HERE
from cases import _expression


def main():
    # Run the isolated predicates on the active production files after the r10 archive.
    def functions(code):
        return {name:fn(code,name) for name in re.findall(r"^(?:static )?func (\w+)\(",code,re.M)}
    all_sources={}
    for key,data in production().items():
        assert (HERE/"project"/key).read_bytes()==data
        all_sources[key]=functions(data.decode())
    bridge = all_sources["motion/bridge.gd"]
    presentation = all_sources["formal/presentation.gd"]
    old = functions((HERE/"staging/r12/project/formal/presentation.gd").read_text("utf8"))
    source = bridge["_preserving_voice_source"]
    deny = _expression(source.split('\n\tif ',1)[1].split(':\n',1)[0])
    allow = _expression(source.split('\n\treturn ',1)[1])
    count = accepted = 0
    for bits in itertools.product((False,True), repeat=6):
        startup, available, stale, ticket, no_nav, no_history = bits
        for mode, hist, profile, origin in itertools.product(["", "personal", "cleared"],repeat=4):
            rejected = deny(_host___title_data_initialized=startup,_host___available=available,
                epoch=10+stale,_profile_epoch=10,_host___progress_modes___ticket=ticket,
                _host___navigation=None if no_nav else True,_host___navigation___history=None if no_history else True)
            approved = not rejected and allow(source=mode, _profile_domain=profile,
                _host___progress_modes___source_mode=origin,_host___navigation___history__progress_mode=hist)
            assert approved==(startup and available and not any(bits[2:]) and mode!="" and mode==hist==profile==origin)
            accepted += int(approved)
            count += 1
    assert (accepted,count)==(2,5184)
    busy=bridge["_restored_voice_status"]
    rule=_expression(busy.split("if _host._progress_modes.busy:\n\t\treturn ",1)[1].splitlines()[0]
                     .replace("_preserving_voice_source(epoch)","proven").replace("-2","held").replace("-1","invalid"))
    assert rule(proven=True,held=-2,invalid=-1)==-2 and rule(proven=False,held=-2,invalid=-1)==-1
    def rejects(fn):
        raw=re.search(r"^\tif (.+ _portrait_voice\.generation != .+):",fn,re.M)[1]
        return _expression(raw.replace("is_inside_tree()","inside"))
    prior=rejects(old["_resume_portrait_voice"])
    fresh=rejects(presentation["_resume_portrait_voice"].replace("-2","wait_status"))
    cases=0
    for status in (-2,-1,0,1,2,3):
        for stale,muted,inside in itertools.product((False,True),repeat=3):
            args=dict(status=status,_portrait_voice__generation=4+stale,_generation=4,_muted=muted,inside=inside,wait_status=-2)
            before=prior(**args)
            after=fresh(**args)
            assert before==(status<0 or stale or muted or not inside)
            assert after==(status==-1 or stale or muted or not inside)
            if before!=after:
                assert status==-2 and not stale and not muted and inside
            cases+=1
    raw=presentation["_queue_portrait_voice"].split("\n\tif ")[1].split(":\n")[0]
    blocked=_expression(raw.replace('_portrait_voice.has("callback")','callback').replace('_portrait_voice.has("queued")','queued'))
    for present, suspended, callback, queued in itertools.product((False,True),repeat=4):
        assert blocked(_portrait_voice=present,_audio_suspended=suspended,callback=callback,queued=queued)==(
            not present or suspended or callback or queued)
    print("source checks", count, "admissible", accepted, "pause invalidation", cases, "queue",16)


if __name__=="__main__":
    main()
