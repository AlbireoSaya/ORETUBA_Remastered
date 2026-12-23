extends RefCounted
const FastLedger=preload("res://fast/ledger.gd")
const FastArchive := preload("res://fast/archive.gd")

## Owns one pinned Misaki body plan. Session invokes this only after Side has
## consumed the original, same-epoch J2 retirement and donor receipts.
const View = preload("res://formal/otv_full_scene_view.gd")
const Stage = preload("res://formal/otv_full_stage_host.gd")
const Bgm = preload("res://formal/otv_bgm_program.gd")
const Se = preload("res://formal/otv_se_program.gd")
const Cg = preload("res://formal/otv_cg_capabilities.gd")
const AudioRuntime = preload("res://formal/presentation_audio_otv.gd")
const SCENE_TREE_SHA = "33e1cf6fdb00ec4828614aa635315916ecc76a43721e04d3a7936a723786f355"
const STAGE_FILE = "stage-program.candidate.json"
const ACTORS_FILE = "character-program.candidate.json"
const ROUTE_FILE = "route-controls.candidate.json"
const STAGE_SHA = "9ec28b423de4a6a6610edd1e496bac00aec521d40583573724f55b91d374c57b"
const ACTORS_SHA = "58376714b5cc64b79456f21d4e8b3e0c8e2969874fb71e4bcafb3d1eb75d221f"
const ROUTE_SHA = "7af96d0705261292fdabe4cc9cb9b69b519c226156e4311b0d1e3b97efed6c9c"
const BGM_SHA = "ff09aa9b2cfb0eef6ac7b1be38980dcf4b875772258100de63217a4c6dad8d5d"
const SE_SHA = "116d06f2e362fc860153a145f7b794034f853cb39fdda820ba1d5fe912c0ca1e"
const CG_SHA = "72a381fa58b54612744fd34ec4120853a5582825f5729fe8a6fe273e81bb78f8"


static func open(host, dialogue: Control, data: String) -> Dictionary:
	var manifest: Variant = FastLedger.document(data.path_join("执行稿/r07/manifest.json"))
	if not manifest is Dictionary or manifest.get("scene_tree_sha256") != SCENE_TREE_SHA:
		return {}
	var catalog = host._catalog
	if catalog == null or not catalog.error.is_empty() or not is_instance_valid(dialogue):
		return {}
	var side:=preload("res://fast/side.gd")
	var mode:int=side.policy()
	var books:=[]
	for file:String in [STAGE_FILE,ACTORS_FILE,Bgm.FILE,Se.FILE]:
		var book=side.new()
		book.begin(data.path_join(file),mode)
		books.append(book)
	var result:=_bind(host,dialogue,data,manifest,catalog,books)
	for book in books:book.join()
	return result


static func _bind(host,dialogue:Control,data:String,manifest:Dictionary,catalog,books:Array)->Dictionary:
	var view := View.new()
	var caps := Cg.new()
	var bgm := Bgm.new()
	var se := Se.new()
	if not caps.configure(data, manifest, CG_SHA) or not bgm.configure(data, manifest, BGM_SHA,books[2]) \
			or not se.configure(data, manifest, SE_SHA,books[3]):
		return {}
	var stage := Stage.new()
	stage.hide()
	host._stage.add_child(stage)
	stage.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	stage.bind_window(dialogue)
	if not stage.configure_full(data.path_join(STAGE_FILE), STAGE_SHA,
			data.path_join(ACTORS_FILE), ACTORS_SHA, data.path_join(ROUTE_FILE), ROUTE_SHA, catalog, books[0], books[1]):
		stage.queue_free()
		return {}
	view.host = host
	view.stage_pilot = stage
	view.bgm_plan = bgm
	view.se_plan = se
	return {"view": view, "cg_caps": caps, "bgm_preflight": func(track): return AudioRuntime.media_check(host, track)}
