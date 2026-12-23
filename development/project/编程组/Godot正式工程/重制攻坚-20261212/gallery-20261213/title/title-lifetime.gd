extends SceneTree

var failures:=0

func _initialize()->void:
	run.call_deferred()

func check(ok:bool,what:String)->void:
	if not ok:failures+=1
	print("Title lifetime ", "PASS " if ok else "FAIL ",what)

func measures(t,where:String)->void:
	var paper=t.get_node("Card/Paper")
	var back=t.get_node("Card/Actions/Back")
	var rows=t.get_node("Card/Products")
	var keys=[]
	for b in rows.get_children():
		keys.append(b.get_meta("product_id"))
	print("Title geometry ",where," ",paper.get_global_rect()," ",rows.get_global_rect()," ",back.get_global_rect()," ",keys)
	check(t._sheet==paper and paper.get_global_rect()==Rect2(42,249,625,462) and rows.get_global_rect()==Rect2(81,422,548,124) and back.get_global_rect().position==Vector2(81,570),where+" paper and rows")
	check(keys==["main","prelude-intake"] and rows.get_child(0).has_focus() and rows.is_visible_in_tree(),where+" focus and products")

func run()->void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace(String.chr(92),"/").contains("/翼重制攻坚-20261212/E5/title/light/"):
		quit(6)
		return
	Engine.max_fps=120
	var scene=load("res://formal/title_startup.tscn")
	var startup=scene.instantiate()
	var t=startup.get_node("Title")
	var placeholder=t.duplicate()
	var original=placeholder._sheet
	check(original==null,"unmounted placeholder has no sheet")
	placeholder.free()
	check(not is_instance_valid(original),"placeholder free leaves no live sheet")
	if is_instance_valid(original):original.free()
	var before=Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)
	for i in 8:
		var temp=t.duplicate()
		temp.free()
	var after=Performance.get_monitor(Performance.OBJECT_ORPHAN_NODE_COUNT)
	print("Title lifetime orphan count ",before," ",after)
	check(before==after,"repeated placeholder free")
	t.set_products(t.read_early_products(),false)
	check(t._sheet==null and t.has_product("main"),"set products before _ready")
	root.add_child(startup)
	var paper=t._sheet
	check(is_instance_valid(paper) and t.get_node("Card/Paper")==paper and t.startup_notice_active(),"mounted splash and sheet")
	t.dismiss_startup_notice()
	t.show_products()
	await process_frame
	await process_frame
	measures(t,"early")
	var deadline=Time.get_ticks_msec()+80000
	while (current_scene==null or current_scene==startup) and Time.get_ticks_msec()<deadline:
		await process_frame
	var p=current_scene
	if p==null or p==startup:
		print("Title lifetime FAIL missing player")
		quit(1)
		return
	if not p._title_data_initialized:await p.ready_to_play
	await process_frame
	await process_frame
	check(p._title==t and p._title._sheet==paper and p._available and p._title.get_node("Card").find_children("Paper","ColorRect",false,false).size()==1,"handoff same panel and sheet")
	measures(t,"ready")
	t.get_node("Card/Actions/Back").pressed.emit()
	await process_frame
	check(t.get_node("Artwork").is_visible_in_tree() and t.get_node("Artwork/Menu/Button1").has_focus(),"menu return")
	t.show_products()
	await process_frame
	await process_frame
	measures(t,"reopened")
	print("Title lifetime done failures ",failures)
	quit(1 if failures else 0)
