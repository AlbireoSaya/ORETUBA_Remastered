extends SceneTree
const Session=preload("res://formal/session.gd")
func _initialize()->void:
	run.call_deferred()
func run()->void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace("\\","/").contains("/翼重制攻坚-20261212/runtime/light/"):
		quit(3)
		return
	var s=Session.new()
	if not s._prepare():
		quit(5)
		return
	for id in ["OTA:11_1a","OTA:11_1b"]:
		var bm: Dictionary=s.cleared_chapter_selection(id,"cleared").bookmark.runtime
		var ref: Dictionary=bm.reference
		var d: Dictionary=s._load_target_scene(ref)
		var step: Dictionary=s._store.step_at(d,ref.step)
		print("R07_PROOF ",JSON.stringify({"ref":ref,"old":bm.resume.step.get("ota_page"),"now":step.get("ota_page"),"event":bm.event.get("ota_source_line"),"keys":bm.event.keys()}))
	quit(0)
