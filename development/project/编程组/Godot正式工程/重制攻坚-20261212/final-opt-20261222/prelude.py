"""Start bounded actor decodes beside the existing Prelude front-background job."""
from overlay import add, read, edit, HASH
from paths import *

def install(src,new):
    path='fast/checkpoint.gd'
    new[path]=read(path).encode()
    k='formal/prelude_original_pictures.gd'
    t=add(new.get(k,src[k]).decode(),'var _restore:=preload("res://fast/checkpoint.gd").new()\n')
    t=edit(t,'func start_checkpoint_background(checkpoint: Dictionary) -> void:\n','''func start_checkpoint_background(checkpoint: Dictionary) -> void:
	if _checkpoint_task<0 and _catalog!=null:
		_restore.begin(_catalog._pictures,_index_sha,checkpoint)
''')
    t=edit(t,'func discard_checkpoint_background() -> void:\n','''func discard_checkpoint_background() -> void:
	_restore.close()
''')
    t=edit(t,'\treturn _open_picture(restored.admission, at_call, background)','''	var ready:=_open_picture(restored.admission,at_call,background)
	_restore.pump()
	return ready''')
    new[k]=t.encode()
    for name in ('prelude_directory_checkpoint','prelude_original_pictures','prelude_opening','prelude_bookmark_stage_recovery'):
        k='formal/'+name+'.gd'
        t=new.get(k,src[k]).decode()
        assert 'FileAccess.get_sha256(' in t and 'const FastIntegrity' not in t
        fixed=t.replace('FileAccess.get_sha256(', 'FastIntegrity.file(')
        # The directory owner inherits the opening owner's constants.
        new[k]=(fixed if name=='prelude_directory_checkpoint' else add(fixed,HASH)).encode()
    registry=SRC/'prelude-source/resource-review/full-flow-shell-next/registry.json'
    assert digest(registry)=='e0339d45ce0aae9aa65b6dc336e5fdea5047b47a2d27df631a14db3cef94bdc6'
    routes=json.loads(registry.read_bytes())['adapter_groups']
    adapters=[Path(v['file']).name for v in routes.values()]
    assert len(set(adapters))==10 and all(q in src and q.startswith('prelude_stage') for q in adapters)
    urls=['res://'+q for q in adapters]
    new['fast/prime.gd']=edit(read('fast/prime.gd'),'@ADAPTERS@',json.dumps(urls)).encode()
    # Keep the concrete adapter as well as its verified base; loading just
    # the parent leaves the child compiler on the first visible frame.
    ordered=['02','03','p01','p020304']+[k for k in routes if k not in ('02','03','p01','p020304')]
    concrete={}
    for name in ordered:
        child='candidate_stage_'+name+'.gd'
        parent='res://'+Path(routes[name]['file']).name
        assert src[child].decode().splitlines()[0]=='extends "'+parent+'"'
        concrete['res://'+child]=parent
    assert len(concrete)==10 and set(concrete.values())==set(urls)
    routes=['res://formal/ota_original_stage.gd','res://formal/otv_route_owner.gd']+list(concrete)
    assert all(q[6:] in src and q.endswith('.gd')for q in routes)
    shelf=edit(read('fast/shelf.gd'),'@ROUTES@',json.dumps(routes))
    new['fast/shelf.gd']=edit(shelf,'@PARENTS@',json.dumps(concrete)).encode()
    k='formal/player.gd'
    new[k]=edit(new.get(k,src[k]).decode(),'\tready_to_play.emit()\n','''	if _available:
		preload("res://fast/shelf.gd").start(self)
	ready_to_play.emit()
''').encode()
    k='prelude_full_flow_shell.gd'
    text=edit(new[k].decode(),''' if FileAccess.get_sha256(registry_file)!=REG_SHA:return false
 var d:Variant=JSON.parse_string(FileAccess.get_file_as_string(registry_file))''',
        ''' var d:Variant=preload("res://fast/ledger.gd").registry(registry_file,REG_SHA,true)''')
    new[k]=text.encode()
    k='formal/prelude_opening.gd'
    original='func _game_init(canvas: CanvasLayer, dialogue: RichTextLabel, profile: Dictionary) -> bool:'
    new[k]=edit(new[k].decode(),original,original+'''
	var prime:=preload("res://fast/prime.gd").new()
	prime.begin(_opening_root,_finish_root,_product_chapters_enabled)
	var passed:=_initialize_game(canvas,dialogue,profile)
	prime.finish()
	return passed


func _initialize_game(canvas: CanvasLayer, dialogue: RichTextLabel, profile: Dictionary) -> bool:''').encode()
