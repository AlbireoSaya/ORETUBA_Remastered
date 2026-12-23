"""Delay independent story owners. Keep the original roots, chapter gate,
profile checks and concrete classes including the checkpoint subclass."""
from overlay import edit,read
import re

def install(src,new):
    main='formal/player.gd'
    parent='formal/prelude_opening.gd'
    child='formal/prelude_directory_checkpoint.gd'
    run='formal/flow_guide_run.gd'
    text=new[parent].decode()
    def constant(key):
        return next(l for l in text.splitlines() if l.startswith('const '+key+' '))
    def procedure(name):
        block=text[text.index('static func '+name+'('):]
        return block[:block.index('\n\n')].rstrip()
    gate='\n'.join(['extends RefCounted',constant('SixGate'),constant('PRODUCT'),constant('REGISTRY'),'',
                    procedure('roots'),'',procedure('chapter_entry_available'),''])
    assert 'FileAccess.file_exists(' in gate and 'gate.bind(' in gate
    gate+='''
const Shelf:=preload("res://fast/shelf.gd")
const OPENING:="res://formal/prelude_opening.gd"
const DIRECTORY:="res://formal/prelude_directory_checkpoint.gd"

static func create(directory:bool=false)->Node:
	var script:=Shelf.obtain(DIRECTORY if directory else OPENING)
	return script.new() if script!=null else null
'''
    new['fast/prelude_gate.gd']=gate.encode()
    t=new[main].decode()
    t=edit(t,'const PreludeOpening := preload("res://formal/prelude_opening.gd")','const PreludeOpening := preload("res://fast/prelude_gate.gd")')
    t=edit(t,'const PreludeDirectoryCheckpoint := preload("res://formal/prelude_directory_checkpoint.gd")\n','')
    t=edit(t,'var _prelude_opening: PreludeOpening','var _prelude_opening: Node')
    t=edit(t,'\t_prelude_restore_pending = true\n\t_motion_bridge.retire("restore")','''	var target:=PreludeOpening.create(true)
	if target==null:return false
	_prelude_restore_pending = true
	_motion_bridge.retire("restore")''')
    t=edit(t,'\tvar target := PreludeDirectoryCheckpoint.new()\n','')
    t=edit(t,'var prepared := await target.prepare_directory_checkpoint','var prepared:bool = await target.prepare_directory_checkpoint')
    t=edit(t,'\t\tvar opening := PreludeOpening.new()','''		var opening:=PreludeOpening.create()
		if opening==null:
			_show_status("前奏诗", "前奏诗开场资料缺失。")
			return''')
    t=edit(t,'func _attach_prelude_opening(opening: PreludeOpening)','func _attach_prelude_opening(opening: Node)')
    for kind,decl in [('bool','saved := _prelude_opening.save_product_chapter()'),
                      ('Dictionary','checkpoint := _prelude_opening.capture_quick_checkpoint'),
                      ('Dictionary','completed := _prelude_opening.persistable_source_progress()'),
                      ('Dictionary','summary := {"product":PreludeOpening.PRODUCT')]:
        t=edit(t,decl,decl.replace(' := ',': '+kind+' = '))
    new[main]=t.encode()
    k='formal/session.gd'
    t=edit(new[k].decode(),'\treturn preload("res://formal/flow_guide_run.gd").new().plan(','''	var runner:=preload("res://fast/shelf.gd").obtain("res://formal/flow_guide_run.gd")
	if runner==null:return {"ok":false,"message":"当前无法核对攻略入口。"}
	return runner.new().plan(''')
    new[k]=t.encode()
    k='fast/shelf.gd'
    assert all(x in src for x in (parent,child,run))
    t=edit(new[k].decode(),'const ROUTES:=[','const ROUTES:=["res://'+parent+'","res://'+child+'","res://'+run+'",')
    t=edit(t,'static var _issued:Dictionary={}','''static var _issued:Dictionary={}
static var _pending:Dictionary={}
static var _classes:Dictionary={}

# A synchronous click must consume the same request. A task started by
# another owner stays with that owner. No instances are kept across games.
static func obtain(file:String)->GDScript:
	if not Thread.is_main_thread() or file not in ROUTES:return null
	if _classes.has(file):return _classes[file]
	var ticket:WeakRef=_pending.get(file)
	var script:GDScript
	if ticket!=null:
		var shelf:Variant=ticket.get_ref()
		if is_instance_valid(shelf) and shelf._work==file:
			shelf._collect()
			script=shelf._loaded.get(file)
	if script==null:script=ResourceLoader.load(file,"GDScript") as GDScript
	if script==null or script.resource_path!=file or not script.can_instantiate():return null
	_classes[file]=script
	return script
''')
    t=edit(t,'\t\t_issued[file]=true','\t\t_issued[file]=true\n\t\t_pending[file]=weakref(self)')
    t=edit(t,'\t_issued.erase(_work)','\t_issued.erase(_work)\n\t_pending.erase(_work)')
    new[k]=t.encode()
    album(src,new)
    interaction(src,new)

def interaction(src,new):
    """Reserve the selected class while the main player loads. Always let the
    first release and the second product click reach the queue first."""
    shelf='fast/shelf.gd'
    new[shelf]+=b'''

static func reserve(boot:Node, file:String)->void:
	if boot==null or not Thread.is_main_thread() or not boot.is_inside_tree():return
	if file not in ["res://formal/ui/gallery.gd","res://formal/prelude_opening.gd"]:return
	if _classes.has(file) or _issued.has(file) or ResourceLoader.has_cached(file):return
	if OS.has_feature("nothreads") or OS.get_processor_count()<4 or OS.has_environment("WINGLESS_CAPTURE_MANAGED"):return
	var free:=preload("res://fast/pressure.gd").headroom()
	if free>=0 and free<1024*1048576:return
	if ResourceLoader.load_threaded_request(file,"GDScript",false)!=OK:return
	var ticket:=new()
	ticket._at=ROUTES.size()
	ticket._work=file
	_issued[file]=true
	_pending[file]=weakref(ticket)
	boot.add_child(ticket)
'''
    k='formal/title_startup.gd'
    t=edit(new[k].decode(),'\t\twarm.chart_idle=_chart_idle','\t\twarm.chart_idle=_chart_idle\n\t\twarm.finish_input=_finish_title_input')
    t=edit(t,'\t_selected = index\n','''	_selected = index
	if index==4:
		preload("res://fast/shelf.gd").reserve(get_node_or_null("/root/WinglessBoot"),"res://formal/ui/gallery.gd")
''')
    t=edit(t,'\t_product = id\n','''	_product = id
	if id=="prelude-intake":
		preload("res://fast/shelf.gd").reserve(get_node_or_null("/root/WinglessBoot"),"res://formal/prelude_opening.gd")
''')
    t+='''

func _finish_title_input()->bool:
	if not is_inside_tree() or is_queued_for_deletion() or _title.get_parent()!=self:return false
	return _has_pressed_button() or (_product.is_empty() and $Title/Card.is_visible_in_tree())
'''
    new[k]=t.encode()
    k='fast/prepare.gd'
    t=edit(new[k].decode(),'var chart_idle:Callable','var chart_idle:Callable\nvar finish_input:Callable')
    t=edit(t,'\t_render_once.call_deferred()','''	while finish_input.is_valid() and bool(finish_input.call()):
		await RenderingServer.frame_post_draw
		if not is_inside_tree():return
	finish_input=Callable()
	_render_once.call_deferred()''')
    new[k]=t.encode()

def album(src,new):
    """No gallery scene graph, audio node or viewer class on the story path.
    Keep the original ordering, gallery session and focus across reopenings."""
    main='formal/player.gd'
    ui='formal/ui/player_ui.gd'
    shelf='fast/shelf.gd'
    gallery='formal/ui/gallery.gd'
    assert gallery in src
    new[shelf]=edit(new[shelf].decode(),'const ROUTES:=[','const ROUTES:=["res://'+gallery+'",').encode()
    t=new[ui].decode()
    t=edit(t,'const Gallery = preload("res://formal/ui/gallery.gd")','const GalleryPath := "res://formal/ui/gallery.gd"')
    t=edit(t,'var gallery := Gallery.new()','''signal gallery_visibility_changed
var _album:Control
var gallery:Control:
	get:
		if _album==null:_create_album()
		return _album''')
    for old in ['gallery.name = "Gallery"','host.add_child(gallery)','gallery.closed.connect(host._close_overlay)']:
        t=edit(t,'\t'+old+'\n','')
    t=edit(t,'if host._overlay!=gallery or','if not is_gallery(host._overlay) or')
    t=edit(t,'elif panel == gallery:','elif is_gallery(panel):',2)
    t=edit(t,'if host._overlay == gallery:','if is_gallery(host._overlay):')
    t=edit(t,'\t\t\t\thost._open_overlay(gallery)','''				if gallery!=null:host._open_overlay(gallery)
				else:set_title_issue("鉴赏资料暂不可用")''')
    t+='''

func is_gallery(panel:Control)->bool:
	return _album!=null and panel==_album


func _create_album()->void:
	if host==null or not is_inside_tree() or not capture.is_inside_tree():return
	var album_class:=preload("res://fast/shelf.gd").obtain(GalleryPath)
	if album_class==null:return
	_album=album_class.new()
	_album.name="Gallery"
	host.add_child(_album)
	host.move_child(_album,capture.get_index())
	_album.closed.connect(host._close_overlay)
	host._bind_gallery(_album)
	_album.visibility_changed.connect(gallery_visibility_changed.emit)
'''
    new[ui]=t.encode()
    t=new[main].decode()
    bind=t[t.index('\t_ui.gallery.bind_profile'):t.index('\t_motion_bridge.name = "MotionBridge"')]
    assert len(bind.splitlines())==4
    t=edit(t,bind,'')+'\n\nfunc _bind_gallery(panel:Control)->void:\n'+bind.replace('_ui.gallery.','panel.')
    t=edit(t,'_ui.gallery.age_mode_changed()','if _ui._album!=null:_ui.gallery.age_mode_changed()')
    t=edit(t,'_overlay != _ui.gallery','not _ui.is_gallery(_overlay)')
    t=edit(t,'_overlay == _ui.gallery and','_ui.is_gallery(_overlay) and')
    new[main]=t.encode()
    k='motion/bridge.gd'
    t=edit(new.get(k,src[k]).decode(),'_host._ui.gallery.visibility_changed.connect(_gallery_changed)','_host._ui.gallery_visibility_changed.connect(_gallery_changed)')
    t=edit(t,'_host._overlay == _host._ui.gallery and','_host._ui.is_gallery(_host._overlay) and')
    new[k]=t.encode()
    k='system/hub.gd'
    new[k]=edit(new[k].decode(),'if host._overlay == ui.gallery:','if ui.is_gallery(host._overlay):').encode()
    k='formal/ui/story_completion.gd'
    new[k]=edit(new.get(k,src[k]).decode(),'\tvar gallery=_host._ui.gallery\n','''	var gallery=_host._ui.gallery
	if gallery==null:
		_host._show_status("结局鉴赏","鉴赏资料暂不可用。")
		return
''').encode()
