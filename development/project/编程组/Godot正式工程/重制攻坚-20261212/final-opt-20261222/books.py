"""Compile high-traffic OTA, OTV, OTR and Prelude lookup tables, using engine types."""
from paths import *
from overlay import add,read,edit
from compression import zstd
import re
MAPPING='prelude-source/art-work/final-mapping.jsonl'
BOOKS=QA/'shelf'
SCRIPTS=('chapter_av_restore','otr_visual_live_session','otv_bgm_program','otv_cg_capabilities','otv_character_action_model',
         'otv_character_stage','otv_full_stage_host','otv_route_owner','otv_se_program','otv_stage_m01','otv_stage_pilot')
def entries():
    files=json.loads((QA/'source.json').read_bytes())
    base=['character-program.candidate.json','route-controls.candidate.json','stage-program.candidate.json',
        'presentation-otv-bgm-program-v1.json','presentation-otv-se-program-v1.json','presentation-otv-cg-program-v1.json',
        'presentation-audio-chapter01.json','presentation-visual-chapter01-media.json','presentation-visual-chapter01-media-v2.json',
        'presentation-otr-aya-native-visual-r01.json']
    paths=[MAPPING]+['formal_data/'+k for k in base]
    paths+=sorted(k for k in files if k.startswith('formal_data/presentation-otr-aya-native-visual-r01/') and k.endswith('.json'))
    assert len(paths)>30 and all(0<files[k]<64*1024**2 for k in paths)
    return paths
def bake(label):
    from host import unit
    check_root()
    lower_priority()
    folder=QA/'runs'/label
    if not (folder/'result.json').is_file():unit('books',label)
    proof=json.loads((folder/'result.json').read_bytes())
    assert proof['ok']
    index=json.loads((folder/'shelf.json').read_bytes())
    assert set(index)==set(entries())
    data=(folder/'table.bin').read_bytes()
    title=b'WinglessBook001\0'
    blob=bytearray(title)
    rows={}
    for k in entries():
        length,digest_in,offset,size,expanded,decoded=index[k]
        assert (SRC/k).stat().st_size==length and digest(SRC/k)==digest_in
        encoded=data[offset:offset+size]
        original=zstd.decompress(encoded)
        assert len(original)==expanded and sha(original)==decoded
        frame=min(encoded,zstd.compress(original,level=17),key=len)
        assert zstd.decompress(frame)==original
        rows[k]=[digest_in,len(blob),len(frame),expanded,sha(frame)]
        blob.extend(frame)
    safe_write(BOOKS/'table.bin',blob)
    save_json(BOOKS/'pins.json',{'source':PIN,'rows':rows,'digest':sha(blob)})
    print('shelf',len(rows),len(blob),sha(blob))
def install(src,new):
    blob=(BOOKS/'table.bin').read_bytes()
    pins=json.loads((BOOKS/'pins.json').read_bytes())
    assert pins['source']==PIN and sha(blob)==pins['digest']
    assert set(pins['rows'])==set(entries())
    from flow import extend,ROWS,REG
    blob=extend(pins['rows'],blob)
    new['fast/ledger.bin']=blob
    ledger=edit(read('fast/ledger.gd'),'@ROWS@',json.dumps(pins['rows'],separators=(',',':'),ensure_ascii=False))
    ledger=edit(ledger,'@FIELDS@',json.dumps(ROWS,ensure_ascii=False))
    ledger=edit(ledger,'@REGISTRY@',REG)
    new['fast/ledger.gd']=ledger.encode()
    decl='const FastLedger=preload("res://fast/ledger.gd")\n'
    for name in SCRIPTS:
        k='formal/'+name+'.gd'
        t=new[k].decode() if name in ('otv_full_stage_host','otv_stage_m01') else add(new[k].decode(),decl)
        t,n=re.subn(r'JSON\.parse_string\(FastArchive\.get_file_as_string\((\w+|data\.path_join\("[^"]+"\))\)\)',r'FastLedger.document(\1)',t)
        assert n=={'otr_visual_live_session':2,'otv_full_stage_host':2}.get(name,1),(name,n)
        new[k]=t.encode()
    seen=0
    for k,v in (src|new).items():
        if not k.startswith('prelude_stage') or not k.endswith('.gd') or b'assets[row.source_asset_key]'not in v:continue
        t=add(v.decode(),decl)
        left=t.index('\tvar f:=FileAccess.open(mapping_path,FileAccess.READ)')
        right=t.index('\n',t.index('\t\t\tassets[row.source_asset_key]=row',left))
        assert 'var row:Variant=JSON.parse_string(line)' in t[left:right]
        t=t[:left]+'''	var mapped:Variant=FastLedger.mapping(mapping_path)
	if not mapped is Dictionary:return false
	assets=mapped'''+t[right:]
        new[k]=t.encode()
        seen+=1
    assert seen==10
    k='formal/prelude_audio_admitted_catalog.gd'
    assert k not in new
    t=add(src[k].decode(),decl+'static var _accepted:Dictionary={}\n')
    t=edit(t,'\tvar packed := Marshalls.base64_to_raw','''	# Recheck all four immutable input pins first, including the catalog
	# itself. Runtime playback cursors and approvals are instance local.
	if Thread.is_main_thread() and not _accepted.is_empty():
		return _accepted
	var packed := Marshalls.base64_to_raw''')
    t=edit(t,'\treturn tables\n','''	if Thread.is_main_thread():
		FastLedger.seal(tables)
		_accepted=tables
	return tables
''')
    t=edit(t,'FileAccess.get_sha256(path) == digest','FastLedger.Data.Integrity.file(path) == digest')
    t=edit(t,'or _sha(text) != CATALOG_SHA:','or FastLedger.Data.sha(text) != CATALOG_SHA:')
    new[k]=t.encode()

if __name__=='__main__':bake(sys.argv[1])
