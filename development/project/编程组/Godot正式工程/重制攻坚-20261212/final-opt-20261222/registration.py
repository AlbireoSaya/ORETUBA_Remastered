"""Prelude registration. Changes affect only stage-independent immutable input."""
from overlay import add,read,edit
from paths import *

def install(src,new):
    new['fast/seal.gd']=read('fast/seal.gd').encode()
    k='execution_store.gd'
    new[k]=edit(new[k].decode(),'\t_freeze_value(document)',
        '\tif not preload("res://fast/seal.gd").apply(document,false):_freeze_value(document)').encode()
    k='fast/ledger.gd'
    t=new[k].decode()
    start=t.index('static func seal(value:Variant)->void:')
    end=t.index('static func mapping(',start)
    t=t[:start]+'''static func seal(value:Variant)->void:
	if not preload("res://fast/seal.gd").apply(value,true):_script_seal(value)


'''+t[start:end].replace('seal(','_script_seal(')+t[end:]
    new[k]=t.encode()
    early(src,new)
    headroom(src,new)

def headroom(src,new):
    seen=0
    for k,v in (src|new).items():
        if not k.endswith('.gd') or b'OS.get_memory_info()' not in v:
            continue
        t=v.decode()
        for call in ['int(OS.get_memory_info().get("available",-1))','int(OS.get_memory_info().get("available", -1))']:
            seen+=t.count(call)
            t=t.replace(call,'preload("res://fast/pressure.gd").headroom()')
        if t.encode()!=v:new[k]=t.encode()
    assert seen==10+int('fast/checks.gd' in new),seen
    new['fast/pressure.gd']=read('fast/pressure.gd').encode()

def early(src,new):
    root=SRC/'prelude-source'
    registry=root/'resource-review/full-flow-shell-next/registry.json'
    proof=digest(registry)
    assert proof=='e0339d45ce0aae9aa65b6dc336e5fdea5047b47a2d27df631a14db3cef94bdc6'
    table=json.loads(registry.read_bytes())
    def fields(row):
        assert 0<len(row['file'])<240 and (root/row['file']).resolve().is_relative_to(root.resolve()) and len(row['sha256'])==64
        return [row['file'],row['sha256']]
    entries={r['scene']:fields(r['execution'])+fields(r['stage_program'])for r in table['scenes']}
    assert len(entries)==55
    key='fast/stage_program.gd'
    s=edit(read(key),'@REG@',proof)
    s=edit(s,'@MANIFEST@',json.dumps(fields(table['execution_manifest'])))
    new[key]=edit(s,'@ROWS@',json.dumps(entries,separators=(',',':'))).encode()
    k='prelude_full_flow_shell.gd'
    t=new[k].decode()
    t=edit(t,' var job := CheckpointSceneRead.new()', ''' if _early_read!=null and scene==_early_scene and _early_read.execution_path==base.path_join(entry.file) and _early_read.execution_sha==entry.sha256 and _early_read.manifest_path==base.path_join(registry.execution_manifest.file) and _early_read.manifest_sha==registry.execution_manifest.sha256:
  _checkpoint_scene=scene
  _checkpoint_read=_early_read
  _early_read=null
  return
 var job := CheckpointSceneRead.new()''')
    t=edit(t,'var prog:Variant=JSON.parse_string(FileAccess.get_file_as_string(base.path_join(r.stage_program.file)))',
             'var prog:Variant=_stage_program(scene,r)')
    t=edit(t,'node.configure(base.path_join(r.stage_program.file),base.path_join(registry.mapping.file),media_root)',
             'node.configure(base.path_join(r.stage_program.file),base.path_join(registry.mapping.file),media_root,Callable(),_stage_copy)',2)
    new[k]=(t+'\n\n'+read('stage_early.gdpart')).encode()
    for row in table['adapter_groups'].values():
        k=Path(row['file']).name
        t=edit(new[k].decode(),'loader:Callable=Callable())->bool:','loader:Callable=Callable(),scheduled:RefCounted=null)->bool:')
        t=edit(t,'var data:Variant=JSON.parse_string(FileAccess.get_file_as_string(path))',
                 'var data:Variant=preload("res://fast/stage_program.gd").read(path,scheduled)')
        new[k]=t.encode()
    k='formal/prelude_directory_checkpoint.gd'
    t=edit(new[k].decode(),'\t_preparing_directory = true','''	_preparing_directory = true
	var directory_shell:=_shell
	directory_shell.start_directory_read(paths.source,mark)''')
    t=edit(t,'\n\t_shell.discard_checkpoint_read()\n\t_pictures.discard_checkpoint_background()\n\t_confirmed_checkpoint = {}',
        '''\n	directory_shell.finish_directory_read()
	if directory_shell!=_shell:directory_shell.discard_checkpoint_read()
	_shell.discard_checkpoint_read()
	_pictures.discard_checkpoint_background()
	_confirmed_checkpoint = {}''')
    for callback in ('_exit_tree','close'):
        t=edit(t,'func '+callback+'() -> void:\n','func '+callback+'() -> void:\n\t_shell.finish_directory_read()\n')
    new[k]=t.encode()
