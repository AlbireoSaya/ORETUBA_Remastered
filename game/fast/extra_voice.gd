extends RefCounted
## Optional, local PCM only. No voice objects, path or playback position in a
## save. Location, literal and role are independent, so two actors sharing a
## name can never be confused by a string replacement.
const ScriptBook = preload("res://formal/manuscript.gd")
const ROLES := ["TAK","SYU","HAY","KAR","YOU","SIN"]
const SCHEMA := "wingless-voice/1"
const LIMIT := 16*1024*1024
var _root := ""
var _rows:Dictionary={}
var _stream:AudioStreamPlayer
var _start_frame := -1
var _paused := false

static func open():
	if Engine.has_meta(&"wingless_movie_recording") or OS.has_environment("WINGLESS_CAPTURE_MANAGED") or not Engine.get_write_movie_path().is_empty():return null
	var port:=new()
	var folder:=preload("res://formal/data_paths.gd").content_dir().path_join("VoicePatch")
	if not port._load_index(folder):return null
	return port

static func _read(path:String,limit:int)->PackedByteArray:
	if not FileAccess.file_exists(path):return PackedByteArray()
	var file:=FileAccess.open(path,FileAccess.READ)
	if file==null:return PackedByteArray()
	var n:=file.get_length()
	if n<1 or n>limit:return PackedByteArray()
	var data:=file.get_buffer(n)
	if data.size()!=n:return PackedByteArray()
	return data

func _load_index(folder:String)->bool:
	var bytes:=_read(folder.path_join("index.json"),24*1024*1024)
	if bytes.is_empty():return false
	var parser:=JSON.new()
	# The offline writer escapes non-ASCII code points.
	if parser.parse(bytes.get_string_from_ascii())!=OK or not parser.data is Dictionary:return false
	var info:Dictionary=parser.data
	if info.get("schema")!=SCHEMA or not info.get("lines") is Dictionary or info.lines.is_empty():return false
	_root=folder
	_rows=info.lines
	return true

static func _decode(bytes:PackedByteArray)->AudioStreamWAV:
	# Inspect chunks before constructing an engine stream. Do not ask the
	# decoder to open malformed, missing, oversized or compressed content.
	var n:=bytes.size()
	if n<46 or n>LIMIT or bytes.decode_u32(0)!=0x46464952 or bytes.decode_u32(4)!=n-8 or bytes.decode_u32(8)!=0x45564157:return null
	var channels:=0
	var rate:=0
	var start:=0
	var size:=0
	var p:=12
	while p+8<=n:
		var tag:=bytes.decode_u32(p)
		var length:=bytes.decode_u32(p+4)
		p+=8
		if length>n-p:return null
		if tag==0x20746d66:
			if channels!=0 or length<16 or bytes.decode_u16(p)!=1 or bytes.decode_u16(p+14)!=16:return null
			channels=bytes.decode_u16(p+2)
			rate=bytes.decode_u32(p+4)
			if channels not in [1,2] or rate<16000 or rate>48000:return null
			if bytes.decode_u16(p+12)!=channels*2 or bytes.decode_u32(p+8)!=rate*channels*2:return null
		elif tag==0x61746164:
			if start!=0:return null
			start=p
			size=length
		p+=length+(length&1)
	if p!=n or channels==0 or start==0 or size<channels*2 or size%(2*channels)!=0 or size>rate*channels*180:return null
	var wave:=AudioStreamWAV.new()
	wave.format=AudioStreamWAV.FORMAT_16_BITS
	wave.mix_rate=rate
	wave.stereo=channels==2
	wave.data=bytes.slice(start,start+size)
	return wave

static func _no_original(body:Dictionary)->bool:
	for field in ["voice","voice_request","voice_path","voice_id"]:
		var item:Variant=body.get(field)
		if item==null or (item is String and item.is_empty()) or (item is Dictionary and item.is_empty()):continue
		return false
	return true

func _resolve(ref:Dictionary,body:Dictionary)->AudioStreamWAV:
	var key:="%s:%s@%s"%[ref.get("source",""),ref.get("scene",""),ref.get("step","")]
	var raw:Variant=_rows.get(key)
	if not raw is Dictionary or not _no_original(body):return null
	var role:Variant=raw.get("role")
	var clip:Variant=raw.get("clip")
	if not role is String or role not in ROLES or not clip is String or clip.is_empty() or clip.length()>80:return null
	for i in clip.length():
		var c:int=clip.unicode_at(i)
		if c!=45 and c!=95 and not (c>=48 and c<=57 or c>=65 and c<=90 or c>=97 and c<=122):return null
	var row:=ScriptBook.lookup(ref)
	if row.is_empty() or row.get("voice_hint","")!="" or row.id!=raw.get("id"):return null
	if row.speaker!=body.get("speaker") or row.text!=body.get("text") or body.get("manuscript_id",row.id)!=row.id:return null
	if (row.speaker+"\n"+row.text).sha256_text()!=raw.get("literal"):return null
	var path:=_root.path_join(role).path_join("v_"+clip+".wav")
	var bytes:=_read(path,LIMIT)
	if bytes.is_empty():return null
	var hash:=HashingContext.new()
	if hash.start(HashingContext.HASH_SHA256)!=OK or hash.update(bytes)!=OK or hash.finish().hex_encode()!=raw.get("sha256"):return null
	return _decode(bytes)

func attach(host,state:Dictionary,restored:bool)->void:
	if not host._playing or host._presentation._muted or not host._replay.disabled:return
	if host._presentation.has_current_voice() or host._presentation.np_r10_voice_active():return
	if host._prelude_active() and (not host._prelude_opening._voice_enabled or host._ui.reader.prelude_has_voice()):return
	if host._ui.mode=="快进" or not host._force_skip_keys.is_empty() or not host._np_fast_input.is_empty() or not host._chapter_modifier_keys.is_empty():return
	var body:Dictionary=state.get("line",state)
	if body.get("voice_allowed",true)==false or (body.get("chapter_audio") is Dictionary and body.chapter_audio.get("skip_voice",false)):return
	var audio:=_resolve(host._reference(state),body)
	if audio==null or AudioServer.get_bus_index("FormalVoice")<0:return
	# A previous actor can still be finishing a line with Continue Voice.
	# Preserve same-frame native cues and only retire an older tail after
	# the replacement line has been fully validated and decoded.
	if host._presentation.chapter_voice_playing():
		var previous=host._presentation._audio.get("voice")
		if not is_instance_valid(previous) or int(previous.get_meta("start_frame",-1))==Engine.get_process_frames():return
		host._presentation.stop_voice()
	if not is_instance_valid(_stream):
		_stream=AudioStreamPlayer.new()
		_stream.name="SupplementVoice"
		_stream.bus="FormalVoice"
		host.add_child(_stream)
	_stream.stream=audio
	host._replay.disabled=false
	if not restored and not _paused:replay()

func replay()->bool:
	if not is_instance_valid(_stream) or _stream.stream==null:return false
	if not _paused:
		_stream.play()
		_start_frame=Engine.get_process_frames()
	return true

func busy()->bool:
	return is_instance_valid(_stream) and _stream.stream!=null and not _paused and (_stream.playing or _start_frame==Engine.get_process_frames())

func pause(value:bool)->void:
	_paused=value
	if is_instance_valid(_stream):_stream.stream_paused=value

func clear()->void:
	_start_frame=-1
	if is_instance_valid(_stream) and _stream.stream!=null:
		_stream.stop()
		_stream.stream=null
