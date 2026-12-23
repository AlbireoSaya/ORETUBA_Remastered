extends SceneTree
const Flow := preload("res://flowchart/flow_screen.gd")
const UI := preload("res://flowchart/flow_ui.gd")
const Archive := preload("res://gallery/gallery.gd")
const H := preload("res://formal/ui/h12.gd")
var checks := 0
var errors := 0

func _initialize() -> void:
	run.call_deferred()

func page_catalog() -> Array:
	var pages := []
	for key in Flow.ROUTES:
		pages.append({"id":key,"label":Archive.L.NAMES.get(key,key)})
	return pages

func check(passed: bool, msg: String) -> void:
	checks += 1
	if not passed:
		print("FAIL ",msg)
		errors += 1

func accent(btn: Button, current: bool, shelf: bool) -> void:
	var key := str(btn.name)
	var focus: StyleBoxFlat = btn.get_theme_stylebox("focus")
	check(not focus.draw_center and focus.border_width_left==3 and focus.expand_margin_left==3,key+" focus")
	check(btn.get_meta("ui_tone","")=="page",key+" page tone")
	for state in ["normal","hover","pressed","hover_pressed","disabled"]:
		var skin: StyleBoxFlat = btn.get_theme_stylebox(state)
		check(skin.border_width_left==(5 if current else 0) and skin.border_width_top==0 and skin.border_width_bottom==0 and skin.border_width_right==0,key+" spine "+state)
		if current:
			check(skin.bg_color==H.DEEP and skin.border_color==Color("#bb4653") and
				skin.corner_radius_top_left==0 and skin.corner_radius_bottom_left==0 and
				skin.expand_margin_top==0 and skin.expand_margin_bottom==0 and skin.expand_margin_left==0,key+" shared edges "+state)
	var rules := []
	var has_text := false
	var has_art := false
	for node: Control in btn.get_children():
		if node is Label and node.text == btn.accessibility_name:
			has_text = true
		if node is TextureRect:
			has_art = true
		if node is Panel:
			check(false,key+" detached strip")
		if not node.draw.get_connections().is_empty():
			rules.append(node)
			check(node.mouse_filter==Control.MOUSE_FILTER_IGNORE,key+" rules ignore input")
	check(has_text and has_art,key+" caption + artwork")
	check(rules.size()==(4 if current else (1 if shelf else 0)),key+" rule count")
	if current and rules.size()==4:
		var gap := 5. if shelf else 4.
		check(rules[0].position==Vector2(5+gap,gap) and is_equal_approx(rules[0].size.x,btn.size.x-gap*2.-5.)
			and is_equal_approx(rules[1].position.y,btn.size.y-gap)
			and is_equal_approx(rules[2].size.y,btn.size.y-gap*2.)
			and is_equal_approx(rules[3].position.x,btn.size.x-gap),key+" rules inside")
	if current:
		print("selected ",key," rect ",btn.get_rect()," focus ",btn.has_focus())
		check(btn.has_focus(),key+" active focus")

func run() -> void:
	H.reduced = true
	var flow := Flow.new()
	root.add_child(flow)
	flow._provider = self
	flow._build_routes()
	flow.show()
	await process_frame
	check(flow._route_buttons.size()==9,"nine flow rows")
	for route in Flow.ROUTES:
		var b: Button = flow._route_buttons[route]
		var focus := b.get_theme_stylebox("focus") as StyleBoxFlat
		var n := b.draw.get_connections().size()
		var icon := b.get_child(0)
		for active in [true,false,true]:
			UI.route_style(b,active)
			if active:
				b.grab_focus()
			await process_frame
			check(b.draw.get_connections().size()==n+1,route+" one draw handler")
			check(b.get_meta("selected")==active and b.get_meta("ui_tone")=="page",route+" selected state")
			check(b.get_node("Caption").get_theme_color("font_color")==(Color.WHITE if active else H.INK),route+" caption")
			check(b.get_theme_stylebox("focus")==focus and not focus.draw_center and b.has_focus(),route+" focus")
			check(b.size==Vector2(235,60) and icon is TextureRect and icon.position.x>9,route+" image within row")
		print("route ",route," rect ",b.get_rect())
		UI.route_style(b,false)
	for key in ["Hero_asuka","Entry_common","QuickJump","QuickMore","GuideOff","Guide","ReturnButton","Close"]:
		var node := UI.button(flow,flow,key,key,Rect2(0,0,100,44),func():pass)
		var expected: String = {"Guide":"guide","ReturnButton":"back","Close":"close"}.get(key,"page")
		check(node.get_meta("ui_tone","")==expected,key+" tone")
	flow.free()
	var gallery := Archive.new()
	root.add_child(gallery)
	gallery.configure_access({},"cleared",Callable())
	gallery.configure_catalog([],Callable(),Callable())
	# The real gallery builds its own controls. Use no saves or CG rows.
	for tab in ["cg","recall","shelf"]:
		gallery.select_entry(tab,"asuka")
		gallery.open_gallery()
		await process_frame
		await process_frame
		if tab=="recall":
			gallery._filter("asuka")
			await process_frame
			await process_frame
		for pick in ["asuka","kyo"]:
			if pick=="kyo":
				# New nodes may receive a numeric suffix while their previous
				# instance waits in the deletion queue during a refresh.
				for node in gallery._content.get_children():
					if node is Button and node.accessibility_name==Archive.L.NAMES[pick]:
						node.pressed.emit()
						break
				await process_frame
				await process_frame
			var sides := 0
			for child in gallery._content.get_children():
				if not child is Button or not str(child.name).begins_with("Ending_" if tab=="shelf" else "Filter_"):
					continue
				sides += 1
				accent(child,child.accessibility_name==Archive.L.NAMES[pick],tab=="shelf")
			check(sides=={"cg":11,"recall":9,"shelf":7}[tab],tab+" row count")
		gallery.close()
		await process_frame
	gallery.free()
	await process_frame
	print("RAIL ",checks-errors,"/",checks)
	quit(1 if errors else 0)
