extends RefCounted
## One launch per initial profile. All state changes after login use the actual controls.
const NX:=64
const NY:=48
const COMPARE:={"display":"boot","choices":"display","ai07_help":"ai07_open","ai07_after":"ai07_help",
	"all_progress":"choices","own_progress":"all_progress","native_view":"native_title","win1080_view":"win1080_title",
	"win1080_choices":"win1080_settings","win960_choices":"win960_settings","win800_choices":"win800_settings",
	"win1080_title":"win1080_choices","win960_title":"win960_choices","win800_title":"win800_choices",
	"view_final":"fullscreen","products_final":"view_final","raw_static":"raw_active","raw_return":"raw_static",
	"quit_key":"quit_ready","quit_key_back":"quit_key","quit_click":"quit_key_back","quit_click_back":"quit_click"}
var p
var samples:Dictionary={}

func _init(probe) -> void:
	p=probe

func measure(label:String) -> void:
	var img:Image=p.get_window().get_texture().get_image()
	if not p.check("frame_"+label,img!=null and not img.is_empty() and img.get_size()==p.get_window().size and not p.data.pixels.has(label)):return
	var values:=PackedByteArray()
	values.resize(NX*NY*3)
	var used:=0
	var low:=255
	var high:=0
	for y in NY:
		for x in NX:
			var c:=img.get_pixel(int((x+.5)*img.get_width()/NX),int((y+.5)*img.get_height()/NY))
			values[used]=c.r8
			values[used+1]=c.g8
			values[used+2]=c.b8
			used+=3
			low=mini(low,c.g8)
			high=maxi(high,c.g8)
	var h:=HashingContext.new()
	h.start(HashingContext.HASH_SHA256)
	h.update(values)
	var ref:String=COMPARE.get(label,"")
	var changed:=0
	var total:=0
	if not ref.is_empty():
		if not p.check("reference_"+label,samples.has(ref)):return
		var other:PackedByteArray=samples[ref]
		for i in range(0,used,3):
			var d:=absi(values[i]-other[i])+absi(values[i+1]-other[i+1])+absi(values[i+2]-other[i+2])
			if d>12:changed+=1
			total+=d
	var t=p.bridge.get_node_or_null("title") if is_instance_valid(p.bridge) else null
	p.data.pixels[label]={"ms":p.elapsed(),"frame":p.frames,"size":[img.get_width(),img.get_height()],
		"grid":[NX,NY],"sha256":h.finish().hex_encode(),"green_span":high-low,"reference":ref,"changed":changed,
		"l1":total,"title":p.painting(),"clock":t.snapshot().clock if is_instance_valid(t) else 0.0}
	p.check("contrast_"+label,high-low>=8 and (ref.is_empty() or changed>0))
	if label in COMPARE.values():samples[label]=values

func album_home() -> bool:
	var base:Dictionary=p.bridge.snapshot()
	p.snapshot("gallery_cover")
	p.current_target="home_help"
	await p.key(KEY_F1)
	if not p.check("home_open",await p.until(func()->bool:return p.sheet()!=null and p.sheet().is_visible_in_tree())):return false
	await p.wait_s(.21)
	p.snapshot("gallery_help")
	var active:Dictionary=p.bridge.snapshot()
	if not p.check("home_help_title",p.sheet().card.get_node("Caption").text=="操作帮助" and p.game._overlay==p.game._ui.gallery):return false
	await p.key(KEY_ESCAPE)
	if not p.check("home_close",await p.until(func()->bool:return p.sheet()==null and p.game._overlay==p.game._ui.gallery)):return false
	await p.wait_s(.21)
	p.snapshot("gallery_after_help")
	var after:Dictionary=p.bridge.snapshot()
	for b:Dictionary in [base,active,after]:
		if not p.check("home_scope",b.scope=="gallery" and b.generation==base.generation and b.title_id=="" and b.active.title==0 and b.active.events==0):return false
	return p.check("home_restore",not base.paused and active.paused and not after.paused and p.painting().is_empty())

func valid_history() -> bool:
	if not await p.dismiss_list("initial","esc"):return false
	if not await p.domains():return false
	if not await p.open_settings("legal_again"):return false
	if not await p.open_list("legal_again"):return false
	if not await p.select_from_list("mis74a","legal_secondary"):return false
	if not await p.close_settings("legal"):return false
	if not await p.visual_title("mis74a","misaki-old_repeat"):return false
	return await p.prelude("mis74a")

func no_claim() -> bool:
	if not await p.dismiss_list("initial","esc"):return false
	if not await p.close_settings("denied"):return false
	if not await p.visual_title("auto","denied"):return false
	if not await p.open_settings("access"):return false
	p.game.progress_mode_changed.connect(p.switch_signal)
	if not await p.switch_domain("cleared","to_clear",true):return false
	if not await p.visual_title("auto","cleared"):return false
	if not await p.open_settings("start_sizes"):return false
	if not await p.quality("high","start_high"):return false
	if not await p.open_list("clear_choose"):return false
	if not await p.select_from_list("hiy09","clear_choose"):return false
	if not await p.close_settings("full"):return false
	if not await p.visual_title("hiy09","native_granted"):return false
	await p.snap("native_title")
	if not await p.hiy09_pair("native"):return false
	if not await p.open_settings("resize"):return false
	if not await p.sizes():return false
	if not p.check("grant_for_map",p.painting()=="asu21" and p.mode()=="cleared" and p.game._ui.values.motion_title=="asu21"):return false
	var flow=load("res://flow_probe.gd").new(p)
	if not await flow.run(true):return false
	p.data.domain_observed={"busy_signals":p.signal_busy,"busy_frames":p.busy_frames}
	if not await p.open_settings("denied_after"):return false
	if not p.verify_ui("denied_after",p.spec.quality,p.spec.title,true):return false
	if not await p.open_list("denied_after"):return false
	if not await p.dismiss_list("denied_after","right"):return false
	return await p.close_settings("denied_after")

func exercise() -> bool:
	match p.which:
		"gallery-help":
			if not await p.dismiss_list("initial","esc"):return false
			if not await p.close_settings("help"):return false
			var check_help=load("res://help_probe.gd").new(p)
			return await check_help.run()
		"misaki-old":return await valid_history()
		"misaki-denied":return await no_claim()
	return false
