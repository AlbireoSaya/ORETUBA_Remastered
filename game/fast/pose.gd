extends RefCounted
## The original rig determines every weight. Only the inner vector loops run
## in native code. Source points and coefficients never follow the clock.
var _rest := PackedByteArray()
var _table := PackedByteArray()
var _hand:=false


func _stream(value: RefCounted) -> void:
	_table.append_array(value.ids.to_byte_array())
	for array: PackedVector2Array in [value.push,value.s,value.c,value.flick_s,value.flick_c]:
		_table.append_array(array.to_byte_array())


func setup(rig: RefCounted, sheet: bool) -> void:
	if not ClassDB.class_exists(&"WinglessRaster"):
		return
	_rest=rig.rest.to_byte_array()
	var strand: RefCounted=rig._hair
	var fabric: RefCounted=rig._silk if sheet else rig._cloth
	_hand=sheet and not rig._bent.is_empty()
	_table=PackedInt32Array([2 if sheet else 1,strand.ids.size(),fabric.ids.size(),rig._bent.size() if sheet else rig._ground.size()]).to_byte_array()
	_table.append_array(rig._head.to_byte_array())
	if sheet:
		for column: PackedVector2Array in [rig._lift,rig._sleeve,rig._weight,rig._brace]:
			_table.append_array(column.to_byte_array())
	else:
		_table.append_array(rig._chest.to_byte_array())
		_table.append_array(rig._lean.to_byte_array())
		_table.append_array(rig._hands.to_byte_array())
	_stream(strand)
	_stream(fabric)
	if not sheet:
		_table.append_array(rig._ground.to_byte_array())
		_table.append_array(rig._release.to_byte_array())
	elif _hand:
		_table.append_array(rig._bent.to_byte_array())
		_table.append_array(rig._reach.to_byte_array())


static func _wave(args: PackedFloat64Array, t: float, wind: float, gain: float, drag: float) -> void:
	var speed:=gain*(0.23+0.77*absf(wind))
	args.append(gain*(wind+drag))
	args.append(sin(1.49*t)*speed)
	args.append(cos(1.49*t)*speed)
	args.append(sin(2.67*t+0.53)*speed)
	args.append(cos(2.67*t+0.53)*speed)


func sample(neck: Vector2,anchor: Vector2,rot: Transform2D,wrist: Vector2,
		breath: float,lean: float,elbow: float,reaction: float,inhale: float,
		t: float,wind: float,hair: float,cloth: float,raised:=false,dropped:=Vector2.ZERO) -> PackedVector2Array:
	if _table.is_empty():
		return PackedVector2Array()
	var args:=PackedFloat64Array([neck.x,neck.y,anchor.x,anchor.y,rot.x.x,rot.x.y,rot.y.x,rot.y.y,
		wrist.x,wrist.y,breath,lean,elbow,reaction])
	_wave(args,t,wind,hair,-0.18*lean+0.072*(elbow-inhale))
	_wave(args,t+0.11,wind,cloth,0.14*(elbow-breath))
	if _hand:
		args.append(1.0 if raised else 0.0)
		args.append(dropped.x)
		args.append(dropped.y)
	var packet:Variant=ClassDB.class_call_static(&"WinglessRaster",&"portrait_points",_rest,_table,args)
	if packet is PackedByteArray and packet.size()==_rest.size():
		return packet.to_vector2_array()
	return PackedVector2Array()
