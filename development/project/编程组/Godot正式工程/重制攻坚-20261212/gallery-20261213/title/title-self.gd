extends SceneTree
var fail := 0

func _initialize()->void:
	run.call_deferred()

func check(ok:bool,what:String)->void:
	if not ok:fail+=1
	print("E5 ", "PASS " if ok else "FAIL ",what)

func geometry(title,where:String)->void:
	var card=title.get_node("Card")
	var products=card.get_node("Products")
	var paper=card.get_node("Paper").get_global_rect()
	var back=card.get_node("Actions/Back").get_global_rect()
	var keys=[]
	var good=paper.encloses(back)
	var last=0.
	for b in products.get_children():
		keys.append(b.get_meta("product_id",""))
		good=good and paper.encloses(b.get_global_rect()) and b.get_global_rect().position.y>=last
		last=b.get_global_rect().end.y
	print("E5 bounds ",where," paper ",paper," back ",back," end ",last," ids ",keys)
	check(good and keys==["main","prelude-intake"] and back.position.y-last>=16 and back.position.y-last<36 and not title.has_product("replay"),where+" no dead row")
	check(products.get_child(0).has_focus(),where+" first focus")

func run()->void:
	var p=load("res://formal/player.tscn").instantiate()
	root.add_child(p)
	var t=p._title
	var initial=t.read_early_products()
	t.show_products()
	await process_frame
	await process_frame
	geometry(t,"early")
	var legacy=initial.duplicate()
	legacy.append({"id":"replay","label":"old"})
	t.set_products(legacy,false)
	check(not t.has_product("replay"),"filter stale entry")
	p._title_product_requested("replay")
	if not p._title_data_initialized:await p.ready_to_play
	await process_frame
	await process_frame
	check(p._available and not p._playing and p._pending_title_product.is_empty(),"stale startup")
	t.show_products()
	await process_frame
	await process_frame
	geometry(t,"ready")
	t.product_selected.emit("replay")
	check(not p._playing and p._overlay==null,"stale product signal")
	t.get_node("Card/Actions/Back").pressed.emit()
	await process_frame
	check(t.get_node("Artwork").is_visible_in_tree() and t.get_node("Artwork/Menu/Button1").has_focus(),"back")
	var gallery=p._ui.gallery
	t.get_node("Artwork/Menu/Button5").pressed.emit()
	await process_frame
	check(p._overlay==gallery and gallery.is_visible_in_tree(),"gallery")
	p._close_overlay()
	p._all_ages=true
	check(p.age_recall_locked("recall:OT:s03_24.sob") and p.age_recall_locked("unknown"),"safe allowlist")
	p._all_ages=false
	p._session.set_age_rating(p._age_rating,false)
	p._playing=true
	p._title.hide()
	p._story.show()
	p._current_product="main"
	var skip={"command":"ot.chapter01_scskip","args":{"chapter_pc":368}}
	p._state={"kind":"action","source":"OT","scene":"s01_01a.sob","action":skip}
	p._show_chapter_skip("fake",skip)
	await process_frame
	await process_frame
	var rows=p._choice_rows
	check(rows.get_child_count()==2 and rows.get_child(1).has_focus() and p._choice.is_visible_in_tree() and p._choice.get_node("StoryPaper").visible and p._choice.get_global_rect().encloses(p._choice.get_node("Prompt").get_global_rect()),"read skip and default")
	p._set_choice_layout(true)
	check(not p._choice.has_node("StoryPaper") and p._choice.get_rect()==Rect2(0,88,1280,541),"normal choice restored")
	p._choice.hide()
	p._chapter_skip_menu={}
	p._present({"kind":"gallery","scene":"gallery.sob","token":"stale"})
	check(p._playing and p._state.kind=="action" and not p._choice.visible,"ignore unrelated old receipt")
	var receipt=p._session.open_ot_replay_gallery(0,7,true)
	check(receipt.get("kind")=="gallery" and receipt.get("slots",[]).size()==12,"real OT menu API")
	p._present(receipt)
	await process_frame
	check(not p._playing and p._overlay==gallery and gallery.is_visible_in_tree() and gallery._tab=="recall" and not p._session.replay_projection_active() and not p._choice.is_visible_in_tree(),"legacy OT receipt exits to recall")
	p._close_overlay()
	check(not p.has_method("_show_replay_gallery") and not p.has_method("_start_replay_gallery"),"old UI removed")
	print("E5 done ",fail)
	quit(1 if fail else 0)
