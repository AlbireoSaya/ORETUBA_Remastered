extends SceneTree
const View := preload("res://formal/ota_notice_view.gd")
const Sources := preload("res://formal/ota_notice_data.gd")
const Service := preload("res://formal/ota_notice_service.gd")
const Presentation := preload("res://formal/presentation.gd")
const Catalog := preload("res://formal/presentation_catalog.gd")
const Paths := preload("res://formal/data_paths.gd")
var tests := 0
var failures := []
var answers := []
var stopped := 0
var confirmed := 0
var checked := 0


func _initialize() -> void:
	run.call_deferred()


func check(value: bool, label: String) -> void:
	tests += 1
	if not value:
		failures.append(label)
		print("FAIL ", label)


func dispatch(view: View, host: Presentation, ref: Dictionary, action: Dictionary) -> void:
	answers.append(await view.run(host, ref, action))


func click(view: View, pos: Vector2, down: bool, code := MOUSE_BUTTON_LEFT) -> void:
	var event := InputEventMouseButton.new()
	event.position = pos
	event.button_index = code
	event.pressed = down
	view.request_input(event)


func esc(view: View) -> void:
	var event := InputEventKey.new()
	event.keycode = KEY_ESCAPE
	event.pressed = true
	view.request_input(event)


func run() -> void:
	var host := Presentation.new()
	root.add_child(host)
	host.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	host._catalog = Catalog.open(Paths.root())
	check(host._catalog != null and host._catalog.error == "", "real catalog")
	var view: View = host._ota_notice
	for scene: String in Sources.ROWS:
		var row: Dictionary = Sources.ROWS[scene]
		var id := "ota:%s:%d" % [scene, row.site]
		var ref := {"source":"OTA", "scene":scene, "step":id}
		var origin: Dictionary = {"system":"OTA", "source_sha256":row.tob, "site":{"coordinate":"TOB_FILE", "offset":row.site, "record_sha256":row.record}}
		var step := {"id":id, "origin":origin}
		var context := {"root":Paths.root(), "epoch":"probe", "visit_id":scene, "mode":"ordinary", "flags":{}}
		if row.gate != null:
			var blocked: Dictionary = Service.plan(ref,step,context)
			check(blocked.kind == "next" or (blocked.kind == "wait" and blocked.pending.get("show_notice") == false), scene+" no gate")
			context.flags[str(row.gate)] = 1
		var seen: Dictionary = context.duplicate(true)
		seen.flags[str(row.seen)] = 1
		var again: Dictionary = Service.plan(ref,step,seen)
		check(again.kind != "wait" or again.pending.get("show_notice") == false, scene+" already seen")
		var plan: Dictionary = Service.plan(ref,step,context)
		check(plan.kind == "wait", scene+" source plan")
		if row.stop_voice:
			plan.action.epoch = context.epoch
			plan.action.visit_id = context.visit_id
			context.pending_service = plan.pending
			var voice: Dictionary = await view.run(host,ref,plan.action)
			check(voice.get("status") == "stopped" and voice.get("physical_slot") == 6, scene+" original voice retired")
			plan = Service.finish(ref, step, context, voice)
			stopped += 1
		check(plan.kind == "wait" and plan.pending.stage == "modal", scene+" modal stage")
		plan.action.epoch = context.epoch
		plan.action.visit_id = context.visit_id
		context.pending_service = plan.pending
		var invalid := step.duplicate(true)
		invalid.origin.site.record_sha256 = "invalid"
		var rejected: Dictionary = await view.run(host,ref,invalid)
		check(rejected.status == "ota_notice_wrong_source", scene+" invalid origin")
		answers.clear()
		host._stop_sound("se:0")
		host._muted = checked == 1
		plan.action.args["se_enabled"] = checked != 2
		dispatch(view,host,ref,plan.action)
		if not view.active():
			print("SOURCE FAILED ",scene," ",answers)
			check(false, scene+" original asset validation")
			continue
		check(host._audio.has("se:0") == (not host._muted and plan.action.args.se_enabled), scene+" sound gate")
		check(not view._ready_for_input, scene+" fade gate")
		esc(view)
		check(view.active(),scene+" early escape")
		if checked == 0:
			view.set_paused(true)
			await create_timer(.2).timeout
			check(not view._ready_for_input and view.active(),scene+" pause fade")
			view.set_paused(false)
		await create_timer(.21).timeout
		check(view._ready_for_input, scene+" ready")
		var sheet := view._canvas.get_node("Card") as Control
		var label := sheet.get_node("Chapter") as Label
		var detail := sheet.get_node("Detail") as Label
		var lines := label.get_line_count()
		check(lines == (2 if scene == "34_1" else 1), scene+" exact visible lines")
		var normal := host.size
		host.size = Vector2(960, 720)
		var scaled := view._button.get_global_rect()
		check(view._inside(scaled.get_center()) and not view._inside(scaled.end + Vector2(1, 1)) and absf(scaled.size.x - 125.25) < 0.1, scene+" scaled hitbox")
		host.size = normal
		var target := view._button.get_global_rect().get_center()
		check(label.text.replace("\n","")+"\n"+detail.text == row.caption, scene+" full caption")
		check(label.size.x <= 505 and label.size.y <= 103 and label.get_rect().end.y < 277, scene+" text fits")
		check(sheet.get_global_rect().get_center().distance_to(host.get_global_rect().get_center()) <= 1. and view._inside(target), scene+" center")
		check(view._button.text == "知道了" and view._button.icon != null and sheet.get_node("Stationery").material != null, scene+" paper")
		var move := InputEventMouseMotion.new()
		move.position = target
		view.request_input(move)
		check(view._button.get_theme_stylebox("normal") == view._button_styles[1], scene+" hover")
		click(view,target,true)
		check(view._button.get_theme_stylebox("normal") == view._button_styles[2], scene+" pressed")
		view.set_paused(true)
		click(view,target,false)
		esc(view)
		view.set_paused(false)
		click(view,target,false)
		check(view.active() and answers.is_empty(),scene+" pause cancels gesture")
		click(view,Vector2.ZERO,true)
		click(view,target,false)
		click(view,target,true)
		click(view,Vector2.ZERO,false)
		check(view.active(),scene+" no drag activation")
		var status := "button_1"
		match checked % 3:
			0:
				click(view,target,true)
				click(view,target,false)
			1:
				status = "story_selector1"
				click(view,Vector2.ZERO,true,MOUSE_BUTTON_RIGHT)
				click(view,Vector2.ZERO,false,MOUSE_BUTTON_RIGHT)
			2:
				status = "bucket5"
				esc(view)
		check(answers.size() == 1 and not view.active(), scene+" once")
		if answers.size() != 1:
			view.cancel()
			continue
		var response: Dictionary = answers[0]
		check(response.input_intent == status and response.native_result == (1 if status=="button_1" else 0),scene+" return")
		var next: Dictionary = Service.finish(ref,step,context,response)
		check(next.kind == "next" and next.next_site == row.to, scene+" service accepted")
		print("OTA ",scene," result=",response.native_result," intent=",status," voice=",row.stop_voice," next=",next.get("next_site")," width=",label.size.x," lines=",lines)
		if checked == 0:
			answers.clear()
			dispatch(view,host,ref,plan.action)
			var busy: Dictionary = await view.run(host,ref,plan.action)
			check(not busy.ok and not busy.released, "no double dispatch")
			view.cancel()
			check(answers.size()==1 and not answers[0].ok and answers[0].native_result == -1, "superseded")
			var pieces := view._load_assets(host,ref,row.resources)
			pieces.images.erase("if_ok2")
			check(not view._draw_notice(row.caption,pieces.images), "missing original atlas rejected")
		checked += 1
	check(checked == 17 and stopped == 14 and host._has_issues.is_empty(),"17 sources and 14 voice stops")
	host.queue_free()
	await process_frame
	await process_frame
	print("OTA_TOTAL ", tests, " SOURCES ",checked," FAILURES ", failures)
	quit(0 if failures.is_empty() else 1)
