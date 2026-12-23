"""Generate only the three r13 isolated overlays against the r10 base and the r12 test seal."""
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
R12 = "e86e83908b8dc1ecad9caa68cb6ef293703b33471a158df83716579889ca3f25"
PACK = "142da67f2513d3abb977c7b3ea6c2cde4b1efdc64fb32b97072e34ed3547086d"
sha = lambda b: hashlib.sha256(b).hexdigest()


def edit(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError(f"not unique: {anchor!r}")
    return text.replace(anchor, replacement)


def player(data):
    return data


FLOW = r'''func _preserving_voice_source(epoch: int) -> bool:
	# _preserve_source snapshots the OLD domain after setting busy, but before
	# requesting any storage switch. Only the verified source can serialize the
	# pending offset. This exception never allows playback during a switch.
	if not _host._title_data_initialized or not _host._available or epoch != _profile_epoch \
			or not _host._progress_modes._ticket.is_empty() or _host._navigation == null or _host._navigation._history == null:
		return false
	var source := Domain.active_mode()
	return source in ["personal", "cleared"] and source == _profile_domain \
			and source == _host._progress_modes._source_mode and source == _host._navigation._history.progress_mode


func _pause_reserved_voice(value: bool) -> void:
	if not _host._playing:
		return
	var p: Variant = _host._presentation
	if is_instance_valid(p) and p.has_method("_pause_portrait_voice"):
		p._pause_portrait_voice(value)


'''


def bridge(data):
    out = edit(data, '\t\t\tor state.get("kind") != "line" or _host._reference(state) != ref or _host._progress_modes.busy \\',
               '\t\t\tor state.get("kind") != "line" or _host._reference(state) != ref \\')
    out = edit(out, '\t# A parked owner can still be serialized', '''	if _host._progress_modes.busy:
		return -2 if _preserving_voice_source(epoch) else -1
	# A parked owner can still be serialized''')
    out = edit(out, 'func _progress_changed(_state: Dictionary) -> void:\n\t# The earlier title notification is still inside the domain transaction.\n\t_refresh("domain")',
               FLOW+'''func _progress_changed(_state: Dictionary) -> void:
	# The earlier title notification is still inside the domain transaction.
	_refresh("domain")
	if not _host._progress_modes.busy and not _paused:
		_pause_reserved_voice(false)''')
    return edit(out, '\tif not value:\n\t\t_rebind()\n\n\nfunc _fast()',
                '''	if not value:
		_rebind()
	_pause_reserved_voice(value)


func _fast()''')


QUEUE = r'''func _pause_portrait_voice(value: bool) -> void:
	# An H12 confirmation may cover a restored page without suspending audio.
	# Always wait out the final cover. Dismissal can synchronously install a new
	# page, so no resume may run inline with a hide or confirmed signal.
	if _portrait_voice.is_empty():
		return
	if value:
		_disconnect_portrait_voice()
	else:
		_queue_portrait_voice()


func _queue_portrait_voice() -> void:
	if _portrait_voice.is_empty() or _audio_suspended or _portrait_voice.has("callback") or _portrait_voice.has("queued"):
		return
	_portrait_voice.queued = true
	_resume_portrait_voice.call_deferred(_portrait_voice.player)


'''


def presentation(data):
    assert data.count('_resume_portrait_voice.call_deferred(player.get_instance_id())')==2
    out = data.replace('_resume_portrait_voice.call_deferred(player.get_instance_id())','_queue_portrait_voice()')
    out = edit(out,'func _resume_portrait_voice(id: int, drawn := false) -> void:',
               QUEUE+'func _resume_portrait_voice(id: int, drawn := false) -> void:')
    out = edit(out, '\tif _portrait_voice.get("player", 0) != id or (drawn and not _portrait_voice.has("callback")):\n\t\treturn\n',
               '''	if _portrait_voice.get("player", 0) != id or (drawn and not _portrait_voice.has("callback")):
		return
	if not drawn:
		_portrait_voice.erase("queued")
''')
    out = edit(out, '\tif status < 0 or _portrait_voice.generation != _generation',
               '\tif (status < 0 and status != -2) or _portrait_voice.generation != _generation')
    return edit(out, '\tif status > 0 and not drawn:\n\t\tif not _portrait_voice.has("callback"):',
                '''	if status == -2:
		_disconnect_portrait_voice()
		return
	if status > 0 and not drawn:
		if not _portrait_voice.has("callback"):''')


def inputs():
    assert BASE.name=="bridge" and HERE.drive.upper()=="X:" and HERE.name=="r13"
    base = (BASE/"seals/r10.json").read_bytes()
    parent = HERE.parent/"r12"
    signed = (parent/"seal.json").read_bytes()
    assert sha(base)==PIN and sha(signed)==R12 and json.loads(signed)["r11"]==PREV
    assert sha((HERE.parent/"r11/seal.json").read_bytes())==PREV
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
