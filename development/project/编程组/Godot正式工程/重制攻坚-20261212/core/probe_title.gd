extends SceneTree
const H = preload("res://formal/ui/h12.gd")
func _init() -> void:
	call_deferred("_run")
func _run() -> void:
	var owner := Control.new()
	root.add_child(owner)
	var panel = load("res://formal/ui/title_panel.tscn").instantiate()
	owner.add_child(panel)
	await process_frame
	panel.startup_notice()
	await process_frame
	print("notice ",panel.startup_notice_active()," ",owner.size," ",root.get_visible_rect())
	panel.dismiss_startup_notice()
	panel.get_node("Artwork")._change_photo(1)
	panel.get_node("Artwork")._change_photo(1)
	panel.show_products()
	panel.show_menu()
	for b:Button in panel.get_node("Artwork/Menu").get_children():
		print(b.name, " ", b.size, " ",b.get_node("Ink").get_child(0).size)
	var leaf:=Control.new()
	owner.add_child(leaf)
	leaf.size=Vector2(1280,960)
	H.paper(leaf)
	H.heading(leaf,"系统设置","Configuration",func():pass,func():pass)
	for key:String in H.V.PATHS:
		assert(H.icon(key)!=null)
	for dim:Vector2i in [Vector2i(1280,960),Vector2i(1600,900)]:
		root.size=dim
		await process_frame
		print("dims ",root.size," extent ",root.get_visible_rect()," base ",owner.size," shift ",root.global_canvas_transform)
	await process_frame
	owner.queue_free()
	await create_timer(0.33).timeout
	quit()

