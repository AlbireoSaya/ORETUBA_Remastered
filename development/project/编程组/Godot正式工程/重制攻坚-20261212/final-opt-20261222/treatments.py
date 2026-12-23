"""Use the engine parser's exact serialized results. Keep all semantic checks."""
from paths import *
from overlay import add,edit,read
from compression import zstd
import json
DONOR='a3d64f19de2a6417bd25c13e667c8f6d09c5c2724f9bf620438a1d80a62d378c'

def install(src,new):
    d=QA/'runs/permit01'
    result=json.loads((d/'result.json').read_bytes())
    assert result['mode']=='rulesource' and result['ok']
    data=(d/'values.bin').read_bytes()
    assert sha(data)==DONOR
    contents=bytearray(b'WFO-PARSED-1'+bytes(4))
    rows={}
    for name,entry in sorted(result['rules']['mapping'].items()):
        pin=entry['source']
        size=entry['bytes']
        path=SRC/'formal_data'/name
        assert path.stat().st_size==size and digest(path)==pin and size not in rows
        piece=data[entry['at']:entry['at']+entry['size']]
        assert sha(piece)==entry['sha']
        packed=zstd.compress(piece,level=17)
        assert zstd.decompress(packed)==piece
        rows[size]=[pin,len(contents),len(packed),sha(packed),len(piece)]
        contents.extend(packed)
    assert len(rows)==4 and len(contents)<300000
    new['fast/treatments.bin']=bytes(contents)
    new['fast/treatments.gd']=edit(read('fast/treatments.gd'),'@TABLES@',json.dumps(rows,separators=(',',':'))).encode()
    declaration='const ParsedRules=preload("res://fast/treatments.gd")\n'
    k='formal/ot_cg_write_capabilities.gd'
    t=add(new[k].decode(),declaration)
    t=edit(t,'''		if fixed_anchors:
			text = bytes.get_string_from_utf8()''','''		if fixed_anchors:
			var table:Variant=ParsedRules.decode(bytes)
			if table is Dictionary:
				return _configure_table(root,manifest,table,true,scene_checks)
			text = bytes.get_string_from_utf8()''')
    t=edit(t,'if not Thread.is_main_thread() or OS.has_feature("nothreads"):','if OS.has_feature("nothreads") or WorkerThreadPool.get_caller_task_id()!=-1 or WorkerThreadPool.get_caller_group_id()!=-1:')
    t=edit(t,'var workers := mini(3, OS.get_processor_count())','var workers:=mini(2 if OS.has_environment("WINGLESS_CAPTURE_MANAGED") else 4, OS.get_processor_count())')
    # _configure_table still accepts the original API. Only freshly
    # deserialized, owned rows can avoid a second deep copy.
    new['fast/rule_checks.gd']=read('fast/rule_checks.gd').encode()
    t=edit(t,'return _configure_table(root,manifest,table,true,scene_checks)','return _configure_table(root,manifest,table,true,scene_checks,true)')
    t=edit(t,'fixed_anchors: bool, scene_checks: SceneChecks) -> bool:','fixed_anchors: bool, scene_checks: SceneChecks, own_rows:=false) -> bool:')
    t=edit(t,'''	if fixed_anchors and scene_checks != null:
		scene_checks.prefetch(root, table.writes, scene_rows)''','''	var checks:=preload("res://fast/rule_checks.gd").new()
	if own_rows:checks.begin(table.writes,_valid_pin)
	if fixed_anchors and scene_checks != null:
		scene_checks.prefetch(root, table.writes, scene_rows)
	var passed:=checks.collect()
	var cursor:=-1''')
    t=edit(t,'\tfor row:Variant in table.writes:\n','\tfor row:Variant in table.writes:\n\t\tcursor+=1\n')
    t=edit(t,'if not _valid_pin(row):return _fail("cg_write_invalid_pin")','if not (_valid_pin(row) if passed.is_empty() else passed[cursor]):return _fail("cg_write_invalid_pin")')
    t=edit(t,'_pins[row.id]=row.duplicate(true)','_pins[row.id]=row if own_rows else row.duplicate(true)')
    new[k]=t.encode()
    k='formal/ot_lighting_write_capabilities.gd'
    t=new[k].decode()
    t=edit(t,' var fixed_anchors := false\n var text: String',' var fixed_anchors := false\n var table:Variant')
    t=edit(t,'''   if fixed_anchors:
    text = bytes.get_string_from_utf8()
 if not fixed_anchors:
  text = FastArchive.get_file_as_string(path)
 var table:Variant=FastTables.parse_text(text)''','''   if fixed_anchors:
    table=FastTables.parse_bytes(bytes)
 if not fixed_anchors:
  table=FastTables.parse_text(FastArchive.get_file_as_string(path))''')
    t=edit(t,'_pins[p.id]=p.duplicate(true)','_pins[p.id]=p if fixed_anchors else p.duplicate(true)')
    new[k]=t.encode()
    k='formal/otr_chapter_donor_tails.gd'
    t=add(new.get(k,src[k]).decode(),declaration)
    for field in ('path','extension'):
        t=edit(t,f'JSON.parse_string(FileAccess.get_file_as_string({field}))',f'ParsedRules.document({field})')
        t=edit(t,f'FileAccess.get_sha256({field})',f'ParsedRules.Data.Integrity.file({field})')
    new[k]=t.encode()
    k='formal/controls_ot.gd'
    t=add(new.get(k,src[k]).decode(),declaration)
    t=edit(t,'\tvar file := FileAccess.open(flow_root.path_join("OT状态分支.jsonl"), FileAccess.READ)','''	var rows:Variant=ParsedRules.guards(flow_root.path_join("OT状态分支.jsonl"))
	if rows is Array:
		for row:Variant in rows:
			if not row is Dictionary or not row.get("exit") is Dictionary or not row.get("scene") is String:
				return _blocked("本篇状态分支表格式错误")
			_guards[row["scene"]]=row["exit"]
		return {"ok":true}
	var file := FileAccess.open(flow_root.path_join("OT状态分支.jsonl"), FileAccess.READ)''')
    new[k]=t.encode()
