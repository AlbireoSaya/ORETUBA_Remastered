extends SceneTree
const Notes=preload("res://formal/ui/h12_notes.gd")
var p
var note
var failures:=0
var checked:=0
var slots:Dictionary={}

func _initialize()->void:
	run.call_deferred()

func check(ok:bool,name:String)->bool:
	checked+=1
	if not ok:failures+=1
	print("E5 bookmark ", "PASS " if ok else "FAIL ", name)
	return ok

func ref()->String:
	var r:Dictionary=p._reference(p._state)
	return str(r.get("scene",""))+"/"+str(r.get("step",""))

func one()->bool:
	return p._story.find_children("ReadingNote","Control",false,false).size()==1 and p._story.get_node("ReadingNote")==note

func showing()->bool:
	return one() and note.is_visible_in_tree() and note.shown_at>=0 and note.get_node("Body").text==Notes.NOTES[Notes.BOKU]

func wait_for(step:String)->bool:
	var deadline:=Time.get_ticks_msec()+75000
	var last_skip:=-1000
	while Time.get_ticks_msec()<deadline:
		if p._state.get("kind")=="line":
			if ref()==step:return true
			if step.ends_with("/line-13"):break
			p._advance()
		elif p._presentation.movie_active() and Time.get_ticks_msec()-last_skip>500:
			p._presentation.skip_movie("player_skip")
			last_skip=Time.get_ticks_msec()
		elif p._state.get("kind") in ["blocked","end","choice"]:break
		await process_frame
	print("E5 stop ",p._state.get("kind")," at ",ref())
	return false

func write(number:int)->bool:
	var key=p.Storage.slot_key(number)
	var book=p._bookmark()
	var result=p._write_slot(key,book)
	var read:Dictionary=p._read_slot(key)
	var saved=read.get("payload",{}).get("bookmark",{})
	slots[number]=read
	return check(result.status=="saved" and p._valid_bookmark(saved) and saved.runtime.reference==book.runtime.reference and not saved.has("reading_note"),"slot "+str(number)+" real write/read "+ref())

func restore(number:int)->bool:
	var key=p.Storage.slot_key(number)
	var read:Dictionary=p._read_slot(key)
	var saved:Dictionary=read.get("payload",{}).get("bookmark",{})
	var ok:bool=p._restore_slot(key,read)
	if not ok:print("E5 load result ",p._slot_note.text)
	return check(ok and ref()=="s01_01a.sob/line-"+str(number) and p._state.kind=="line" and p._playing and p._dialogue.is_visible_in_tree() and saved.runtime.reference==slots[number].payload.bookmark.runtime.reference,"slot "+str(number)+" restore "+ref())

func run()->void:
	if DisplayServer.get_name()!="headless" or not ProjectSettings.globalize_path("user://").replace(String.chr(92),"/").contains("/翼重制攻坚-20261212/E5/title/light/"):
		quit(6)
		return
	Engine.max_fps=120
	p=load("res://formal/player.tscn").instantiate()
	root.add_child(p)
	current_scene=p
	await p.ready_to_play
	await process_frame
	if not check(p._available and p._ensure_full_presentation() and p.Storage.active_mode()=="personal","ready private personal domain"):
		quit(1)
		return
	p._ui.values["dialogue_notes"]=true
	p._ui.values["reduce_motion"]=false
	p._ui.reader.apply()
	note=p._story.get_node("ReadingNote")
	p._title.get_node("Artwork/Menu/Button1").pressed.emit()
	if not check(await wait_for("s01_01a.sob/line-13"),"actual opening"):
		quit(1)
		return
	if not check(await wait_for("s01_01a.sob/line-17") and showing(),"fifth with note"):
		quit(1)
		return
	var first:int=note.shown_at
	if not write(17):quit(1);return
	if not check(await wait_for("s01_01a.sob/line-19") and p._ui.actions._hint=="" and note.shown_at==first and showing(),"advance keeps first note over sixth"):
		quit(1)
		return
	if not write(19):quit(1);return
	if not restore(19):quit(1);return
	await process_frame
	check(one() and not note.visible and note.shown_at==-1 and p._ui.actions._hint.is_empty(),"unannotated load clears lingering note")
	if not restore(17):quit(1);return
	var previous:int=note.shown_at
	check(showing() and previous>first,"annotated load starts fresh on one node")
	while Time.get_ticks_msec()<previous+1250:await process_frame
	if not restore(19):quit(1);return
	check(one() and not note.visible and note.shown_at==-1,"second unannotated load clears again")
	if not restore(17):quit(1);return
	var fresh:int=note.shown_at
	check(showing() and fresh>=previous+1250 and fresh<previous+3000,"second annotated load resets clock before old deadline")
	while Time.get_ticks_msec()<previous+3200:await process_frame
	print("E5 clocks ",first," ",previous," ",fresh," at stale deadline ",Time.get_ticks_msec())
	check(showing() and note.shown_at==fresh and note.modulate.a>.98 and Time.get_ticks_msec()-fresh<2650,"old timeout cannot remove fresh note")
	while note.is_visible_in_tree() and Time.get_ticks_msec()-fresh<4000:await process_frame
	var lifetime:=Time.get_ticks_msec()-fresh
	check(one() and not note.visible and note.shown_at==-1 and lifetime>=3000 and lifetime<3250 and ref()=="s01_01a.sob/line-17","fresh note expires independently "+str(lifetime)+"ms")
	var loaded=slots[17].payload.bookmark
	check(p._restore_bookmark(loaded,false) and showing() and ref()=="s01_01a.sob/line-17","direct _restore_bookmark with note")
	check(p._restore_bookmark(slots[19].payload.bookmark,false) and one() and not note.visible and note.shown_at==-1 and ref()=="s01_01a.sob/line-19","direct _restore_bookmark without note")
	print("E5 bookmark done ",checked," failures ",failures)
	quit(1 if failures else 0)
