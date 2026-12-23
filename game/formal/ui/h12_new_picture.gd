extends RefCounted
## OT emits a write receipt after the persistent profile has changed. Never
## mark a visit, alter a gate, or reveal a file that Gallery itself denies.
const Catalog := preload("res://formal/gallery_catalog.gd")
const DataPaths := preload("res://formal/data_paths.gd")
const Storage := preload("res://formal/player_storage.gd")
const FX := preload("res://formal/ui/interface_audio.gd")
const H := preload("res://formal/ui/h12.gd")
const Sheet := preload("res://system/sheet.gd")

var catalog := Catalog.new()
var pending := {}
var current := {}
var photo:Texture2D

func queue(host,flag:int) -> void:
	if host==null or not host._playing or host._restoring or host._replay_projection_active() or Storage.active_mode()=="cleared":
		return
	pending[flag] = host._progress_epoch

func clear(feedback) -> void:
	pending.clear()
	if not current.is_empty() and feedback._photo and feedback._photo.visible:
		feedback.hide()
		feedback._photo.get_node("Frame/NewCG").texture = null
	current = {}
	photo = null

func changed(ui,state:Dictionary) -> void:
	var host = ui.host
	var kind:String = state.get("kind","")
	if kind not in ["line","action"]:
		clear(ui.feedback)
		return
	if kind!="line" or pending.is_empty(): return
	var writes := pending
	pending = {}
	if not ui._story_has_input() or host._story_ui_hidden or host._restoring or host._storage_busy or host._replay_projection_active() or state.get("source")!="OT" or ui.mode=="快进" or not host._force_skip_keys.is_empty():
		return
	if not catalog.configure(DataPaths.root()): return
	var profile:Dictionary = host._session.profile()
	for flag:int in writes:
		if writes[flag]!=host._progress_epoch: continue
		var row := newly_available(flag,profile,Storage.active_mode(),host._age_rating,host.all_ages_enabled())
		if row.is_empty(): continue
		var tex := catalog.texture_for(row)
		if tex==null: continue
		current = row
		photo = tex
		ui.feedback.present_photo(photo,ui.mode)
		ui.feedback_timer.start(4.2)
		FX.cue("gain")
		return

func newly_available(flag:int,profile:Dictionary,domain:String,rating,restricted:bool) -> Dictionary:
	if domain=="cleared" or profile.get("ot_flags",{}).get(str(flag))!=1: return {}
	var prior := profile.duplicate(false)
	prior.ot_flags = profile.ot_flags.duplicate(false)
	prior.ot_flags.erase(str(flag))
	for row:Dictionary in catalog.rows():
		if row.kind!="cg": continue
		for gate:Array in row.gates:
			if gate.size()!=2 or gate[0]!="ot_flags" or int(gate[1])!=flag: continue
			if restricted and not rating.allows_gallery_entry(row.id,"picture"): break
			if catalog.available(row,profile,domain,Callable()) and not catalog.available(row,prior,domain,Callable()):
				return row
	return {}

func preview(ui) -> void:
	var host=ui.host
	if current.is_empty() or not ui._story_has_input() or not ui.feedback.visible or not ui.feedback._photo.visible: return
	if (host.all_ages_enabled() and not host._age_rating.allows_gallery_entry(current.id,"picture")) or not catalog.available(current,host._session.profile(),Storage.active_mode(),Callable()):
		clear(ui.feedback)
		return
	# The title gallery also owns replay and music. The story opens only this
	# picture, without handing off the active save or the title return stack.
	var sheet=Sheet.create(host,"新 CG 已收录","","",Callable(),902,"Gallery")
	H.rect(sheet.card,60,29,1160,902)
	for node in sheet.card.get_children():
		if node is ColorRect and node.size.x==640: node.size.x=1080
	H.rect(sheet.card.get_node("Close"),1066,26,52,52)
	H.rect(sheet.cancel,953,828,162,48)
	sheet.cancel.text="继续阅读"
	sheet.cancel.icon=H.icon("back",20)
	var art:=H.pic(sheet.card,photo,Rect2(40,110,1080,680))
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	ui.feedback_timer.stop()
	clear(ui.feedback)
