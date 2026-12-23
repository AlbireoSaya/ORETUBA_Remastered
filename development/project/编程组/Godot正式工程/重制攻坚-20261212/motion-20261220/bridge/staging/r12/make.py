"""Generate only the three r12 isolated overlays from the two pinned predecessors."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
ROOT = next(p for p in HERE.parents if (p/"Galgame.md").is_file())
TEMP = ROOT/"临时/Wingless-FullMotion-20261219/formal"
PIN = "010ef0accb91832baacba05ab0732a4f11cfa5cafb0a6ed7a62c433f56e8afc7"
PREV = "3a041bd30647458cfc0c881d367a78393448417c31787ffb550914c8d82d0edb"
PACK = "142da67f2513d3abb977c7b3ea6c2cde4b1efdc64fb32b97072e34ed3547086d"
sha = lambda b: hashlib.sha256(b).hexdigest()


def edit(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(f"not unique: {anchor!r}")
    return text.replace(anchor, replacement)


def player(data):
    mark = '\t\t_motion_bridge.recover_previous(not _playing or (not previous.is_empty() and _state.get("kind") in ["line", "action", "choice"]))\n'
    data = edit(data, mark, mark+'\t\t_motion_bridge.recover_slot_voice(previous)\n')
    return edit(data, 'var motion_stage_ok: bool = _presentation.restore(previous_visual, false, {}, previous_reference)',
                '''var prior_check := _motion_bridge.rebuilt_voice_check(previous, prior, previous_visual)
				var motion_stage_ok: bool = _presentation.restore(previous_visual, false, {}, previous_reference, Callable(), {}, Callable(), prior_check)''')


RECOVERY = r'''# A canceled directory load may leave the same OT line in place. A confirmed
# rollback of the saved Session creates a new event and epoch. Only a pending
# reservation on the old, demonstrably current line may cross either boundary.
func _before_voice_restore() -> Dictionary:
	if not _accepted or not is_instance_valid(_host) or not _host._playing or not is_same(_accepted_state, _host._state):
		return {}
	var p: Variant = _host._presentation
	if not is_instance_valid(p) or not p.has_method("_portrait_receipt_valid") or not p._portrait_receipt_valid():
		return {}
	var held: Dictionary = p._portrait_voice
	return {"host":p.get_instance_id(), "player":held.player, "stream":held.stream, "path":held.path,
		"offset":held.offset, "generation":held.generation, "state":_host._state,
		"ref":_host._reference(_host._state), "domain":_accepted_epoch, "turn":_portrait_turn+1}


func _rollback_voice_check(ticket: Dictionary, previous: Dictionary, state: Dictionary) -> Callable:
	if ticket.is_empty() or _recovery_blocked or not is_instance_valid(_host) or not _host._playing \
			or ticket.turn != _portrait_turn or ticket.domain != _host._progress_epoch or _host._progress_modes.busy \
			or not is_instance_valid(_host._presentation) or _host._presentation.get_instance_id() != ticket.host \
			or state.get("kind") != "line" or not _host._age_rating.ready:
		return Callable()
	var ref: Dictionary = _host._reference(state)
	if not valid_reference(ref) or ref.get("source") != "OT" or not _host._age_rating.protected_interval(ref).is_empty():
		return Callable()
	if previous.is_empty():
		if not is_same(ticket.state,state) or ticket.ref != ref:
			return Callable()
	else:
		var prior: Dictionary = previous.get("event",{})
		if prior.get("kind") != "line" or _host._reference(prior) != ticket.ref \
				or previous.get("epoch") != ticket.ref.get("epoch") or previous.get("visit_id") != ticket.ref.get("visit_id") \
				or not ref.has("epoch") or ref.get("epoch") == ticket.ref.get("epoch") \
				or not ref.has("visit_id") or ref.visit_id != ticket.ref.get("visit_id"):
			return Callable()
		for field: String in ["source","scene","step"]:
			if ref.get(field) != ticket.ref.get(field) or state.get(field) != ref.get(field) \
					or previous.get("reference",{}).get(field) != ref.get(field):
				return Callable()
	return _restored_voice_status.bind(state,ref,_host._progress_epoch,_portrait_turn)


func recover_slot_voice(previous: Dictionary) -> void:
	var ticket := _portrait_restore
	_portrait_restore = {}
	if ticket.is_empty() or not _accepted or not _transition.is_empty() or not is_same(_accepted_state,_host._state):
		return
	var check := _rollback_voice_check(ticket, previous, _host._state)
	if not check.is_valid():
		return
	var p: Variant = _host._presentation
	var held: Dictionary = p._portrait_voice
	if not p._portrait_player_matches() or held.player != ticket.player or held.stream != ticket.stream \
			or held.generation != ticket.generation or held.path != ticket.path or held.offset != ticket.offset:
		return
	held.check = check


func rebuilt_voice_check(previous: Dictionary, state: Dictionary, visual: Dictionary) -> Callable:
	var ticket := _portrait_restore
	_portrait_restore = {}
	if ticket.is_empty() or not visual.get("sounds",{}).has("voice"):
		return Callable()
	var sound: Dictionary = visual.sounds.voice
	var check := _rollback_voice_check(ticket,previous,state)
	if not previous.is_empty() and check.is_valid() and sound.get("path") == ticket.path \
			and sound.get("position") == ticket.offset and sound.get("loop") == false:
		return check
	# This is the temporary pre-transition snapshot, never the saved slot.
	# Do not start an unproven pending voice on a failed stage rollback.
	visual.sounds = visual.sounds.duplicate(false)
	visual.sounds.erase("voice")
	return Callable()


'''


def bridge(data):
    out = edit(data,'var _portrait_turn := 0','var _portrait_turn := 0\nvar _portrait_restore := {}')
    out = edit(out,'static func _owner(node: Node)',RECOVERY+'static func _owner(node: Node)')
    out = edit(out,'func retire(reason: String) -> void:\n\t_portrait_turn += 1', '''func retire(reason: String) -> void:
	_portrait_restore = _before_voice_restore() if reason == "restore" else {}
	_portrait_turn += 1''')
    out = edit(out,'func recovery_installed() -> void:\n','func recovery_installed() -> void:\n\t_portrait_restore = {}\n')
    out = edit(out,'\t_refresh("rollback")\n','''	_refresh("rollback")
	if not _portrait_restore.is_empty() and is_same(_portrait_restore.state, _host._state):
		recover_slot_voice({})
''')
    out = edit(out,'or not _accepted or _recovery_blocked or not _transition.is_empty() or _fast()',
               'or not _accepted or _recovery_blocked or not _transition.is_empty()')
    out = edit(out, '\tif _mode == "static":\n\t\treturn 0\n\tif not _story_live():',r'''	if _host._ui.mode == "快进" or not _host._force_skip_keys.is_empty() or not _host._chapter_modifier_keys.is_empty() \
			or not _host._np_fast_input.is_empty() or _host._applying_route or _host._restoring:
		return -1
	# A parked owner can still be serialized at the exact offset. It must not start here.
	if _paused or _story_paused or _loading_bookmark():
		return -2
	if _seeking:
		return -1
	if _mode == "static":
		return 0
	if not _story_live():''')
    out = edit(out, '# Negative cancels an obsolete reservation. Zero preserves an unmodified', '# -2 parks a valid receipt, -1 cancels it. Zero preserves an unmodified')
    out = edit(out, '\t\t_refresh("quick-finished")', '''		# The queued voice resume runs before the next process tick.
		# Only a pending OT tail needs its temporary load seek released here.
		var p: Variant = _host._presentation
		if _scope == "story" and _seeking and not _fast() and is_instance_valid(p) and p.has_method("_portrait_player_matches") and p._portrait_player_matches():
			_seek(false)
		_refresh("quick-finished")''')
    out = edit(out,'func enter_fast() -> void:\n',r'''func _loading_bookmark() -> bool:
	return is_instance_valid(_host) and (_host._quick_load_owner != 0 or _host._ui.pending_quick_load != null or _host._prelude_restore_pending)


func enter_fast() -> void:
	if _loading_bookmark() or _seeking:
		_portrait_turn += 1
''')
    return edit(out,'\tif value:\n\t\t_portrait_turn += 1\n\t\t_release("seek")',
                '\tif value:\n\t\tif not _loading_bookmark():\n\t\t\t_portrait_turn += 1\n\t\t_release("seek")')


MATERIAL = r'''func _portrait_player_matches() -> bool:
	if _portrait_voice.is_empty() or _muted or _portrait_voice.generation != _generation or not is_inside_tree():
		return false
	var player: AudioStreamPlayer = _audio.get("voice")
	return is_instance_valid(player) and not player.is_queued_for_deletion() and not player.playing \
		and player.get_instance_id() == _portrait_voice.player and player.stream != null \
		and player.stream.get_instance_id() == _portrait_voice.stream and _audio_paths.get("voice") == _portrait_voice.path


func _portrait_receipt_valid() -> bool:
	if not _portrait_player_matches():
		return false
	var gate: Callable = _portrait_voice.check
	if not gate.is_valid():
		return false
	var status: int = gate.call()
	return status == -2 or status >= 0


'''


def presentation(data):
    out = edit(data,'func _resume_portrait_voice(id: int, drawn := false) -> void:',
                MATERIAL+'func _resume_portrait_voice(id: int, drawn := false) -> void:')
    out = edit(out,'\t\t\tsounds[channel] = _sound_receipt(channel, player, _portrait_voice.offset)',
               '''			if _portrait_receipt_valid():
				sounds[channel] = _sound_receipt(channel, player, _portrait_voice.offset)''')
    out = edit(out,'\tif _audio_suspended:\n\t\tfor channel: String in sounds:',
               '''	if _audio_suspended:
		if not _portrait_voice.is_empty() and not _portrait_receipt_valid():
			sounds.erase("voice")
		for channel: String in sounds:''')
    return out


def inputs():
    assert BASE.name=="bridge" and HERE.drive.upper()=="X:" and HERE.name=="r12"
    base = (BASE/"seals/r10.json").read_bytes()
    parent = HERE.parent/"r11"
    signed = (parent/"seal.json").read_bytes()
    assert sha(base)==PIN and sha(signed)==PREV
    rows=json.loads(signed)["files"]
    assert set(rows) == {"formal/player.gd","formal/presentation.gd","motion/bridge.gd"}
    for name, func in [("formal/player.gd",player), ("formal/presentation.gd",presentation), ("motion/bridge.gd",bridge)]:
        old=(BASE/"project"/name).read_bytes()
        src=(parent/"project"/name).read_bytes()
        assert sha(old)==rows[name]["before"]==json.loads(base)["files"][name]["sha256"]
        assert sha(src)==rows[name]["sha256"]
        yield name,old,func(src.decode()).encode()


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--build",action="store_true")
    arg=cli.parse_args()
    for name,old,data in inputs():
        dest=HERE/"project"/name
        if arg.build and not (HERE/"seal.json").exists():
            dest.parent.mkdir(exist_ok=True,parents=True)
            dest.write_bytes(data)
        assert dest.read_bytes()==data
        print(name,sha(data),len(data)-len(old))


if __name__=="__main__":
    main()
