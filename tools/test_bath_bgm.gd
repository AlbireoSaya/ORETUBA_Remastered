extends SceneTree
## Headless regression for the two chapter cards and each restorable line.
## The sound lanes below contain metadata only and never play media.
const Paths=preload("res://formal/data_paths.gd")
const Menu=preload("res://formal/cleared_chapter_select.gd")
const Repair=preload("res://formal/chapter_av_restore.gd")
const Line=preload("res://formal/ot_g850.gd")
const SE=preload("res://formal/ot_g850_independent_se.gd")
class NoStage extends RefCounted:
	func restore(_s, _c, _r): pass
	func clear(): pass
class NoAssets extends RefCounted:
	func restored_page_voice_payload(_path,_reference,_persisted_carry := false):
		return {}
class Host extends "res://formal/presentation.gd":
	func _init():
		_catalog=NoAssets.new()
		_stage=NoStage.new()
	func _prepare_restore_value(value: Dictionary, _source_reference: Dictionary) -> Dictionary:
		return {"value":value,"stage":{},"deferred_resume":false}
	func _start_sound(channel: String, path: String, loop: bool, offset: float, _volume_db: float,
			_deferred_resume := false, _payload_owner: Dictionary = {}, _portrait_check := Callable()) -> AudioStreamPlayer:
		var lane=AudioStreamPlayer.new()
		lane.set_meta("looping",loop)
		lane.set_meta("saved_offset",offset)
		_audio[channel]=lane
		_audio_paths[channel]=path
		return lane
	func replay_voice() -> void:
		pass
var m=Menu.new()
var av=Repair.new()
var line=Line.new()
var host=Host.new()
var checks=0
func _initialize():
	call_deferred("_run")


func _run():
	var ok = check_bookmarks()
	host.clear_presentation()
	host.free()
	print("BGM restore ", "PASS" if ok else "FAIL", " cases=", checks)
	quit(0 if ok else 1)


func check_bookmarks() -> bool:
	if not m.configure(Paths.flow_dir(),Paths.root().path_join("prelude-chapters")):return false
	av.configure(Paths.root(),true,true)
	for sc in ["s04_05d.sob","s04_05h.sob"]:
		var b=m.selection("OT:"+sc,null,{}).bookmark
		var runtime=b.runtime
		var p=av.repair(b.presentation,runtime.reference,runtime.state.ot.flags)
		p=line.repair_snapshot(p,runtime,1)
		p=SE.repair_snapshot(p,runtime,1)
		if not probe(runtime.reference,p,true):return false
		var lines=0
		for step in av._music[sc]:
			if not step.begins_with("line-"):continue
			var ref=runtime.reference.merged({"step":step},true)
			var stale=p.duplicate(true)
			stale.sounds.bgm.path="old"
			stale.sounds["bgm:out"]=stale.sounds.bgm.duplicate()
			stale.bgm_successor="old-loop"
			var corrected=av.repair(stale,ref,runtime.state.ot.flags)
			if not probe(ref,corrected,false):return false
			var cue=av._music[sc][step]
			if cue.mode=="playing":
				var loop=corrected.duplicate(true)
				loop.sounds.bgm.path=cue.loop
				loop.sounds.bgm.position=12.25
				loop.sounds.bgm.loop=true
				loop.bgm_successor=""
				var saved=av.repair(loop,ref,runtime.state.ot.flags)
				if not probe(ref,saved,false):return false
			lines+=1
		print(sc," line checks=",lines)
	return checks == 471


func expected_track(scene: String, step: String) -> int:
	var line_id := int(step.trim_prefix("line-"))
	if scene == "s04_05d.sob":
		if line_id < 71: return 71
		if line_id < 253: return 72
		if line_id < 290: return 0
		return 72
	if line_id < 165: return 71
	if line_id < 173: return 0
	return 1


func probe(ref,p,entry):
	var cue=av._music[ref.scene][ref.step]
	var expected := expected_track(ref.scene,ref.step)
	if (cue.mode=="silence" and expected!=0) or (cue.mode!="silence" and int(cue.track)!=expected):
		printerr(ref, " expected ", expected)
		return false
	host.clear_presentation()
	var old=host._start_sound("bgm","old-track",false,1.,0.)
	var outgoing=host._start_sound("bgm:out","old-out",false,1.,0.)
	host._bgm_successor="old-loop"
	if not host.restore(p,entry,{},ref):return false
	if not old.is_queued_for_deletion() or not outgoing.is_queued_for_deletion() or host._audio.has("bgm:out"):return false
	host._retire_sound("bgm",old)
	if cue.mode=="silence":
		if host._audio.has("bgm") or not host._bgm_successor.is_empty():return false
	else:
		var song=host._audio.bgm
		if song.get_meta("ot_track")!=cue.track or song.get_meta("saved_offset")!=p.sounds.bgm.position:return false
		if entry:print("entry=",ref," track=",song.get_meta("ot_track")," offset=", song.get_meta("saved_offset"), " old removed=",old.is_queued_for_deletion())
		if p.sounds.bgm.loop:
			if song.get_meta("saved_offset")!=12.25:return false
		else:
			if host._audio_paths.bgm!=cue.intro or host._bgm_successor!=cue.loop:return false
			host._retire_sound("bgm",song)
		if host._audio_paths.bgm!=cue.loop or not host._audio.bgm.get_meta("looping") or not host._bgm_successor.is_empty():return false
	checks+=1
	return true
