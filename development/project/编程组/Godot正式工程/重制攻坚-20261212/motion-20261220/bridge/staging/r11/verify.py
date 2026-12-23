"""Read the sealed guards as predicates. No Godot process or user configuration."""
import itertools
import re
import sys

from make import BASE, HERE, sha
from check import functions
sys.path.insert(0, str(BASE))
from cases import _expression

assert sha((HERE/"seal.json").read_bytes()) == "3a041bd30647458cfc0c881d367a78393448417c31787ffb550914c8d82d0edb"
s = functions((HERE/"project/formal/presentation.gd").read_text("utf8"))
g = functions((HERE/"project/motion/bridge.gd").read_text("utf8"))


def guard(body, lead, terms):
    source=body.split("if "+lead,1)[1].split(":\n",1)[0]
    text=lead+source
    for key,name in terms.items():
        if key not in text:
            raise ValueError(key)
        text=text.replace(key,name)
    return _expression(text)


track=guard(s["restore"],'channel == "voice" and portrait_check', {
    'portrait_check.is_valid()':'reserved', 'source_reference.get("source")':'source',
    'chapter_voice is Dictionary':'valid_chapter', 'chapter_voice.get("source_chapter", false)':'chapter',
    'is_inside_tree()':'live', 'get_tree().has_group(&"_formal_portrait_candidates")':'candidates'})
n=0
for ch,source in itertools.product(["voice","bgm","se:7"],["OT","OTR","Prelude"]):
    for row in itertools.product([False,True],repeat=10):
        yes=track(channel=ch,source=source,**dict(zip([
            "reserved","replay_current_voice","deferred_resume","sound__loop","retained_chapter_voice",
            "retained_manual_voice","valid_chapter","chapter","live","candidates"],row)))
        assert yes==(ch=="voice" and source=="OT" and row==(True,False,False,False,False,False,True,False,True,True))
        n+=1
print("sound route",n)

start=guard(g["restored_voice_check"],"_portrait_drawn",{
    '_unavailable.has("resources")':'absent', '_unavailable.has("actors")':'unbound',
    'state.get("kind")':'kind','state.get("source")':'source'})
n=0
for bits,mode,kind,source in itertools.product(range(4),["static","high","low","standard"],["line","action","choice"],["OT","OTR","NP"]):
    for row in itertools.product([False,True],repeat=4):
        skip=start(_portrait_drawn=bits,_mode=mode,kind=kind,source=source,
            **dict(zip(["absent","unbound","is_fast","_host___progress_modes__busy"],row)))
        assert (not skip)==(bits<3 and mode!="static" and kind=="line" and source=="OT" and not any(row))
        n+=1
print("restore candidate",n)

status=guard(g["_restored_voice_status"],"not is_inside_tree",{
 'is_inside_tree()':'live','is_instance_valid(_host)':'valid_host',
 'is_same(_accepted_state, state)':'accepted_state','is_same(_host._state, state)':'host_state',
 'state.get("kind")':'kind','_host._reference(state)':'present_ref',
 '_host._age_rating.protected_interval(ref).is_empty()':'safe'})
good=dict(live=True,valid_host=True,turn=4,_portrait_turn=4,epoch=7,_host___progress_epoch=7,_accepted_epoch=7,
    _host___playing=True,_accepted=True,_recovery_blocked=False,_transition="",is_fast=False,
    accepted_state=True,host_state=True,kind="line",present_ref="expected",ref="expected",
    _host___progress_modes__busy=False,_host___age_rating__ready=True,safe=True)
assert not status(**good)
for k,v in good.items():
    new=not v if type(v)==bool else v+1 if type(v)==int else v+"!"
    assert status(**{**good,k:new}),k
print("current row incl stale visit, page, progress and protected state",1+len(good))

resume=s["_resume_portrait_voice"]
id_guard=guard(resume,'_portrait_voice.get("player"',{'_portrait_voice.get("player", 0)':'owner','_portrait_voice.has("callback")':'hook'})
stream_guard=guard(resume,'not is_instance_valid(player)',{
    'is_instance_valid(player)':'valid','player.get_instance_id()':'actor','player.is_queued_for_deletion()':'retired',
    'player.stream.get_instance_id()':'now','_audio_paths.get("voice")':'actual'})
session_guard=guard(resume,'status < 0',{'is_inside_tree()':'inside'})
wait=guard(resume,'status > 0',{})
n=0
for stamp,drawn,hook in itertools.product([30,31],[False,True],[False,True]):
    assert id_guard(owner=30,id=stamp,drawn=drawn,hook=hook)==(stamp!=30 or (drawn and not hook))
    n+=1
for flags in itertools.product([False,True],repeat=7):
    valid,same,retired,loaded,bound,matching,playing=flags
    no=stream_guard(valid=valid,actor=20 if same else 21,id=20,retired=retired,player__stream="stream" if loaded else None,
                    now=91 if bound else 93,_portrait_voice__stream=91,actual="a" if matching else "b",_portrait_voice__path="a",player__playing=playing)
    assert (not no)==(flags==(True,True,False,True,True,True,False))
    n+=1
for val,same,mute,inside,drawn in itertools.product([-1,0,1,2,3],[False,True],[False,True],[False,True],[False,True]):
    reject=session_guard(status=val,_portrait_voice__generation=4,_generation=4 if same else 5,_muted=mute,inside=inside)
    assert reject==(val<0 or not same or mute or not inside)
    if not reject:
        assert wait(status=val,drawn=drawn)==(val!=0 and not drawn)
    n+=1
print("callback ownership and lifecycle",n)
