extends RefCounted
## Same outer, upper and lower screen areas on all four playbacks at moving t.
const Stage:=preload("res://motion/actors/stage.gd")
const PAIRS:=[["c14x","c03x"],["c14x","c12x"],["c15x","c01x"],["c15x","c16x"],["e14x","e10x"]]
const VIEW:=Rect2(380,116,1032,774)
const PROTECTED:=[
	Rect2i(380,116,1032,17), # upper hair
	Rect2i(380,133,177,417), # left hair
	Rect2i(1098,133,314,417), # right hair
	Rect2i(380,550,1032,106), # collar
	Rect2i(380,656,1032,234), # shoulders, sleeve and arm
]
const FACE:=Rect2i(557,133,541,417)
const STEPS:=[0,114,115,116,230]
const MOUTH:=[0.03,0.73,0.96,0.59,0.17]
const LEAD:="portrait:hiy_"
var _host: SceneTree
var _stage: Stage
var _errors:=[]
var _records:=[]
var _counts:=[]
var _pure_differences:=[]
var _speaking:=0


func _expect(test: bool, msg: String) -> void:
	if not test and _errors.size()<32:
		_errors.append(msg)


func _capture(a: String, b: String) -> Array:
	var rows: Array=[]
	_stage.select(_host.rows[LEAD+a],true)
	_stage.tick(0.0,{"t":3.7,"speech":1.0,"voice":true,"mouth":MOUTH[0]})
	if a!=b:
		_stage.select(_host.rows[LEAD+b])
	var prev:=0
	for i in STEPS.size():
		var ms: int=STEPS[i]
		var dt: float=(ms-prev)*0.001
		prev=ms
		_stage.tick(dt,{"t":3.7+ms*0.001,"speech":1.0,"voice":true,"mouth":MOUTH[i]})
		var state:=_stage.snapshot()
		var blend:=1.0 if a==b else smoothstep(0.0,0.230,ms*0.001)
		_expect(state.ready and state.id==LEAD+b and not state.pose_pending and absf(state.expression_mix-blend)<0.000001,a+b+" expression")
		for drawing in [_stage._slots[0]._shown,_stage._slots[0]._prior]:
			if not drawing:
				continue
			var face: Dictionary=drawing.face.snapshot()
			if face.get("can_speak",false):
				_expect(absf(face.mouth-MOUTH[i])<0.000001 and face.speech==1.0,a+b+" voice")
				_speaking+=1
		await _host._frames()
		var im: Image=_host.root.get_texture().get_image()
		im.convert(Image.FORMAT_RGB8)
		var hashes: Array=[]
		for area: Rect2i in PROTECTED:
			var ctx:=HashingContext.new()
			ctx.start(HashingContext.HASH_SHA256)
			ctx.update(im.get_region(area).get_data())
			hashes.append(ctx.finish().hex_encode())
		_records.append([a,b,ms,state.t,state.mouth,state.expression_mix,hashes])
		rows.append([hashes,im.get_region(FACE).get_data()])
	return rows


func _count(left: PackedByteArray, right: PackedByteArray, screen: PackedByteArray) -> Array:
	var count:=0
	var wrong:=0
	for i in range(0,left.size(),3):
		var delta:=maxi(absi(left[i]-right[i]),maxi(absi(left[i+1]-right[i+1]),absi(left[i+2]-right[i+2])))
		if delta<48:
			continue
		count+=1
		var near:=maxi(absi(left[i]-screen[i]),maxi(absi(left[i+1]-screen[i+1]),absi(left[i+2]-screen[i+2])))
		var far:=maxi(absi(right[i]-screen[i]),maxi(absi(right[i+1]-screen[i+1]),absi(right[i+2]-screen[i+2])))
		if near>far:
			wrong+=1
	return [count,wrong]


func run(host: SceneTree) -> Dictionary:
	_host=host
	_stage=Stage.new()
	host.root.add_child(_stage)
	_stage.scale=VIEW.size/Vector2(1440,1080)
	_stage.position=VIEW.position
	for pair: Array in PAIRS:
		var a: String=pair[0]
		var b: String=pair[1]
		var left:=await _capture(a,a)
		var right:=await _capture(b,b)
		var fwd:=await _capture(a,b)
		var rev:=await _capture(b,a)
		for i in STEPS.size():
			_expect(fwd[i][0]==right[i][0] and rev[i][0]==left[i][0],a+b+" protected "+str(STEPS[i]))
			for j in PROTECTED.size():
				if left[i][0][j]!=right[i][0][j]:
					_pure_differences.append([a,b,STEPS[i],j])
			var x: PackedByteArray=left[i][1] if STEPS[i]<115 else right[i][1]
			var y: PackedByteArray=right[i][1] if STEPS[i]<115 else left[i][1]
			var forward:=_count(x,y,fwd[i][1])
			var reverse:=_count(y,x,rev[i][1])
			_counts.append([a,b,STEPS[i],forward,reverse])
			_expect(forward[0]>0 and reverse[0]>0 and forward[1]==0 and reverse[1]==0,a+b+" ink "+str(STEPS[i]))
			if STEPS[i]==230:
				_expect(fwd[i][1]==x and rev[i][1]==y,a+b+" end")
	var ref: WeakRef=weakref(_stage)
	_stage.queue_free()
	_stage=null
	await host._frames(3)
	_expect(not ref.get_ref() and _speaking>0 and _records.size()==100 and _counts.size()==25,"end")
	return {"ok":_errors.is_empty(),"errors":_errors,"failures":_errors,"records":_records,"source_delta":_pure_differences,"speech":_speaking,"ink":_counts}
