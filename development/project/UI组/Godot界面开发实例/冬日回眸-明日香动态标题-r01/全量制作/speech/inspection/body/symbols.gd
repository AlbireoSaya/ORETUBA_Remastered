extends RefCounted
## Read the actual gallery-size screen only. No profile, attachment or material is changed here.
const Stage := preload("res://motion/actors/stage.gd")
const VIEW := Rect2(380,116,1032,774)
const STATIC := {"t":3.7,"voice":true,"mouth":0.46,"speech":0.87}
const TESTS := [
	["01","ai_01a","ai_01h",Rect2(581,386,56,64)],
	["02","ai_03b","ai_03h",Rect2(563,318,333,106)],
	["03","aki01","aki01h",Rect2(497,416,78,83)],
	["04","aki03","aki03h",Rect2(836,439,78,77)],
	["05","asu01g","extra_asu_032_v306",Rect2(540,365,76,79)],
	["06","asu01h","asu01f",Rect2(514,363,132,113)],
	["07","asu08g","asu08c",Rect2(542,344,70,86)],
	["08","asu02h","asu02f",Rect2(511,347,143,119)],
	["09","asu_b07l","asu_b22l",Rect2(446,417,199,157)],
	["10","asu_b09x","asu_b22x",Rect2(268,432,313,259)],
	["11","asu_b08l","asu_b19l",Rect2(485,436,96,98)],
	["12","asu_b08x","asu_b19x",Rect2(334,461,151,154)],
	["13","chi01","chi01c",Rect2(571,293,244,160)],
	["14","chi01f","chi01e",Rect2(571,174,279,279)],
	["15","cit01j","cit01f",Rect2(455,432,207,142)],
	["16","eri02","eri02c",Rect2(566,389,64,76)],
	["17","hiy02c","hiy02h",Rect2(616,407,60,57)],
	["18","hiy05b","hiy_e24s",Rect2(457,201,457,227)],
	["19","kob08a","kob08m",Rect2(527,414,74,76)],
	["20","mis01a","mis01c",Rect2(408,130,601,211)],
	["21","mis02b","mis02m",Rect2(408,130,601,284)],
	["22","mis03","mis03m",Rect2(584,364,69,92)],
	["23","miy02e","miy02m",Rect2(607,158,216,205)],
	["24","nar01a","nar01h",Rect2(568,415,302,95)],
	["25","nar02d","nar02c",Rect2(509,317,428,232)],
	["26","har01","har01c",Rect2(564,343,306,71)],
	["27","hiy01l","hiy01h",Rect2(512,333,416,128)],
	["28","hiy_e10l","hiy_e24l",Rect2(357,177,630,302)],
	["29","hiy_e10x","hiy_e24x",Rect2(161,122,974,462)],
	["30","kab01a","kab01g",Rect2(674,320,72,80)],
	["31","kin01","kin01h",Rect2(570,334,65,69)],
	["32","kin02a","kin02h",Rect2(802,350,84,75)],
	["33","kob03a","kob03m",Rect2(525,411,75,75)],
	["34","kob04a","kob04h",Rect2(591,430,58,73)],
	["35","kob04b","kob04m",Rect2(498,396,94,90)],
	["36","lr201","lr201c",Rect2(518,96,387,301)],
	["37","lr201d","lr201h",Rect2(542,71,371,331)],
	["38","min01c","min01j",Rect2(501,89,380,444)],
	["39","min01f","min01j",Rect2(731,89,103,224)],
	["40","min01d","min01l",Rect2(489,384,426,157)],
	["41","min01e","min01h",Rect2(735,137,110,180)],
	["42","miy03","miy03l",Rect2(769,157,90,97)],
	["43","miy04a","miy04l",Rect2(661,142,173,181)],
	["44","miy05a","miy05l",Rect2(735,281,90,97)],
	["45","nar03","nar03h",Rect2(518,333,397,160)],
	["46","nar04b","nar04c",Rect2(571,334,335,220)],
	["47","pon01a","pon01c",Rect2(481,405,499,131)],
	["48","pon01e","pon01k",Rect2(484,391,115,134)],
	["49","y0301a","y0301c",Rect2(576,191,89,92)],
	["50","yuu03a","yuu03k",Rect2(721,184,87,110)],
	["cx","chi01d","chi01h",Rect2(571,174,279,279)],
	["ao","asu02j","asu02c",Rect2(542,344,70,86)],
	["ho","hiy07c","hiy07h",Rect2(616,407,60,57)],
	["mc","mis01m","extra_mis_024",Rect2(408,130,601,284)],
	["na","extra_pre_nar01d","nar01c",Rect2(509,317,428,232)],
	["ex","hiy03b","extra_hiy_024_v64",Rect2(457,201,457,227)],
	["sh","miy07i","extra_miy_001_v112",Rect2(607,158,216,205)],
	["ctrl1","hiy05a","hiy_e08s",Rect2(541,184,358,271)],
	["ctrl2","ban01","ban01a",Rect2(541,184,358,271)],
	["ctrl3","yuu02a","yuu02m",Rect2(520,8,404,452)],
	["ctrl4","yuu02","yuu02c",Rect2(520,8,404,452)],
]
var _host: SceneTree
var _stage: Control
var _fail := []
var _saved := {}
var _states := []
var _case := ""
var _box := Rect2i()


func _tap(id: String, now: bool) -> void:
	_stage.select(_host.rows["portrait:"+id],now)
	_stage.tick(0.0,STATIC)


func _frame(tag: String, id: String, seconds: float, source: float, pure: bool) -> String:
	_stage.tick(seconds,STATIC)
	var data: Dictionary=_stage.snapshot()
	var expected:=1.0 if pure else smoothstep(0.0,0.230,source)
	if not data.ready or data.id!="portrait:"+id or data.pose_pending or absf(data.expression_mix-expected)>0.000001:
		_fail.append([_case,tag,id,data.id,data.expression_mix])
	await _host._frames()
	var name: String="symbol-"+_case+"-"+tag+".png"
	var file: String=_host.out+"/"+name
	var image: Image=_host.root.get_texture().get_image()
	if image.get_region(_box).save_png(file)!=OK:
		_fail.append(name)
	_saved[name]=FileAccess.get_sha256(file)
	var stamp: String=_host.stamp()
	_states.append([_case,tag,id,data.expression_mix,stamp])
	return stamp


func _check(direction: String, first: String, last: String) -> String:
	_tap(last,false)
	await _frame(direction+"000",last,0,0,false)
	await _frame(direction+"114",last,0.114,0.114,false)
	var middle:=await _frame(direction+"115",last,0.001,0.115,false)
	_tap(first,false)
	await _frame(direction+"back",first,0.0,0.115,false)
	_tap(last,false)
	await _host._frames()
	if _host.stamp()!=middle:
		_fail.append(_case+" "+direction+" double reverse")
	await _frame(direction+"116",last,0.001,0.116,false)
	return await _frame(direction+"230",last,0.114,0.23,true)


func run(host: SceneTree) -> Dictionary:
	_host=host
	_stage=Stage.new()
	host.root.add_child(_stage)
	_stage.scale=VIEW.size/Vector2(1440,1080)
	_stage.position=VIEW.position
	var tests: Dictionary={}
	for test: Array in TESTS:
		_case=test[0]
		var a: String=test[1]
		var b: String=test[2]
		var envelope: Rect2=test[3]
		_box=Rect2i(Rect2(VIEW.position+envelope.position*_stage.scale,envelope.size*_stage.scale).grow(12.0)).intersection(Rect2i(VIEW))
		tests[_case]=[a,b,_box.position.x,_box.position.y,_box.size.x,_box.size.y]
		_tap(a,true)
		var pa:=await _frame("a",a,0,0,true)
		var eb:=await _check("f",a,b)
		_tap(b,true)
		var pb:=await _frame("b",b,0,0,true)
		var ea:=await _check("r",b,a)
		if pa!=ea or pb!=eb:
			_fail.append(_case+" endpoint")
	var ref: WeakRef=weakref(_stage)
	_stage.queue_free()
	_stage=null
	await host._frames(3)
	if ref.get_ref() or _saved.size()!=14*TESTS.size() or tests.size()!=TESTS.size():
		_fail.append("cleanup or count")
	return {"ok":_fail.is_empty(),"errors":_fail,"failures":_fail,"saved":_saved,"states":_states,"tests":tests}
