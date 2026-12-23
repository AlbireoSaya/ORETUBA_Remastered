extends RefCounted
## Cover offsets around 2^31 and both ends of the actual release library.
const LIMIT:=2147483648
func sum_bytes(bytes:PackedByteArray)->String:
	var h:=HashingContext.new()
	h.start(HashingContext.HASH_SHA256)
	h.update(bytes)
	return h.finish().hex_encode()

func run(host:SceneTree) -> Dictionary:
	var io:=load("res://motion/asset_io.gd") as Script
	var display: Dictionary=JSON.parse_string(FileAccess.get_file_as_string("res://motion/asset_map.json"))
	var keys:=[]
	var rows:={}
	for row:Dictionary in host.rows.values():
		for part:Dictionary in row.get("parts",[row]):
			rows[part.id]=part
	for key in display.items:
		if display.items[key][4]=="":keys.append(key)
	keys.sort_custom(func(x,y):return display.items[x][0]<display.items[y][0])
	var last:=keys.size()-1
	var targets:=[0,1,2,last/4,last/2,last*3/4,last-2,last-1,last]
	var count:=0
	var crosses:=[]
	var high:=-1
	for i in keys.size():
		var record:Array=display.items[keys[i]]
		if int(record[0])>=LIMIT:
			count+=1
			if high<0:high=i
		if int(record[0])<LIMIT and int(record[0])+int(record[1])>LIMIT: crosses.append(i)
	if high>=0:targets.append_array([high-2,high-1,high,high+1])
	targets.append_array(crosses)
	var path:=ProjectSettings.globalize_path("res://").path_join("../Windows/AsukaMotion.assets").simplify_path()
	var f:=FileAccess.open(path,FileAccess.READ)
	if not f or f.get_length()!=int(display.bytes):
		host.errors.append("Archive length")
		return {}
	var proof:={}
	for index:int in targets:
		if index<0 or index>last or proof.has(str(index)):continue
		var key:String=keys[index]
		var record:Array=display.items[key]
		var row:Dictionary=rows[record[5][0]]
		f.seek(int(record[0]))
		var pos:=f.get_position()
		var raw:=f.get_buffer(int(record[1]))
		var end:=f.get_position()
		var digest:=sum_bytes(raw)
		host.check(pos==int(record[0]) and end==pos+int(record[1]) and key=="res://motion/assets/%s.blob"%digest,"Seek "+key)
		var image:Image=io.call("image",row)
		if not image:
			host.errors.append("Decode "+key)
			continue
		image.convert(Image.FORMAT_RGBA8)
		proof[str(index)]={"key":key,"id":row.id,"start":pos,"end":end,"sha256":digest,
			"size":[image.get_width(),image.get_height()],"rgba":sum_bytes(image.get_data())}
		await host._frames()
	var denied:Dictionary=rows[display.items[keys[0]][5][0]].duplicate()
	denied.eligible=false
	host.check(io.call("image",denied)==null,"Denied")
	denied.eligible=true
	denied.id="unknown"
	host.check(io.call("image",denied)==null,"Wrong identity")
	f.close()
	return {"bytes":int(display.bytes),"identity":display.identity,"stored":keys.size(),"seek_above":count,
		"first_above":high,"crosses":crosses,"checks":proof,"uses_external":not OS.has_environment("WINGS_EDITOR_INPUTS")}

