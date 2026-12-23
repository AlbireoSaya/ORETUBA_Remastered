extends RefCounted
## Pinned GDScript constants, serialized by the same engine and verified
## against the source expressions. Never deserialize script objects.
static func read(offset:int,stored:int,size:int,pin:String,locked:bool)->Variant:
	var file:=FileAccess.open("res://fast/values.bin",FileAccess.READ)
	if file==null or offset<16 or stored<=0 or size<=0 or size>2097152 or offset+stored>file.get_length():
		push_error("Missing compiled data")
		return null
	file.seek(offset)
	var bytes:=file.get_buffer(stored)
	file.close()
	var hash:=HashingContext.new()
	if bytes.size()!=stored or hash.start(HashingContext.HASH_SHA256)!=OK or hash.update(bytes)!=OK or hash.finish().hex_encode()!=pin:
		push_error("Invalid compiled data")
		return null
	var raw:=bytes.decompress(size,FileAccess.COMPRESSION_ZSTD)
	if raw.size()!=size:
		push_error("Truncated compiled data")
		return null
	var value:Variant=bytes_to_var(raw)
	if locked:_freeze(value)
	return value


static func _freeze(value:Variant)->void:
	if value is Dictionary:
		for item:Variant in value.values():
			if item is Dictionary or item is Array:_freeze(item)
		value.make_read_only()
	elif value is Array:
		for item:Variant in value:
			if item is Dictionary or item is Array:_freeze(item)
		value.make_read_only()
