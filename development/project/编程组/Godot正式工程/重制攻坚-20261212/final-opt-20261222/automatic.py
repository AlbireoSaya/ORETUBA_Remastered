"""Hide disk I/O behind normal frame production with a single autosave writer.

Capture stays on the main thread. Each critical boundary joins before taking
locks. Slot rotation, history verification, before-row migration, leases, file
publication and profile receipt handling all use the shipped writer.
"""
from overlay import edit,read

def start(text,fn,content):
    a=text.index('func '+fn+'(')
    b=text.index('\n',a)+1
    return text[:b]+content+'\n'+text[b:]

def install(src,new):
    k='formal/progress_domain.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'static func active_mode()',read('autosync.gdpart')+'\n\nstatic func active_mode()')
    for fn in ['prepare_mode_switch','commit_mode_switch','begin_write','acquire_write_lease']:
        t=start(t,fn,'\tfinish_autosave()')
    new[k]=t.encode()
    k='formal/player_storage.gd'
    t=start(new[k].decode(),'save_root','\tDomain.finish_autosave()')
    t=edit(t,'static func write(key:',read('post.gdpart')+'\n\nstatic func write(key:')
    new[k]=t.encode()
    k='formal/title_opening_progress.gd'
    new[k]=start(new[k].decode(),'ranking_keys','\tDomain.finish_autosave()').encode()
    k='formal/player.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'var _profile_dirty := false:', 'var _profile_revision:=0\nvar _profile_dirty := false:')
    t=edit(t,'\t\t_profile_dirty = value','\t\t_profile_revision+=1\n\t\t_profile_dirty = value')
    t=start(t,'_exit_tree','\tStorage.Domain.finish_autosave(true,false)')
    t=start(t,'_flush_profile','\tStorage.Domain.finish_autosave()')
    t=start(t,'_open_slots','\tStorage.Domain.finish_autosave()')
    t=start(t,'_read_slot','\tStorage.Domain.finish_autosave()')
    t=edit(t,'func _write_slot(key: String, checkpoint: Dictionary, expected: Dictionary = {}) -> Dictionary:',
           read('profile_fence.gdpart')+'\n\nfunc _write_slot(key:String,checkpoint:Dictionary,expected:Dictionary={},completion:Callable=Callable())->Dictionary:')
    t=edit(t,'\tif not Storage.write(key, payload, summary, _navigation._history.progress_mode, expected):','''	if completion.is_valid() and expected.is_empty() and _can_post_checkpoint():
		var done:=_checkpoint_receipt.bind(_profile_revision,completion)
		if Storage.post_auto(key,payload,summary,_navigation._history.progress_mode,PROFILE_SCHEMA,done):
			return {"status":"posting"}
	if not Storage.write(key, payload, summary, _navigation._history.progress_mode, expected):''')
    new[k]=t.encode()
    k='system/hub.gd'
    t=start(new[k].decode(),'_process','\tStore.Domain.finish_autosave(false)')
    t=start(t,'_auto_state','\tif state.get("kind") in ["line","choice","title"]:Store.Domain.finish_autosave()')
    t=edit(t,'''	host._storage_busy = true
	var result: Dictionary = host._write_slot(key,host._bookmark())
	host._storage_busy = false
	# Only a committed slot consumes''','''	host._storage_busy = true
	var label:={"scene":ticket.scene,"choice":ticket.choice}
	var complete:=_autosave_result.bind(label,event_id,again,key)
	var result:Dictionary=host._write_slot(key,host._bookmark(),{},complete)
	host._storage_busy = false
	if result.status!="posting":complete.call(result)


func _autosave_result(result:Dictionary,ticket:Dictionary,event_id:String,again:bool,key:String)->void:
	# Only a committed slot consumes''')
    new[k]=t.encode()
