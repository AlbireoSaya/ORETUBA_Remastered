"""Address the exact frozen audio dictionaries without creating a second catalog."""
from paths import *
from overlay import add,read,edit
from compression import zstd

BAKE=QA/'runs/scoreprep01'
ORIGINAL='4d2710b8e30478cff23a8d4afc759a5a189df8694818399f658a1f4f6bf0b2f9'
BINS='15abf5a469a066b098ce93754dffb5ee6857cb89255cd84b0083a90f2fa30e76'
def install(src,new):
    report=json.loads((BAKE/'result.json').read_bytes())
    assert report['mode']=='scorebake' and report['ok'] and not report['errors']
    assert report['score']['count']==10631 and report['score']['peak']==18
    index=(BAKE/'score.bin').read_bytes()
    assert len(index)==131072 and sha(index)==BINS
    assert digest(SRC/'formal_data/prelude-audio-admitted-r01.txt')==ORIGINAL
    assert digest(GAME/'formal_data/prelude-audio-admitted-r01.txt')==ORIGINAL
    blob=zstd.compress(index,level=15)
    assert zstd.decompress(blob)==index
    new['fast/prelude-score.bin']=blob
    l=read('fast/score.gd')
    for key,val in (('SIZE',len(blob)),('SHA',sha(blob)),('PLACES',report['positions']),('RAW',report['score']['raw']),('BUCKET',BINS)):
        l=edit(l,'@'+key+'@',json.dumps(val,separators=(',',':')))
    new['fast/score.gd']=l.encode()
    k='formal/prelude_audio_admitted_catalog.gd'
    t=add(new[k].decode(),'static var _score:Dictionary={}\n')
    assert ORIGINAL in t
    t=edit(t,'roles: String, binding: String) -> Dictionary:', 'roles: String, binding: String, seek:=false) -> Dictionary:')
    t=edit(t,'\tif Thread.is_main_thread() and not _accepted.is_empty():','''	if seek and Thread.is_main_thread() and not _score.is_empty():
		return _score
	if Thread.is_main_thread() and not _accepted.is_empty():''')
    t=edit(t,'\tvar decoded: Variant = bytes_to_var(raw)','''	if seek:
		var reader:=preload("res://fast/score.gd").open(raw,proof(BAKER_GD_SHA, BAKER_PY_SHA, ALLOWLIST_SHA, ALLOWLIST_COUNT))
		if not reader.is_empty():
			if Thread.is_main_thread():_score=reader
			return reader
	var decoded: Variant = bytes_to_var(raw)''')
    new[k]=t.encode()
    k='formal/prelude_audio_runtime.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'var rows:Dictionary={}',property_source('rows',False))
    t=edit(t,'AdmittedCatalog.load_current(program_path,roles_path,binding_path)','AdmittedCatalog.load_current(program_path,roles_path,binding_path,true)')
    t=edit(t,'   rows=data.rows;scene_shas=data.scene_shas;', '''   if data.has("reader"):
    rows={}
    _reader=data.reader
   else:
    rows=data.rows
   scene_shas=data.scene_shas;''')
    t=edit(t,'   formal_bindings.bindings=data.bindings','''   if data.has("reader"):
    formal_bindings._reader=data.reader
   else:
    formal_bindings.bindings=data.bindings''')
    t=edit(t,'func lookup(scene:String,pc:int)->Dictionary:return rows.get("%s:%d"%[scene,pc],{}).duplicate(true)','''func lookup(scene:String,pc:int)->Dictionary:
 var token:="%s:%d"%[scene,pc]
 if _reader!=null:return _reader.lookup(false,token)
 return rows.get(token,{}).duplicate(true)''')
    new[k]=t.encode()
    k='formal/prelude_formal_audio_bindings.gd'
    t=edit(new[k].decode(),'var bindings:Dictionary={}',property_source('bindings',True))
    t=edit(t,' var row:Dictionary=bindings.get(pin.get("sha256",""),{})',''' var key:Variant=pin.get("sha256","")
 var row:Dictionary=_reader.lookup(true,key) if _reader!=null else bindings.get(key,{})''')
    new[k]=t.encode()
    k='fast/prime.gd'
    t=edit(new[k].decode(),'if full and AudioTable._accepted.is_empty():','if full and AudioTable._accepted.is_empty() and AudioTable._score.is_empty():')
    t=edit(t,'opening.path_join("voice-roles.json"),binding)','opening.path_join("voice-roles.json"),binding,true)')
    t=edit(t,'\tif AudioTable._accepted.is_empty() and not _sound.is_empty():AudioTable._accepted=_sound','''	if AudioTable._accepted.is_empty() and AudioTable._score.is_empty() and not _sound.is_empty():
		if _sound.has("reader"):AudioTable._score=_sound
		else:AudioTable._accepted=_sound''')
    new[k]=t.encode()

def property_source(name,kind):
    return '''var _reader:Variant
var %s:Dictionary={}:
 get:
  if _reader!=null:return _reader.materialize(%s)
  return %s
 set(value):
  _reader=null
  %s=value'''%(name,str(kind).lower(),name,name)
