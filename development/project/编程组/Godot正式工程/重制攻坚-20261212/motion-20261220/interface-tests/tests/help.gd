extends RefCounted
## Exercise the real gallery and the real F1 help. Never call Motion.service().
## Only the personal profile with one authorised inventory flag enters this case.
const ID := "picture:800x600:edcd2d9f67370abbeba81f0b71ce86ff4d7b9b90b6bc589f8fd63df3422f2f35"
const DIGEST := "1bd3a6951c40dad9bedcd257d7e0ba03acdb65e051727ad5d418e420d54378e1"
const TAG := "cg:ai_07"
var p
var gallery
var events
var token:Dictionary
var trace_rows:Array=[]
var phase:=""

func _init(probe) -> void:
	p=probe
	gallery=p.game._ui.gallery

func opened() -> bool:
	return p.game._overlay==gallery and gallery.is_visible_in_tree() and gallery._tab=="cg" and p.mode()=="personal" and p.game.all_ages_enabled()

func permitted() -> bool:
	var item_count:=0
	for item:Dictionary in gallery._items:
		for row:Dictionary in item.variants:
			if row.id!=ID or row.label!="AI_07" or row.kind!="cg" or row.image.sha256!=DIGEST or row.routes!=["ai"]:return false
			if not gallery._allowed_card(row) or not gallery._resource_present(row):return false
			item_count+=1
	return item_count==1

func current() -> bool:
	if not opened() or not is_instance_valid(gallery._viewer):return false
	var v=gallery._viewer
	if not v.is_visible_in_tree() or v._warning.visible or v._items.size()!=1 or v._group!=0 or v._variant!=0:return false
	var variants:Array=v._items[0].variants
	if variants.size()!=1 or variants[0].id!=ID or variants[0].image.sha256!=DIGEST:return false
	return is_instance_valid(v._picture.texture) and v._picture.texture.get_size()==Vector2(800,600)

func state() -> Dictionary:
	var b:Dictionary=p.bridge.snapshot()
	var row:={"ms":p.elapsed(),"frame":p.frames,"phase":phase,"busy":p.game._progress_modes.busy,
		"scope":b.scope,"paused":b.paused,"bridge_active":b.active.events,"title":b.active.title,
		"generation":b.generation,"panel":p.sheet()!=null,"viewer":current()}
	if not is_instance_valid(events):return row
	row.active=events.active_count()
	row.live=events._live.size()
	row.events=str(events.get_instance_id())
	if not row.viewer:return row
	var v=gallery._viewer
	var pic:TextureRect=v._picture
	var rec:Dictionary=events._live.get(pic.get_instance_id(),{})
	var layer=pic.get_node_or_null("MotionEvent")
	row.picture=str(pic.get_instance_id())
	row.texture=str(pic.texture.get_instance_id())
	row.epoch=v._event_revision
	row.viewer_id=str(v.get_instance_id())
	row.time=rec.get("time",-1.0)
	row.id=rec.get("entry",{}).get("id","")
	if not is_instance_valid(layer):return row
	row.layer=str(layer.get_instance_id())
	row.matches=not rec.is_empty() and rec.image==pic.texture.get_instance_id() and rec.layer.get_ref()==layer and layer._mesh.texture==pic.texture
	row.visible=layer.is_visible_in_tree()
	var d:Dictionary=layer.details()
	row.eyes=d.eyes
	row.closure=float(d.channels[0].closure) if d.channels.size()>0 else -1.0
	return row

func trace() -> void:
	if not phase.is_empty() and not p.done:
		trace_rows.append(state())

func same(row:Dictionary,active:bool) -> bool:
	if not row.viewer or row.busy or row.scope!="gallery" or row.title!=0 or row.paused==active or row.panel==active:return false
	if row.get("id")!=TAG or not row.get("matches",false) or row.get("eyes")!=2 or row.live!=1:return false
	if row.active!=int(active) or row.bridge_active!=int(active) or row.visible!=active:return false
	for k:String in ["picture","texture","layer","epoch","events","generation","viewer_id"]:
		if token.get(k)!=row.get(k):return false
	return true

func at_card() -> bool:
	var view:Dictionary=gallery._cursor.get("cg",{})
	if view.get("filter")!="ai" or view.get("page")!=0 or gallery._items.size()<=7 or not permitted():return false
	var variants:Array=gallery._items[7].variants
	return variants.size()==1 and variants[0].id==ID and gallery._content.has_node("Card7")

func enter(tag:String) -> bool:
	p.current_target=tag+"_card"
	if not p.check("allowed_"+tag,opened() and at_card() and p.sheet()==null):return false
	var button:Button=gallery._content.get_node("Card7")
	if not p.check("card_title_"+tag,button.accessibility_name=="亚衣-8" and not button.disabled):return false
	await p.press(button)
	if not p.check("viewer_"+tag,await p.until(current,6500)):return false
	events=p.bridge._nodes.get("events")
	if not p.check("events_"+tag,is_instance_valid(events) and events.get_script().resource_path=="res://motion/events.gd"):return false
	if not p.check("live_"+tag,await p.until(func()->bool:return current() and events.active_count()==1,6500)):return false
	token=state()
	p.data.help.get_or_add("starts",[]).append(token)
	return p.check("bound_"+tag,same(token,true))

func eye_after(tag:String) -> bool:
	var until_ms:int=p.elapsed()+13000
	var peak:=0.0
	var opened_again:=false
	var hit_frame:=-1
	var hit_t:=0.0
	while p.elapsed()<until_ms:
		await RenderingServer.frame_post_draw
		var s:=state()
		if not p.check("continued_"+tag,same(s,true)):return false
		if s.closure>peak:
			peak=s.closure
			hit_frame=s.frame
			hit_t=s.time
		if peak>.74 and s.closure<.05:
			opened_again=true
			break
	p.data.help.get_or_add("eyes",[]).append([tag,peak,hit_frame,hit_t,opened_again])
	return p.check("blink_after_"+tag,opened_again and peak>.74)

func cycle(tag:String) -> bool:
	p.current_target="help_"+tag
	phase="before_"+tag
	await p.wait_s(.19)
	var pre:=state()
	if not p.check("before_"+tag,same(pre,true) and pre.time>token.time):return false
	phase="opening_"+tag
	await p.key(KEY_F1)
	if not p.check("help_shown_"+tag,await p.until(func()->bool:return p.sheet()!=null and p.sheet().is_visible_in_tree())):return false
	var first:=state()
	var panel=p.sheet()
	if not p.check("help_caption_"+tag,panel.card.get_node("Caption").text=="操作帮助" and panel.card.has_node("Close")):return false
	phase="paused_"+tag
	for i in 8:await RenderingServer.frame_post_draw
	var held:=state()
	var pair:={"method":tag,"before":pre,"first":first,"held":held}
	p.data.help.get_or_add("cycles",[]).append(pair)
	if not p.check("held_"+tag,same(first,false) and same(held,false) and first.time==held.time and held.closure==first.closure
		and first.time>=pre.time and first.time-pre.time<=.101):return false
	if tag=="escape":await p.snap("ai07_help")
	phase="closing_"+tag
	if tag=="escape":
		await p.key(KEY_ESCAPE)
	else:
		await p.press(panel.card.get_node("Close"))
	if not p.check("help_dismissed_"+tag,await p.until(func()->bool:return p.sheet()==null)):return false
	var back:=state()
	pair.back=back
	if not p.check("instant_"+tag,same(back,true) and back.time>=held.time and back.time-held.time<=.201):return false
	phase="after_"+tag
	var moved:bool=await p.until(func()->bool:
		var now:=state()
		return same(now,true) and now.time>held.time+.1,2300)
	pair.later=state()
	if not p.check("advancing_"+tag,moved and current() and same(pair.later,true)):return false
	return await eye_after(tag)

func leave(tag:String) -> bool:
	p.current_target="leave_"+tag
	phase="leaving_"+tag
	await p.key(KEY_ESCAPE)
	var gone:bool=await p.until(func()->bool:return opened() and not is_instance_valid(gallery._viewer) and events.active_count()==0 and events._live.is_empty())
	var after:=state()
	p.data.help.get_or_add("gone",[]).append(after)
	return p.check("detached_"+tag,gone and at_card() and after.active==0 and after.live==0 and not after.viewer and not after.panel and after.scope=="gallery")

func exercise() -> bool:
	if not await p.visual_title("auto","before_album"):return false
	p.current_target="album"
	if not p.check("seed_album",p.mode()=="personal" and p.game.all_ages_enabled() and p.game._session.profile().get("ot_flags",{}).get("249")==1):return false
	await p.press(p.nav(5))
	if not p.check("album",await p.until(opened,7000)):return false
	await p.wait_s(.45)
	if not p.check("one_allowed",permitted() and gallery._content.has_node("Filter_ai")):return false
	if p.grouped!=null and not await p.grouped.album_home():return false
	await p.press(gallery._content.get_node("Filter_ai"))
	await p.wait_s(.25)
	if not await enter("initial"):return false
	phase="first"
	p.snapshot("ai07_open")
	await p.snap("ai07_open")
	for tag:String in ["escape","click"]:
		if not await cycle(tag):return false
	if not p.check("still_ai07",current() and same(state(),true)):return false
	await p.snap("ai07_after")
	# First bindings can both start at 0. Compare with the live clock just before closing.
	var old:=state()
	p.data.help.before_close=old
	if not p.check("advanced_before_close",same(old,true) and old.time>token.time):return false
	if not await leave("first"):return false
	if not await enter("second"):return false
	if not p.check("new_layer",token.layer!=old.layer and token.picture!=old.picture and token.viewer_id!=old.viewer_id and
		token.time>=0.0 and token.time<=.101 and token.time<old.time):return false
	if not await leave("second"):return false
	phase="exit_album"
	await p.key(KEY_ESCAPE)
	if not p.check("album_closed",await p.until(p.menu,4000)):return false
	if not await p.visual_title("auto","help_return"):return false
	return p.check("retired",events.active_count()==0 and events._live.is_empty() and p.bridge.snapshot().scope=="title" and not p.game._playing)

func run() -> bool:
	p.data.help={"picture":ID,"sha256":DIGEST,"single_variant":true,"f1":int(KEY_F1),"key_name":OS.get_keycode_string(KEY_F1)}
	RenderingServer.frame_post_draw.connect(trace)
	var ok:=await exercise()
	RenderingServer.frame_post_draw.disconnect(trace)
	p.data.help.trace=trace_rows
	return ok
