"""Isolated r13 source and contract checks. No engine, package writes or profile access."""
from __future__ import annotations
import argparse
import json
import os
import re
import sys

from make import BASE, HERE, TEMP, PIN, PACK, PREV, R12, inputs, sha


def functions(code):
    pattern = r"^(?:static )?func (\w+)\(.*?(?=^(?:static )?(?:func|const|var|enum|class|signal)\b|\Z)"
    return {m[1]:m[0].rstrip() for m in re.finditer(pattern,code,re.M|re.S)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--sign",action="store_true")
    cli.add_argument("--qa",action="store_true")
    args = cli.parse_args()
    tmp = TEMP/"bridge/parse-cache"
    assert tmp.resolve().drive.upper()=="X:" and tmp.is_dir()
    for key in "TEMP TMP TMPDIR HOME USERPROFILE APPDATA LOCALAPPDATA XDG_CACHE_HOME".split():
        os.environ[key]=str(tmp)
    sys.path.insert(0,str(TEMP.parent/"gateway/parser"))
    from gdtoolkit.parser import parser
    parser._cache_dirpath=str(tmp)
    files={}
    methods={}
    for name,old,data in inputs():
        path = HERE/"project"/name
        assert path.read_bytes()==data
        parser.parse(data.decode())
        a,b = functions(old.decode()), functions(data.decode())
        assert not (a.keys()-b.keys()), name
        changed = sorted(k for k in b if b[k] != a.get(k))
        files[name] = dict(before=sha(old),sha256=sha(data),bytes=len(data),functions=changed)
        methods[name] = b
    assert set(HERE.glob("project/**/*.gd")) == {HERE/"project"/p for p in files}
    assert set(files)==set((BASE/"production.txt").read_text("utf8").splitlines())
    p,s,g = methods.values()
    assert files["formal/player.gd"]["functions"] == ["_restore_bookmark"]
    assert "if from_slot and not protected_save and not replay_voice else Callable()" in p["_restore_bookmark"]
    whitelist = {"_exit_tree","_start_sound","_stop_sound","_set_sound_movie_pause",
                 "_active_sound_snapshot","restore","_disconnect_portrait_voice","_forget_portrait_voice",
                 "_resume_portrait_voice","_pause_portrait_voice","_queue_portrait_voice","_portrait_receipt_valid","_portrait_player_matches","snapshot"}
    # Source regeneration pins the new declarations and old exact byte ranges.
    assert set(files["formal/presentation.gd"]["functions"]) == whitelist, files["formal/presentation.gd"]
    assert set(files["motion/bridge.gd"]["functions"]) == {"_exit_tree","retire","_seek","_request","_portrait_mask",
                 "_portrait_post_draw","restored_voice_check","_restored_voice_status",
                 "_before_voice_restore","_rollback_voice_check","recover_slot_voice","rebuilt_voice_check",
                 "recover_previous","recovery_installed","_quick_finished","_loading_bookmark","enter_fast",
                 "_sync_pause","_progress_changed","_preserving_voice_source","_pause_reserved_voice"}
    for token in ('channel == "voice"', 'portrait_check.is_valid()', 'not replay_current_voice', 'not deferred_resume',
                  'not sound.loop','not retained_chapter_voice','not retained_manual_voice',
                  'source_reference.get("source") == "OT"', 'not chapter_voice.get("source_chapter", false)',
                  'has_group(&"_formal_portrait_candidates")'):
        assert token in s["restore"], token
    assert '.play(' not in s["restore"]
    assert s["_start_sound"].index("if _audio_suspended:") < s["_start_sound"].index("elif portrait_check.is_valid()")
    assert '_audio_paths.get("voice") != _portrait_voice.path' in s["_resume_portrait_voice"]
    assert "_voice_path" not in s["_resume_portrait_voice"]
    assert 'player.get_instance_id() != id' in s["_resume_portrait_voice"]
    assert 'player.stream.get_instance_id() != _portrait_voice.stream' in s["_resume_portrait_voice"]
    assert '_portrait_voice.generation != _generation' in s["_resume_portrait_voice"]
    assert 'frame_post_draw.connect(callback, CONNECT_ONE_SHOT)' in s["_resume_portrait_voice"]
    assert s["_resume_portrait_voice"].count("player.play(offset)")==1
    assert 'frame_post_draw.disconnect(callback)' in s["_disconnect_portrait_voice"]
    assert all("_forget_portrait_voice()" in s[k] for k in ["_exit_tree","_stop_sound"])
    assert '_sound_receipt(channel, player, _portrait_voice.offset)' in s["_active_sound_snapshot"]
    assert 'is_same(_host._state, state)' in g["_restored_voice_status"] and '_host._reference(state) != ref' in g["_restored_voice_status"]
    assert '_portrait_turn += 1' in g["_seek"] and '_portrait_turn += 1' in g["retire"]
    assert '_portrait_drawn == 3' in g["restored_voice_check"]
    assert all(v in g["_portrait_mask"] for v in ['slot.is_visible_in_tree()', 'actors._visible(entry)', 'slot.is_ready_to_draw()',
                    'entry.link.owner.get_ref() != stage', 'display.gdshader', 'portrait.gdshader'])
    assert all(token not in g["_portrait_mask"] for token in ['load(', 'snapshot(', 'get_tree()', '.new()', '_request('])
    assert 'recover_slot_voice(previous)' in p['_restore_bookmark']
    assert 'rebuilt_voice_check(previous, prior, previous_visual)' in p['_restore_bookmark']
    assert 'if _portrait_receipt_valid():' in s['_active_sound_snapshot']
    assert 'sounds.erase("voice")' in s['snapshot']
    assert "held.check = check" in g['recover_slot_voice']
    assert '_portrait_restore = _before_voice_restore()' in g['retire']
    for token in ['ticket.turn != _portrait_turn','ticket.domain != _host._progress_epoch',
                  'previous.get("epoch") != ticket.ref.get("epoch")','ref.visit_id != ticket.ref.get("visit_id")',
                  'not is_same(ticket.state,state)', 'previous.get("reference",{}).get(field) != ref.get(field)']:
        assert token in g["_rollback_voice_check"], token
    assert 'visual.sounds = visual.sounds.duplicate(false)' in g['rebuilt_voice_check']
    assert 'sound.get("position") == ticket.offset' in g['rebuilt_voice_check']
    assert 'if not _loading_bookmark():' in g['_seek']
    assert 'if _loading_bookmark() or _seeking:' in g['enter_fast']
    assert '_seek(false)' in g['_quick_finished']
    assert '_pause_reserved_voice(value)' in g['_sync_pause']
    assert 'if _host._progress_modes.busy:\n\t\treturn -2 if _preserving_voice_source(epoch) else -1' in g['_restored_voice_status']
    assert 'not _host._progress_modes._ticket.is_empty()' in g['_preserving_voice_source']
    assert all(t in g['_preserving_voice_source'] for t in ['Domain.active_mode()', 'epoch != _profile_epoch', 'source == _profile_domain',
               'source == _host._progress_modes._source_mode', 'source == _host._navigation._history.progress_mode'])
    assert 'if status == -2:\n\t\t_disconnect_portrait_voice()\n\t\treturn' in s['_resume_portrait_voice']
    assert 'status < 0 and status != -2' in s['_resume_portrait_voice']
    assert all(t in s['_queue_portrait_voice'] for t in ['_audio_suspended','_portrait_voice.has("callback")',
               '_portrait_voice.has("queued")', '_portrait_voice.queued = true','_resume_portrait_voice.call_deferred(_portrait_voice.player)'])
    assert sum(f.count('_resume_portrait_voice.call_deferred(') for f in s.values())==1
    assert sum(f.count('frame_post_draw.connect(callback,') for f in s.values())==1
    assert '_queue_portrait_voice()' in s['_start_sound'] and '_queue_portrait_voice()' in s['_set_sound_movie_pause']
    assert files['formal/player.gd']['sha256']==json.loads((HERE.parent/'r12/seal.json').read_bytes())['files']['formal/player.gd']['sha256']
    seal = dict(format="wingless-isolated-overlay/1",module="bridge",version="r13",production=False,r11=PREV,r12=R12,
                parent_pck=PACK,parent_seal=PIN,files=files)
    canonical = (json.dumps(seal,ensure_ascii=False,indent=2,sort_keys=True)+"\n").encode()
    dest=HERE/"seal.json"
    if args.sign:
        with dest.open("xb") as stream:stream.write(canonical)
    if dest.exists():
        assert dest.read_bytes()==canonical
    print("r13",sha(canonical), "sealed" if dest.exists() else "dry run")
    for k,v in files.items():print(k,v["sha256"],v["functions"])
    if args.qa:
        qa=HERE/"qa.gd"
        parser.parse(qa.read_text("utf8"))
        print("qa",sha(qa.read_bytes()))
        edge=HERE/"edge.gd"
        parser.parse(edge.read_text("utf8"))
        print("edge",sha(edge.read_bytes()))


if __name__=="__main__":
    main()
