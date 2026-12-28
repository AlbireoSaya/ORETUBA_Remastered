extends SceneTree
## Offline geometry test. Inputs use the installed OT motion clock and actor renderer.
## Artwork is represented by plain geometry fixtures. No save data, scene boot or capture.

var slot_class
var effect
var errors: Array = []
var points: Array = []
var checks := 0
var bad_bottom := 0
var cases := 0
var result_path := ""

func _initialize() -> void:
	call_deferred("_run")

func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		errors.append(message)

func _pose(slot, key: String, w: int, instant: bool, published: int = 0) -> void:
	var texture := GradientTexture2D.new()
	texture.width = w
	texture.height = 574
	texture.gradient = Gradient.new()
	var body := {"size":[w,574],"pivot":[w/2.0,574],"head":[200,104],"neck":[200,178],
		"waist":[200,442],"shoulders":[[90,215],[302,215]],"scale":1.0}
	var row := {"id":key,"actor":"test","pose":key,"eligible":true}
	var data := {"body":body,"image_size":[w,574],"size":[w,574],"transform":[1,1,0,0]}
	slot.request(row,data,instant,{"source":texture,"published_ms":published})
	check(slot.is_ready_to_draw(), "slot did not bind " + key)

func _pulse(factor: float, fps: int, immediate: bool, published: int) -> void:
	cases += 1
	var stage := Node2D.new()
	root.add_child(stage)
	var target := TextureRect.new()
	stage.add_child(target)
	var other := TextureRect.new()
	stage.add_child(other)
	var slot = slot_class.new()
	target.add_child(slot)
	target.position = Vector2(-30,26)
	target.size = Vector2(417,574)
	_pose(slot,"SAK01A",417,true)
	slot.place(target,Rect2(Vector2.ZERO,target.size),null)
	var next_size := Vector2i(419,574)
	target.size = Vector2(next_size)
	_pose(slot,"SAK01B",419,immediate,published)
	var wait := not immediate and published == 0
	check(slot.pending()==wait,"initial readiness")
	var ticks := ceili(0.300*fps)
	for frame in range(ticks+1):
		var ms := frame*1000.0/fps
		var rect: Rect2i = effect.zoom_rect(Vector2i(-30,26),next_size,factor,ms,300.0)
		target.position = Vector2(rect.position)
		target.size = Vector2(rect.size)
		# The story owns camera shake, zoom, local Z and sibling order.
		stage.position = Vector2((frame%3-1)*12,(frame%5-2)*8)
		stage.rotation = 0.05*float(frame%4)
		target.z_index = 2
		var baseline := target.get_transform()
		slot.place(target,Rect2(Vector2.ZERO,target.size),null)
		if frame > 0:
			slot.advance(1.0/fps,0.0,0.0)
		var held: bool = slot.pending()
		var label := "%.1f/%d/%d/%d/%d"%[factor,fps,int(immediate),published,frame]
		check(held==(wait and ms<149.999),label+" unexpected wait")
		check(slot.label()==("SAK01A" if held else "SAK01B"),label+" wrong pose")
		var source := Vector2(417 if held else 419,574)
		var end: Vector2 = stage.to_local(slot.to_global(source))
		var start: Vector2 = stage.to_local(slot.to_global(Vector2.ZERO))
		var width := target.size.x*source.x/419.0
		var expected := target.position+Vector2(width,target.size.y)
		var delta := end.distance_to(expected)
		if end.y<599.99:
			bad_bottom += 1
		check(start.distance_to(target.position)<0.005,label+" origin detached")
		check(delta<0.005,label+" size detached")
		check(target.get_transform()==baseline and target.get_index()==0 and other.get_index()==1
			and target.z_index==2 and slot.z_index==0,label+" changed depth or parent")
		if fps==60 and is_equal_approx(factor,2.0) and wait:
			points.append({"frame":frame,"pending":held,"actual_bottom":end.y,
				"expected_bottom":expected.y,"width":end.x-start.x,"expected_width":width})
	stage.free()

func _handoff() -> void:
	# Different incoming artwork offsets are held once. A new movement then
	# translates the displayed pose. A second pending pose must not rewind it.
	var target := TextureRect.new()
	root.add_child(target)
	var slot = slot_class.new()
	target.add_child(slot)
	target.position=Vector2(20,26)
	_pose(slot,"a",417,true)
	slot.place(target,Rect2(0,0,417,574),null)
	target.position=Vector2(28,37)
	_pose(slot,"b",419,false)
	slot.place(target,Rect2(0,0,419,574),null)
	check(slot.global_position.distance_to(Vector2(20,26))<0.005,"authoring offset snapped")
	target.position.x+=75
	slot.place(target,Rect2(0,0,419,574),null)
	check(slot.global_position.distance_to(Vector2(95,26))<0.005,"translation lost")
	_pose(slot,"c",419,false)
	slot.place(target,Rect2(0,0,419,574),null)
	check(slot.global_position.distance_to(Vector2(95,26))<0.005,"second wait rewound position")
	slot.advance(0.16,0,0)
	check(not slot.pending() and slot.global_position.distance_to(target.position)<0.005,"new pose stayed offset")
	target.free()

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	result_path = args[3]
	for i in range(3):
		if args[i] != "-" and not ProjectSettings.load_resource_pack(args[i],true):
			quit(2)
			return
	slot_class = load("res://motion/actors/slot.gd")
	effect = load("res://formal/ot_portrait_effects.gd")
	for factor in [1.0,1.3,1.5,1.8,2.0,2.5]:
		for fps in [30,60,120]:
			_pulse(factor,fps,false,0)
			_pulse(factor,fps,true,0)
			_pulse(factor,fps,false,150)
	_handoff()
	var summary := {"cases":cases,"checks":checks,"failures":errors,"bad_bottom":bad_bottom,"zoom":points,
		"slot_sha":FileAccess.get_sha256("res://motion/actors/slot.gd")}
	var f := FileAccess.open(result_path,FileAccess.WRITE)
	f.store_string(JSON.stringify(summary,"\t"))
	f.close()
	print("Motion test ",cases," cases ",checks," checks, detached bottom ",bad_bottom,", failures ",errors.size())
	quit(0 if errors.is_empty() else 1)
