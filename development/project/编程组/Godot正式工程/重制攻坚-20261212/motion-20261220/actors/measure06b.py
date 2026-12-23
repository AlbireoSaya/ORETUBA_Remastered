"""Isolate the 08 marker assertion without relaunching the many-route probe."""
from assemble import A,I,F,parse_all,digest,sub,Path
import sys,json


def entry():
    original=(A/'tests/turns06.gd').read_bytes()
    assert digest(original)=='a0e4e20e5b2666ab332a624e4b4e206d04623609e4ed3c7ae2b4a19bad83f1ae'
    source=original.decode()
    part=source[source.index('const VIEWS_07 :='):source.index('const ALIASES :=')]
    part=sub(part,'"vs_identity":mismatch','"vs_identity_07":mismatch')
    part=sub(part,'"registered":0','"registered":0,"id_ok":0,"pair_count":0,"kind_ok":0,"old_registered":0,"returned":0,"width_height_types":{}')
    part=sub(part,'if accepted.get("id","")==view[0] and accepted.get("size",[])==[size.x,size.y] and view[6]=="vita_atlas":','''var dim: Variant=accepted.get("size",[])
			var exact := _same_size(dim,size)
			var identity_ok: bool=accepted.get("id","")==view[0]
			var renderer_ok: bool=view[6]=="vita_atlas"
			if not accepted.is_empty():
				answer.returned+=1
			if identity_ok:
				answer.id_ok+=1
			if renderer_ok:
				answer.kind_ok+=1
			if exact:
				answer.pair_count+=1
			if dim is Array and dim.size()==2:
				var types: String=type_string(typeof(dim[0]))+"/"+type_string(typeof(dim[1]))
				answer.width_height_types[types]=int(answer.width_height_types.get(types,0))+1
			if identity_ok and dim==[size.x,size.y] and renderer_ok:
				answer.old_registered+=1
			if identity_ok and exact and renderer_ok:''')
    part=sub(part,'[int(item[1]),ordinal,accepted.get("id","")]','[int(item[1]),ordinal,accepted.get("id",""),view[0],dim,[size.x,size.y],view[6]]')
    script='''extends RefCounted
const Modes := preload("res://motion/actors/poses.gd")
var _errors := []


func _check(ok: bool, label: String) -> void:
	if not ok and _errors.size() < 48:
		_errors.append(label)


func _same_size(pair: Variant, measured: Vector2i) -> bool:
	if not pair is Array or pair.size()!=2:
		return false
	if (not (pair[0] is float or pair[0] is int)) or (not (pair[1] is float or pair[1] is int)):
		return false
	# Compare the individual JSON numbers exactly. Do not round or truncate.
	return pair[0]==measured.x and pair[1]==measured.y


func execute(host: Node, player: Variant) -> Dictionary:
	if not is_instance_valid(host) or not is_instance_valid(player) or player._playing:
		return {"ok":false,"errors":["story-not-retired"]}
	var first := Time.get_ticks_msec()
	var sizes := _measure_atlases()
	var strict := _strict_views(sizes)
	_check(strict.sha=="4ddb5e5d5191e307b3ce5592be50dc25acf71374c92edc1e204e14b5c0cbb4d0","strict-view/wrong-table")
	_check(sizes.truncate_first==182 and sizes.vs_identity_07==105,"strict-view/measured")
	var checked := Vector2i(2351,3334)
	var parsed: Variant=JSON.parse_string("[2351,3334]")
	var prior: bool=parsed==[checked.x,checked.y]
	var exact := _same_size(parsed,checked)
	var controls := 0
	for rejected: Variant in [null,[],[2351],[2351,3334,0],[2351,"3334"],[2351,true],
			[2351.01,3334],[2351,3334.25],[2350,3334],[2351,3335]]:
		if not _same_size(rejected,checked):
			controls+=1
	_check(controls==10 and exact and _same_size([2351,3334],checked),"strict-view/control-comparison")
	return {"ok":_errors.is_empty(),"errors":_errors,"elapsed_ms":Time.get_ticks_msec()-first,
		"turns":{"strict":strict,"sizes":sizes,"probe":{"json_array_eq":prior,"exact_numbers":exact,"rejected":controls}}}


'''
    return (script+part).encode()


if __name__=='__main__':
    result=entry()
    parse_all({'turns06b.gd':result})
    dst=A/'tests/turns06b.gd'
    if not dst.exists():
        with dst.open('xb') as out:out.write(result)
    assert dst.read_bytes()==result
    print(digest(result),len(result))
