extends RefCounted
## Parsed forms only, never a substitute for the runtime capability checks.
## Return a new object graph for every opened document. A changed file or
## unsupported representation must pass through the normal text reader.
const Data=preload("res://fast/data.gd")
const TABLES:=@TABLES@

static func decode(packet:PackedByteArray)->Variant:
	var row:Array=TABLES.get(str(packet.size()),[])
	if row.size()!=5 or row[0]!=Data.sha(packet):return null
	var raw:=Data._stream_path("res://fast/treatments.bin",row[1],row[2],row[3])
	if raw.is_empty() or row[4]<=0 or row[4]>Data.LIMIT:return null
	var bytes:=raw.decompress(int(row[4]),FileAccess.COMPRESSION_ZSTD)
	if bytes.size()!=row[4]:return null
	return bytes_to_var(bytes)


static func document(path:String)->Variant:
	var raw:=FileAccess.get_file_as_bytes(path)
	var parsed:Variant=decode(raw)
	return parsed if parsed!=null else JSON.parse_string(raw.get_string_from_utf8())


static func guards(path:String)->Variant:
	if FileAccess.get_size(path)!=149402:return null
	return decode(FileAccess.get_file_as_bytes(path))
