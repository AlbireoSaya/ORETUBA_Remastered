"""Isolated r11 delta. Build only against the signed live r10 sources. No package or runtime."""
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
PACK = "142da67f2513d3abb977c7b3ea6c2cde4b1efdc64fb32b97072e34ed3547086d"
sha = lambda b: hashlib.sha256(b).hexdigest()


def edit(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(f"not unique: {anchor!r}")
    return text.replace(anchor, replacement)


def player(data):
    return edit(data, 'restored_reference, np_before_audio, slot_stage, resume_slot)',
                'restored_reference, np_before_audio, slot_stage, resume_slot,\n'
                '\t\t\t_motion_bridge.restored_voice_check(restored) if from_slot and not protected_save and not replay_voice else Callable())')


BRIDGE = r'''# These flags mean that the real actor pass has reached frame_post_draw in
# this player. They make no assertion about an on-disk driver cache.
var _portrait_drawn := 0
var _portrait_turn := 0


func _portrait_mask(stage: Node = null) -> int:
	if not _live.has("actors") or not _story_live():
		return 0
	var actors: Variant = _nodes.get("actors")
	if not is_instance_valid(actors) or not actors.has_method("_visible"):
		return 0
	var bits := 0
	for entry: Dictionary in actors._actors.values():
		var slot: Variant = entry.slot
		if not is_instance_valid(slot) or slot.is_queued_for_deletion() or not slot.is_visible_in_tree() \
				or not actors._visible(entry) or not slot.is_ready_to_draw() or slot.get_parent() != entry.node:
			continue
		if stage != null and (entry.origin != "OT" or entry.link.kind != "stage" or entry.link.owner.get_ref() != stage):
			continue
		var paint: Variant = slot.material
		if not paint is ShaderMaterial or paint.shader == null or paint.shader.resource_path != "res://motion/actors/display.gdshader":
			continue
		bits |= 1
		var drawing: Variant = slot._shown
		if drawing.facial and is_instance_valid(drawing._sprite):
			var face: Variant = drawing._sprite.material
			if face is ShaderMaterial and face.shader != null and face.shader.resource_path == "res://motion/faces/portrait.gdshader":
				bits |= 2
		if bits == 3:
			break
	return bits


func _portrait_post_draw() -> void:
	_portrait_drawn |= _portrait_mask()


func restored_voice_check(state: Dictionary) -> Callable:
	if _portrait_drawn == 3 or _mode == "static" or _unavailable.has("resources") or _unavailable.has("actors") \
			or state.get("kind") != "line" or state.get("source") != "OT" or _fast() or _host._progress_modes.busy:
		return Callable()
	var ref: Dictionary = _host._reference(state)
	if ref.get("source") != "OT" or not valid_reference(ref) or not _host._age_rating.ready \
			or not _host._age_rating.protected_interval(ref).is_empty():
		return Callable()
	return _restored_voice_status.bind(state, ref, _host._progress_epoch, _portrait_turn)


# Negative cancels an obsolete reservation. Zero preserves an unmodified
# static fallback. Positive means this visible stage still needs a first draw.
func _restored_voice_status(state: Dictionary, ref: Dictionary, epoch: int, turn: int) -> int:
	if not is_inside_tree() or not is_instance_valid(_host) or turn != _portrait_turn \
			or epoch != _host._progress_epoch or epoch != _accepted_epoch or not _host._playing \
			or not _accepted or _recovery_blocked or not _transition.is_empty() or _fast() \
			or not is_same(_accepted_state, state) or not is_same(_host._state, state) \
			or state.get("kind") != "line" or _host._reference(state) != ref or _host._progress_modes.busy \
			or not _host._age_rating.ready or not _host._age_rating.protected_interval(ref).is_empty():
		return -1
	if _mode == "static":
		return 0
	if not _story_live():
		return -1
	return _portrait_mask(_host._presentation._stage) & ~_portrait_drawn


'''


def bridge(data):
    out = edit(data, 'static func _owner(node: Node)', BRIDGE+'static func _owner(node: Node)')
    out = edit(out, 'func _exit_tree() -> void:\n\t_clear("exit")',
               '''func _exit_tree() -> void:
	if RenderingServer.frame_post_draw.is_connected(_portrait_post_draw):
		RenderingServer.frame_post_draw.disconnect(_portrait_post_draw)
	_clear("exit")''')
    out = edit(out, 'func retire(reason: String) -> void:\n','func retire(reason: String) -> void:\n\t_portrait_turn += 1\n')
    out = edit(out, '\tif value:\n\t\t_release("seek")','\tif value:\n\t\t_portrait_turn += 1\n\t\t_release("seek")')
    return edit(out, '\tif _live.has(key):\n\t\treturn _nodes[key]',
                '''	if key == "actors" and _portrait_drawn != 3 and not RenderingServer.frame_post_draw.is_connected(_portrait_post_draw):
		RenderingServer.frame_post_draw.connect(_portrait_post_draw, CONNECT_ONE_SHOT)
	if _live.has(key):
		return _nodes[key]''')


VOICE = r'''# A restore can install sound before the accepted line rebinds its actors.
# Keep the existing player and exact bookmark offset until that one frame.
func _disconnect_portrait_voice() -> void:
	var callback: Callable = _portrait_voice.get("callback", Callable())
	if callback.is_valid() and RenderingServer.frame_post_draw.is_connected(callback):
		RenderingServer.frame_post_draw.disconnect(callback)
	_portrait_voice.erase("callback")


func _forget_portrait_voice() -> void:
	_disconnect_portrait_voice()
	_portrait_voice.clear()


func _resume_portrait_voice(id: int, drawn := false) -> void:
	if _portrait_voice.get("player", 0) != id or (drawn and not _portrait_voice.has("callback")):
		return
	var player: AudioStreamPlayer = _audio.get("voice")
	if not is_instance_valid(player) or player.get_instance_id() != id or player.is_queued_for_deletion() \
			or player.stream == null or player.stream.get_instance_id() != _portrait_voice.stream \
			or _audio_paths.get("voice") != _portrait_voice.path or player.playing:
		_forget_portrait_voice()
		return
	if _audio_suspended:
		_disconnect_portrait_voice()
		return
	var gate: Callable = _portrait_voice.check
	var status: int = gate.call() if gate.is_valid() else -1
	if status < 0 or _portrait_voice.generation != _generation or _muted or not is_inside_tree():
		_stop_sound("voice")
		return
	if status > 0 and not drawn:
		if not _portrait_voice.has("callback"):
			var callback := _resume_portrait_voice.bind(id, true)
			_portrait_voice.callback = callback
			RenderingServer.frame_post_draw.connect(callback, CONNECT_ONE_SHOT)
		return
	var offset: float = _portrait_voice.offset
	_forget_portrait_voice()
	player.set_meta("start_frame", Engine.get_process_frames())
	player.play(offset)


'''


def presentation(data):
    out = edit(data, 'var _parked_sounds: Dictionary\n', 'var _parked_sounds: Dictionary\nvar _portrait_voice := {}\n')
    out = edit(out, 'func _exit_tree() -> void:\n', 'func _exit_tree() -> void:\n\t_forget_portrait_voice()\n')
    out = edit(out, 'deferred_resume := false, payload_owner: Dictionary = {}) -> AudioStreamPlayer:',
               'deferred_resume := false, payload_owner: Dictionary = {}, portrait_check := Callable()) -> AudioStreamPlayer:')
    out = edit(out, '\telif deferred_resume:\n', r'''	elif portrait_check.is_valid() and channel == "voice" and not deferred_resume:
		_portrait_voice = {"player":player.get_instance_id(), "stream":stream.get_instance_id(), "path":path,
			"offset":offset, "generation":_generation, "check":portrait_check}
		_resume_portrait_voice.call_deferred(player.get_instance_id())
	elif deferred_resume:
''')
    out = edit(out, 'func _resume_after_bookmark(', VOICE+'func _resume_after_bookmark(')
    out = edit(out, 'func _stop_sound(channel: String) -> void:\n', '''func _stop_sound(channel: String) -> void:
	if channel == "voice" and not _portrait_voice.is_empty():
		_forget_portrait_voice()
''')
    out = edit(out, '\t\tif not suspend and player.has_meta("play_on_resume"):', '''		if channel == "voice" and _portrait_voice.get("player", 0) == player.get_instance_id():
			if suspend:
				_disconnect_portrait_voice()
			else:
				_resume_portrait_voice.call_deferred(player.get_instance_id())
			continue
		if not suspend and player.has_meta("play_on_resume"):''')
    out = edit(out, '\t\telif player.get_meta("start_frame", -1) == Engine.get_process_frames():',
               '''		elif channel == "voice" and _portrait_voice.get("player", 0) == player.get_instance_id():
			sounds[channel] = _sound_receipt(channel, player, _portrait_voice.offset)
		elif player.get_meta("start_frame", -1) == Engine.get_process_frames():''')
    out = edit(out, 'before_np_audio := Callable(), slot_stage := {}, resume_slot := Callable()) -> bool:',
               'before_np_audio := Callable(), slot_stage := {}, resume_slot := Callable(), portrait_check := Callable()) -> bool:')
    return edit(out, '\t\tvar player := _start_sound(channel, sound.path, sound.loop, sound.position, sound.volume_db, deferred_resume, owner)',
                r'''		var check := Callable()
		if channel == "voice" and portrait_check.is_valid() and not replay_current_voice and not deferred_resume \
				and not sound.loop and not retained_chapter_voice and not retained_manual_voice \
				and source_reference.get("source") == "OT" and chapter_voice is Dictionary and not chapter_voice.get("source_chapter", false) \
				and is_inside_tree() and get_tree().has_group(&"_formal_portrait_candidates"):
			check = portrait_check
		var player := _start_sound(channel, sound.path, sound.loop, sound.position, sound.volume_db, deferred_resume, owner, check)''')


def inputs():
    assert BASE.name=="bridge" and HERE.drive.upper()=="X:" and HERE.name=="r11"
    seal = (BASE/"seals/r10.json").read_bytes()
    assert sha(seal) == PIN
    rows = json.loads(seal)["files"]
    assert set(rows) == {"formal/player.gd","formal/presentation.gd","motion/bridge.gd"}
    for name, func in [("formal/player.gd",player), ("formal/presentation.gd",presentation), ("motion/bridge.gd",bridge)]:
        old = (BASE/"project"/name).read_bytes()
        assert sha(old) == rows[name]["sha256"]
        yield name,old,func(old.decode()).encode()


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--build", action="store_true")
    arg = cli.parse_args()
    for name,old,data in inputs():
        dest = HERE/"project"/name
        if arg.build and not (HERE/"seal.json").exists():
            dest.parent.mkdir(exist_ok=True,parents=True)
            dest.write_bytes(data)
        assert dest.read_bytes()==data
        print(name,sha(old),sha(data),len(data)-len(old))


if __name__=="__main__":
    main()
