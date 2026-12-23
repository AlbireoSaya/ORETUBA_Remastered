extends RefCounted
## All comparisons use live RGB8 at the same authored instant.
const Stage := preload("res://motion/actors/stage.gd")
const IDS := "lr201 lr201d lr201f lr201g lr201h lr201i chi01 chi01d chi01e chi01f chi01g chi01h men01 men02 men02a men02b asu02j"
const WALK := "lr201d chi01h men02 lr201i chi01 lr201 chi01d men01 men02b asu02j chi01f lr201h"
const SAME := ["lr201d lr201h lr201d lr201h","lr201f lr201g lr201i lr201f",
	"chi01d chi01e chi01h chi01d chi01g","men02 men02a men02 men02b"]

var _h: SceneTree
var _stage: Control
var _errors := []
var _ref := {}
var _checks := []
var _original := false


func _tick(delta: float, raw := false) -> void:
	_original=raw
	_stage.tick(delta,{"t":0.85,"mouth":0.46,"voice":true,"speech":0.87,"original":raw})


func _pick(code: String, now := false) -> void:
	_stage.select(_h.rows["portrait:"+code],now)


func _require(value: bool, label: String) -> void:
	if not value:
		_errors.append(label)


func _pixels() -> Array:
	await _h._frames()
	var image: Image = _h.root.get_texture().get_image()
	var ctx := HashingContext.new()
	ctx.start(HashingContext.HASH_SHA256)
	for region in [Rect2i(0,0,1440,92),Rect2i(0,800,1440,280)]:
		ctx.update(image.get_region(region).get_data())
	return [_h.stamp(),ctx.finish().hex_encode()]


func _check(code: String, label: String, partial := false) -> void:
	var key := code+("-orig" if _original else "")
	var frame := await _pixels()
	var s: Dictionary = _stage.snapshot()
	var slot: Variant = _stage._slots[0]
	var tips := []
	for name: String in slot._crowns:
		if slot._crowns[name].is_visible_in_tree():
			tips.append(name)
	var want := []
	if not _original:
		if code in ["lr201d","lr201f","lr201g","lr201h","lr201i"]:
			want.append("portrait:lr201")
		if code in ["chi01d","chi01e","chi01f","chi01g","chi01h"]:
			want.append("portrait:chi01")
	if _original and slot._shown.facial:
		_require(slot._shown._raw.visible and not slot._shown._sprite.visible and
			slot._shown._raw.texture==slot._shown._sprite.texture,key+" raw source")
	var title := label+" "+key
	_require(s.ready and s.id=="portrait:"+code and s.original==_original,title+" id")
	_require(tips==want and slot._crowns.size()<=2,title+" tip")
	_require(frame[int(partial)]==_ref[key][int(partial)],title+" pixels")
	if partial:
		_require(s.expression_mix>0.0 and s.expression_mix<1.0 and not s.pose_pending,title+" age")
	_checks.append([label,key,frame[0],frame[1],s.pose_pending,s.expression_mix,tips])


func run(host: SceneTree) -> Dictionary:
	_h=host
	await host._frames()
	var empty: String=host.stamp()
	_stage=Stage.new()
	host.root.add_child(_stage)
	for code: String in IDS.split(" "):
		_pick(code,true)
		_tick(0.0)
		_ref[code]=await _pixels()
		_tick(0.0,true)
		_ref[code+"-orig"]=await _pixels()
		await _check(code,"raw")
		_tick(0.0)
		await _check(code,"restore")
	var path := WALK.split(" ")
	_pick(path[0],true)
	_tick(0.0)
	for i in range(1,path.size()):
		var a: String=path[i-1]
		var b: String=path[i]
		_pick(b)
		_tick(1.0/60.0)
		await _check(a,"step1>"+b)
		_tick(0.0,true)
		await _check(a,"paused F2>"+b)
		_tick(7.0/60.0)
		await _check(a,"step8>"+b)
		_require(_stage.snapshot().pose_pending,"pending "+b)
		_tick(1.0/60.0)
		await _check(b,"step9")
		_require(not _stage.snapshot().pose_pending,"settled "+b)
	for chain: String in SAME:
		var sequence := chain.split(" ")
		_pick(sequence[0],true)
		_tick(0.0)
		for i in range(1,sequence.size()):
			var code: String=sequence[i]
			_pick(code)
			_tick(0.184/pow(2.0,i))
			await _check(code,"chain",true)
			_tick(0.0,true)
			await _check(code,"chain F2")
			_tick(0.0)
			await _check(code,"chain restored",true)
		_tick(0.230)
		await _check(sequence[-1],"settled")
	_pick("chi01d",true)
	_tick(0.0)
	_pick("lr201d")
	_tick(0.121)
	_pick("men02")
	_tick(0.102)
	await _check("chi01d","supersede")
	_pick("chi01d")
	_tick(0.3)
	await _check("chi01d","cancel")
	_pick("lr201f")
	_tick(0.141)
	var refs := [weakref(_stage._slots[0])]
	for tip: Sprite2D in _stage._slots[0]._crowns.values():
		refs.append(weakref(tip))
	_stage.clear_slot(0)
	await host._frames(3)
	_require(not _stage.snapshot().ready and host.stamp()==empty,"leave blank")
	for ref: WeakRef in refs:
		_require(not ref.get_ref(),"retained child on exit")
	_pick("asu02j",true)
	_tick(0.0)
	await _check("asu02j","reenter")
	_require(_stage._slots[0]._crowns.is_empty(),"inherited tips")
	_pick("lr201h",true)
	_tick(0.0)
	_pick("chi01e")
	_tick(0.083)
	var old: WeakRef=weakref(_stage)
	_stage.queue_free()
	_stage=null
	await host._frames(3)
	_require(not old.get_ref() and host.stamp()==empty,"release pending")
	return {"ok":_errors.is_empty(),"errors":_errors,"failures":_errors,"empty":empty,
		"references":_ref,"checks":_checks,"released":refs.size(),"cross":path.size()-1}
