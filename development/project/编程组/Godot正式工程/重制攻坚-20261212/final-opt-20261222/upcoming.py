"""Start known OT picture reads while the preceding line is visible."""
from overlay import edit,read

def install(src,new):
    new['fast/upcoming.gd']=read('fast/upcoming.gd').encode()
    k='formal/unified_picture_store.gd'
    t=new[k].decode()
    t=edit(t,'func _single(part: Dictionary, decoded: Image = null) -> Texture2D:', 'var _standby_owner:WeakRef\n\nfunc _single(part: Dictionary, decoded: Image = null) -> Texture2D:')
    t=edit(t,'\tvar image := decoded\n\tif image == null:', '''	if decoded==null and _composition_base_key!=key and _standby_owner!=null and Thread.is_main_thread():
		var owner:Variant=_standby_owner.get_ref()
		if owner!=null:
			var prepared:ImageTexture=owner.claim(self,part)
			if prepared!=null:
				prepared.set_meta(VERIFIED_RASTER_ID,key)
				return _remember(key,prepared)
	var image := decoded
	if image == null:''')
    new[k]=t.encode()
    k='formal/player.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'\t_ui.system_hub.track_transition(state,restored)','''	if state.get("kind")=="line" and not _opening_only and _presentation_is_full and not _presentation._muted:
		_presentation._upcoming.line(self,_presentation._catalog,_reference(state))
	_ui.system_hub.track_transition(state,restored)''')
    new[k]=t.encode()
    k='formal/presentation.gd'
    t=new[k].decode()
    t=edit(t,'var _next_song:=','var _upcoming:=preload("res://fast/upcoming.gd").new()\nvar _next_song:=')
    t=edit(t,'\t_next_song.poll()','\t_next_song.poll()\n\t_upcoming.poll()')
    t=edit(t,'\t_next_song.close()','\t_upcoming.close()\n\t_next_song.close()')
    t=edit(t,'\tif not keep_song:_next_song.discard()','\t_upcoming.close()\n\tif not keep_song:_next_song.discard()')
    new[k]=t.encode()
