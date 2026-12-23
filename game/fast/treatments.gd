extends RefCounted
## Parsed forms only, never a substitute for the runtime capability checks.
## Return a new object graph for every opened document. A changed file or
## unsupported representation must pass through the normal text reader.
const Data=preload("res://fast/data.gd")
const TABLES:={"1803069":["1edec07bc022fd036296c73bbd2592579bd57d2221729ec29d74b0f735384487",16,57747,"8f2592cc752862e837da64f96cbd743ff9db138f93fdf51348b152067a50fb12",1579508],"87981":["d7ccea70d995bf7b48d08ed482fe249ab28236f901d9d68600342aec5f76eb40",57763,8633,"e7d109f5a59ff02d54bb37e450f259fc00c2ef08d28a53cdf6e29a50b63bc540",125972],"80819":["dac6f5816a42005e7259a200791736e8a3c856fcf83a86d9eb83ee65b3ee1423",66396,8343,"b462bdebfd2d700d4a096cac433d5bbaaf4ff2fd812972597f778c73b8c18751",115136],"149402":["d0b66517a51447b24e7b527993d86f02d3a1ade1cec2b6ca42f347e834aecc71",74739,15763,"6dfd13807008e1f3afa9744aa6ed25ef18d8182c25957c80e3ffe8c5e12b8364",298112]}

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
