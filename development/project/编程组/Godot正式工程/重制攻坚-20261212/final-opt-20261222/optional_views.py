"""Keep the story/save owners. Defer route-local displays and log-only dependencies."""
from overlay import edit
import re

def history(src,new):
    k='formal/ui/log_voice.gd'
    t=new.get(k,src[k]).decode()
    audio=src['formal/np_r10_audio.gd'].decode()
    # The log verifier uses only three literals. Generate its schema straight
    # from the conservative audio validator instead of copying their values.
    fields=sorted(set(re.findall(r'\bNPAudio\.(\w+)',t)))
    assert fields==['REQUEST_KEYS','SNAPSHOT_SCHEMA','VOICE_LANE']
    declarations=[]
    for q in fields:
        line,=re.findall('^const '+q+r' := [^\n]+',audio,re.M)
        declarations.append(line)
    new['fast/history_voice.gd']=('extends RefCounted\n'+'\n'.join(declarations)+'\n').encode()
    t=edit(t,'const NPAudio := preload("res://formal/np_r10_audio.gd")','const NPAudio := preload("res://fast/history_voice.gd")')
    t=edit(t,'const PreludeAudio = preload("res://formal/prelude_audio_runtime.gd")\n','')
    t=edit(t,'\tvar candidate:=PreludeAudio.new()','''	var PreludeAudio=load("res://formal/prelude_audio_runtime.gd")
	if not PreludeAudio is GDScript or not PreludeAudio.can_instantiate():return null
	var candidate:Node=PreludeAudio.new()''')
    new[k]=t.encode()

def install(src,new):
    history(src,new)
    coda(src,new)
    k='fast/shelf.gd'
    paths=['formal/ota_notice_view.gd','formal/r24_stage.gd','formal/np_r10_presentation.gd','formal/np_r10_audio.gd','formal/otr_visual_live_presentation.gd']
    assert all(v in src for v in paths)
    new[k]=edit(new[k].decode(),'const ROUTES:=[','const ROUTES:=['+''.join('"res://'+v+'",'for v in paths)).encode()
    k='formal/presentation.gd'
    t=edit(new[k].decode(),'const OTANoticeView := preload("res://formal/ota_notice_view.gd")\n','')
    t=edit(t,'var _ota_notice: OTANoticeView','var _ota_notice: Control')
    t=edit(t,'''	_ota_notice = OTANoticeView.new()
	add_child(_ota_notice)
	_ota_notice.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
''','')
    t=edit(t,'\t\t\treturn await _ota_notice.run(self, location, action)','''			if not _open_notice_device():
				return {"ok":false,"status":"original_renderer_unavailable"}
			return await _ota_notice.run(self, location, action)''')
    t+='''

func _open_notice_device()->bool:
	if _ota_notice!=null:return true
	if _ota_staff==null or _ota_staff.get_parent()!=self or not is_node_ready():return false
	var klass:=preload("res://fast/shelf.gd").obtain("res://formal/ota_notice_view.gd")
	if klass==null:return false
	_ota_notice=klass.new()
	add_child(_ota_notice)
	move_child(_ota_notice,_ota_staff.get_index())
	_ota_notice.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	_ota_notice.set_paused(_paused)
	return true
'''
    new[k]=t.encode()
    short_episode(src,new)
    stage_owner(src,new)

def short_episode(src,new):
    # The same MediaAccess must register the legacy expressions on the shared
    # catalog before other stories access it. Only defer the display and clock.
    k='formal/np_legacy_dynamic_visual.gd'
    t=edit(new.get(k,src[k]).decode(),'const Native := preload("res://formal/np_r10_presentation.gd")\n','')
    t=edit(t,'''	if not is_instance_valid(_renderer):
		var renderer := Native.new()''','''	var Native:=preload("res://fast/shelf.gd").obtain("res://formal/np_r10_presentation.gd")
	if Native==null:return false
	if not is_instance_valid(_renderer):
		var renderer:Control = Native.new()''')
    t=edit(t,'renderer._media = host._np_r10._media','renderer._media = host._np_media')
    new[k]=t.encode()
    k='formal/np_r10_presentation.gd'
    t=edit(new.get(k,src[k]).decode(),'''	_muted = muted
	_media.configure(catalog, opening_index)
	var source := "res://formal/np_r10_audio.gd"''','''	_media.configure(catalog, opening_index)
	use_media(host,_media,muted)


func use_media(host:Node, media:MediaAccess, muted:bool)->void:
	_media=media
	_muted=muted
	var source := "res://formal/np_r10_audio.gd"''')
    new[k]=t.encode()
    k='formal/presentation.gd'
    t=edit(new[k].decode(),'''const NPR10 := preload("res://formal/np_r10_presentation.gd")
var _np_r10: Control''','''var _np_media:=preload("res://formal/np_r10_media_access.gd").new()
var _np_bound:=false
var _np_mute:=false
var _np_stage:Control
var _np_r10:Control:
	get:
		if _np_stage==null and _movie!=null and is_node_ready():_install_np_stage()
		return _np_stage''')
    t=edit(t,'''	_np_r10 = NPR10.new()
	add_child(_np_r10)
	_np_r10.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
''','')
    t=edit(t,'_np_r10.configure(self, _catalog, ','_bind_np_media(',4)
    for method in ('owns_input()','source_input(event)','request_driver_cancel(ticket, signal_record)'):
        old='_np_r10 != null and _np_r10.'+method
        t=edit(t,old,old.replace('_np_r10','_np_stage'))
    t=edit(t,'return _np_r10.voice_status(-1).get("active", false) == true','return _np_stage!=null and _np_stage.voice_status(-1).get("active", false) == true')
    t=edit(t,'\t_np_r10.set_paused(paused)','\tif _np_stage!=null:_np_stage.set_paused(paused)')
    t=edit(t,'var np_state: Dictionary = _np_r10.snapshot()','var np_state: Dictionary = _np_stage.snapshot() if _np_stage!=null else {}')
    t=edit(t,'if _np_r10 != null:\n\t\t_np_r10.reset()','if _np_stage != null:\n\t\t_np_stage.reset()')
    t+='''

func _bind_np_media(muted:bool, index:Dictionary={})->void:
	_np_media.configure(_catalog,index)
	_np_mute=muted
	_np_bound=true
	if _np_stage!=null:
		_np_stage.use_media(self,_np_media,muted)
		_np_stage.set_paused(_paused)


func _install_np_stage()->void:
	var display:=preload("res://fast/shelf.gd").obtain("res://formal/np_r10_presentation.gd")
	if display==null:return
	_np_stage=display.new()
	add_child(_np_stage)
	move_child(_np_stage,_movie.get_index())
	_np_stage.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	if _np_bound:_np_stage.use_media(self,_np_media,_np_mute)
	_np_stage.set_paused(_paused)
'''
    new[k]=t.encode()

def stage_owner(src,new):
    # A real OTR source span may carry an owner prefix even before the first
    # picture command. Never elide that span, including its failure receipt.
    k='formal/presentation.gd'
    t=edit(new[k].decode(),'var _otr_live_visual = preload("res://formal/otr_visual_live_presentation.gd").new()','''var _otr_front:RefCounted
var _otr_live_visual:
	get:
		if _otr_front==null:
			var driver:=preload("res://fast/shelf.gd").obtain("res://formal/otr_visual_live_presentation.gd")
			if driver!=null:_otr_front=driver.new()
		return _otr_front''')
    for name in ['tick(delta,self)','foreign(location, action)','foreign(location,{})','retire()']:
        t=edit(t,'_otr_live_visual.'+name,'if _otr_front!=null:_otr_front.'+name,2 if name=='foreign(location, action)' else 1)
    t=edit(t,'\t_otr_live_visual.foreign_result(location, action, receipt)','''	if _otr_front!=null or action.get("command")=="otr.stage_span":
		_otr_live_visual.foreign_result(location, action, receipt)''')
    t=edit(t,'if not _otr_live_visual.saved_20a_pair_matches(runtime, presentation):','if (runtime.has("otr_20a_checkpoint_v1") or presentation.has("otr_20a_live_v1")) and not _otr_live_visual.saved_20a_pair_matches(runtime, presentation):')
    t=edit(t,'var pin := _otr_live_visual.capture_20a','var pin:Dictionary = _otr_live_visual.capture_20a')
    t=edit(t,'\t_otr_live_visual.recover_aya_saved_cg(candidate,ref,self)','\tif not candidate.is_empty():_otr_live_visual.recover_aya_saved_cg(candidate,ref,self)')
    new[k]=t.encode()

def coda(src,new):
    k='formal/r24_present.gd'
    t=new[k].decode()
    t=edit(t,'const Stage := preload("res://formal/r24_stage.gd")','var _stage_class:GDScript')
    t=edit(t,'var _stage := Stage.new()','var _stage:RefCounted')
    # retire() also stops five channels independent of the saved stage.
    # Always run that path, even if this route never had a stage.
    t=edit(t,'\t_stage.retire()\n\t_stage = Stage.new()','''	if _stage!=null:
		_stage.retire()
		_stage=_stage_class.new()''')
    t=edit(t,'func _configure(data: String) -> bool:\n','''func _acquire()->bool:
	if _stage_class==null:
		_stage_class=preload("res://fast/shelf.gd").obtain("res://formal/r24_stage.gd")
	return _stage_class!=null


func _configure(data: String) -> bool:
	if not _acquire():return false
	if _stage==null:_stage=_stage_class.new()
''')
    t=edit(t,'var stage_state := _stage.capture_reading()','var stage_state:Dictionary = _stage.capture_reading()')
    t=edit(t,'var stage := Stage.new()','var stage:RefCounted = _stage_class.new()')
    t=edit(t,'var stage: Stage = plan.stage','''if not _acquire() or not plan.stage is RefCounted or plan.stage.get_script()!=_stage_class:return false
	var stage:RefCounted = plan.stage''')
    new[k]=t.encode()
