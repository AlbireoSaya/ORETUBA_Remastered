"""Directly read the 455 scene records already encoded by the catalog builder."""
from paths import *
from overlay import read,edit,add

HOME=QA/'runs/focusbase01'
PIN_INFO='652b0c955e0090992a5ce770705263ca8e94b2e44b8d69176c8ab05fba401278'
def install(src,new):
    meta=json.loads((HOME/'result.json').read_bytes())
    assert meta['ok'] and meta['mode']=='focusbake' and meta['focus']['scenes']==455
    assert meta['focus']['sha']==PIN_INFO==digest(HOME/'focus.json')
    docs=json.loads((HOME/'focus.json').read_bytes())
    assert len(docs)==2 and sum(len(v['positions'])for v in docs.values())==455
    for k,desc in docs.items():
        assert digest(SRC/k)==desc['original']
        assert all(0<x<desc['size'] for x in (*desc['positions'].values(),*desc['fields'].values()))
    new['fast/sections.gd']=edit(read('fast/sections.gd'),'@INDEX@',json.dumps(docs,separators=(',',':'))).encode()
    k='fast/ledger.gd'
    s=new[k].decode()
    old=s[s.index('static func _fetch('):s.index('static func from_bytes(')]
    chunk=old.replace('_fetch(row:Array)->Variant','stream(row:Array)->PackedByteArray').replace('return null','return PackedByteArray()').replace('return bytes_to_var(expanded)','return expanded')
    assert 'return expanded' in chunk and 'func stream' in chunk
    s=edit(s,old,chunk+'''static func _fetch(row:Array)->Variant:
	var buffer:=stream(row)
	return bytes_to_var(buffer) if not buffer.is_empty() else null


''')
    new[k]=s.encode()
    k='formal/controls.gd'
    original=new[k]
    assert sha(original)=='433380c9862d250ad4aee2778219254869f2d67abdbfef860fda6251c6861e97'
    s=new[k].decode()
    s=edit(s,'var _donors: Dictionary = {}','''var _donor_sections:Variant
var _donors: Dictionary = {}''')
    s=edit(s,'\t\tvar manifest: Variant = preload("res://fast/ledger.gd").document(path)','''		var source:Variant=preload("res://fast/sections.gd").open(path)
		if source!=null and source.field("schema")=="otr-cursor-receipts/1":
			_donor_sections=source
			for transition:Dictionary in source.field("transitions"):
				var pair:="%s:%d" % [transition["origin_scene"], int(transition["origin_site"])]
				_donor_transitions[pair]=transition
			return configured
		_donor_sections=null
		var manifest: Variant = preload("res://fast/ledger.gd").document(path)''')
    s=edit(s,'var record: Dictionary = _donors.get(scene, {})','var record: Dictionary = _donor_sections.find_scene(scene) if _donor_sections!=null else _donors.get(scene, {})')
    for fn in ('before_step','after_line','_r_coda_owns','_is_r_active'):
        body=lambda text:text.split('func '+fn+'(',1)[1].split('\nfunc ',1)[0]
        assert body(original.decode())==body(s)
    new[k]=s.encode()
    k='formal/chapter_av_restore.gd'
    s=add(new[k].decode(),'var _chapter_sections:Variant\n')
    s=edit(s,'\t_audio_index_loaded = false','\t_audio_index_loaded = false\n\t_chapter_sections=null')
    old=s[s.index('\t\tvar table := _read_object(data_root.path_join(AUDIO_TABLE))'):s.index('\tfor entry: Dictionary in _audio_entries:')]
    assert len(old.splitlines())==3
    s=edit(s,old,'''		if not only_scene.is_empty():
			_chapter_sections=preload("res://fast/sections.gd").open(data_root.path_join(AUDIO_TABLE))
		if _chapter_sections==null or _chapter_sections.field("schema")!="wingless-cue-overlay/1" or _chapter_sections.field("scene_tree_sha256")!=TREE:
			_chapter_sections=null
'''+''.join('\t'+line for line in old.splitlines(True))+'''	if _chapter_sections!=null:
		_audio_entries=_chapter_sections.take(only_scene)
		if only_scene.is_empty() or _chapter_sections._available.is_empty():_chapter_sections=null
''')
    new[k]=s.encode()
    k='formal/chapter_entry/bookmark_bank.gd'
    s=new.get(k,src[k]).decode()
    s=edit(s,'''\tvar digest := HashingContext.new()
	digest.start(HashingContext.HASH_SHA256)
	digest.update(bytes)
	if digest.finish().hex_encode() != SHA''','''	if preload("res://fast/integrity.gd").digest(bytes) != SHA''')
    s=edit(s,'var data: Variant = bytes_to_var(bytes.slice(4))','var data: Variant = bytes.decode_var(4,false)')
    new[k]=s.encode()
