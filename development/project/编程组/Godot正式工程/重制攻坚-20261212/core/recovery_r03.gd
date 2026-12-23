extends SceneTree
## Actual storage and chapter loader. The only malformed files are NEW siblings in this run's isolated APPDATA.
const Store:=preload("res://formal/player_storage.gd")
const Target:="Prelude:p02_01b.sob"
var host
var ui
var checks:Dictionary={}
var receipts:Array=[]
var detail:Dictionary={}
var limit:=0

func _initialize()->void:
	if DisplayServer.get_name()!="headless" or not OS.get_user_data_dir().replace("\\","/").to_lower().contains("/core/light/"):
		quit(2)
		return
	limit=Time.get_ticks_msec()+110000
	call_deferred("_run")

func mark(tag:String,ok:bool)->void:
	checks[tag]=ok
	if not ok:printerr("CHECK_FAILED ",tag)

func _expired()->bool:
	return Time.get_ticks_msec()>limit

func _fixture(base:String)->bool:
	var local:=ProjectSettings.globalize_path(Store.save_root()).simplify_path().replace("\\","/").to_lower()
	var sandbox:=OS.get_environment("APPDATA").simplify_path().replace("\\","/").to_lower()
	if not local.begins_with(sandbox+"/") or not sandbox.contains("/core/light/") or base not in ["quick-12.a.save","quick.a.save","quick.b.save"]:return false
	if DirAccess.make_dir_recursive_absolute(Store.save_root())!=OK:return false
	var path:String=Store.save_root().path_join(base)
	if FileAccess.file_exists(path):return false
	var broken:=FileAccess.open(path,FileAccess.WRITE)
	if not broken:return false
	broken.store_buffer(PackedByteArray([0x12,0x34,0x56]))
	broken.close()
	return true

func _finish()->void:
	var ok:=not checks.values().has(false)
	var payload:={"ok":ok,"checks":checks,"receipts":receipts,"detail":detail}
	var file:=FileAccess.open(OS.get_environment("APPDATA").path_join("recovery.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(payload,"  "))
	file.close()
	print("RECOVERY_R03 ",ok," checks=",checks.size()," ",JSON.stringify(detail))
	if is_instance_valid(host):
		current_scene=null
		host.queue_free()
		host=null
		ui=null
	await create_timer(.38).timeout
	quit(0 if ok else 1)

func _run()->void:
	host=load("res://formal/player.tscn").instantiate()
	root.add_child(host)
	current_scene=host
	while not host._title_data_initialized and not _expired():await process_frame
	mark("startup",host._title_data_initialized and host._available)
	if not checks.startup:
		await _finish()
		return
	ui=host._ui
	ui.values.ask_quick=false
	ui.values.auto_save="关闭"
	host.quick_storage_finished.connect(func(id,action,status,message):receipts.append([id,action,status,message]))
	var hub=ui.system_hub
	var none:Dictionary=host.request_quick_storage("load")
	ui._request_quick("load")
	mark("empty",none.status=="empty" and none.message=="暂无快速存档。" and ui.feedback.text==none.message)
	mark("new_fixture",_fixture("quick-12.a.save"))
	var damaged:Dictionary=host.request_quick_storage("load")
	ui._request_quick("load")
	mark("unavailable",damaged.status=="failed" and damaged.message.contains("损坏") and ui.feedback.text==damaged.message and not host._storage_busy)
	host.get_node("Title/Artwork/Menu/Button2").pressed.emit()
	mark("continue_unavailable",ui.feedback.visible and ui.feedback.text.contains("损坏") and not ui.feedback.text.begins_with("快速") and host._overlay==null)
	var neutral:String=hub.recovery_text({"damaged_peer":true,"backup_recovered":true},true)
	detail["neutral"]=neutral
	mark("neutral",neutral.contains("无法判断先后") and not neutral.contains("最新") and neutral==hub.recovery_text({"damaged_peer":true}))
	mark("archived",hub.recovery_text({"generation":{"archived":true},"backup_recovered":true}).contains("旧存档备份"))
	mark("confirmed",hub.recovery_text({"backup_recovered":true},true).contains("最新") and hub.recovery_text({}).is_empty())
	for canceled in [false,true]:
		var id:int=600+receipts.size()
		host._quick_load_owner=id
		host._storage_busy=true
		host._quick_cancel_requested=canceled
		ui.pending_quick_load=id
		await host._finish_quick_prelude_load(id,{},host._state,true,neutral)
		var last:Array=receipts.back()
		mark("async_cancel" if canceled else "async_failure",last[0]==id and last[2]=="failed" and last[3].contains("取消" if canceled else "无法恢复") and ui.feedback.text==last[3] and last[3]!=neutral and host._quick_load_owner==0 and not host._storage_busy)
	host._open_title_flow()
	await process_frame
	var nav=host._navigation
	var screen=nav._flow_screen
	mark("flow",screen.is_open())
	if not checks.flow:
		await _finish()
		return
	screen.get_node("ProgressMode").pressed.emit()
	screen._sheets.sheet.get_node("Accept").pressed.emit()
	while (not screen.is_open() or not screen._book.cleared()) and not _expired():await process_frame
	mark("cleared",screen.is_open() and screen._book.cleared())
	if not screen._book.expanded():screen._switch_catalog(true)
	mark("target",screen.browse_chapter("prelude",Target))
	screen._canvas.activate("card")
	mark("confirmed_ui",nav.has_confirmation())
	if nav.has_confirmation():nav._accept.pressed.emit()
	var until:=Time.get_ticks_msec()+20000
	while (nav._restoring or (host._playing and host._state.get("kind") not in ["line","choice","blocked"])) and Time.get_ticks_msec()<until:
		await process_frame
	await process_frame
	mark("chapter",host._prelude_active() and host._state.get("kind")=="line" and host._node_id(host._reference(host._state))==Target)
	if not checks.chapter:
		await _finish()
		return
	ui.values.ask_quick=false
	ui.values.quick_count=1
	ui.values.auto_save="关闭"
	while host._prelude_opening.chapter_bookmark_status()!="stable_source_page" and Time.get_ticks_msec()<until:await process_frame
	detail["source_status"]=host._prelude_opening.chapter_bookmark_status()
	var saved:Dictionary=host.request_quick_storage("save")
	detail["saved"]=saved.status
	mark("save",saved.status=="saved" and Store.has_revision("quick"))
	if not checks.save:
		await _finish()
		return
	var first:String="quick.a.save" if FileAccess.file_exists(Store.save_root().path_join("quick.a.save")) else "quick.b.save"
	var hash_before:=FileAccess.get_sha256(Store.save_root().path_join(first))
	mark("new_peer",_fixture("quick.b.save" if first=="quick.a.save" else "quick.a.save"))
	var read:Dictionary=host._read_slot("quick")
	mark("damaged_peer",read.get("damaged_peer")==true and hub.recovery_text(read,true)==neutral)
	var denied:Dictionary=host.request_quick_storage("save")
	mark("protected",denied.status=="denied" and denied.message=="快速档均受保护或无法写入。" and hash_before==FileAccess.get_sha256(Store.save_root().path_join(first)))
	host._flow_route_page=""
	host._show_title(true,false)
	await process_frame
	ui.values.ask_quick=false
	var old_count:=receipts.size()
	host.get_node("Title/Artwork/Menu/Button2").pressed.emit()
	mark("async_pending",ui.pending_quick_load!=null and host._quick_load_owner!=0)
	while ui.pending_quick_load!=null and not _expired():await process_frame
	mark("async_success",receipts.size()==old_count+1 and receipts.back()[2]=="loaded" and receipts.back()[3]==neutral)
	mark("notice",ui.feedback.visible and ui.feedback.text==neutral and not host._storage_busy and host._quick_load_owner==0)
	mark("restored",host._prelude_active() and host._node_id(host._reference(host._state))==Target)
	mark("original_unmodified",hash_before==FileAccess.get_sha256(Store.save_root().path_join(first)))
	var stable:bool=host._prelude_active() and host._prelude_opening.chapter_bookmark_status()=="stable_source_page"
	mark("ready_same",stable)
	if stable:
		ui.feedback.text=""
		ui._request_quick("load")
		mark("same_chapter",ui.pending_quick_load==null and ui.feedback.visible and ui.feedback.text==neutral)
	await _finish()
