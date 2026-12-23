"""Reuse directory cursors within a synchronous menu query, never save state.

One cursor per operation. No shared cursors between game, history worker and
recorder. A cursor has no authority to grant a write. Use a new family and
the existing lease, staged reread, payload checks and generation checks.
"""
from overlay import edit,read,add

SCAN='''

# No current_slot, FileAccess handle, marks, stat result or payload survives
# between rows. Only the directory objects are shared for this synchronous
# call. Check the domain and its link status again before using a directory.
class DirectoryView:
	var _user:DirAccess
	var _folder:DirAccess
	var _root:=""
	func find(root:String)->DirAccess:
		if root!=Domain.PERSONAL_ROOT and root!=Domain.CLEARED_ROOT:return null
		if _user==null:_user=DirAccess.open("user://")
		var leaf:=root.get_file()
		if _user==null or _user.is_link(leaf) or not _user.dir_exists(leaf):
			_folder=null
			return null
		if _folder==null or root!=_root:
			_root=root
			_folder=DirAccess.open(root)
		return _folder
'''

def segment(t,begin,end,pairs):
    i=t.index(begin)
    j=t.index(end,i+len(begin))
    part=t[i:j]
    for a,b in pairs:part=edit(part,a,b)
    return t[:i]+part+t[j:]

def storage(t):
    t=edit(t,'static func active_mode()',SCAN+'\n\nstatic func active_mode()')
    t=edit(t,'static func has_revision(key: String, mode := "") -> bool:', '''static func has_revision(key: String, mode := "") -> bool:
	return view_exists(DirectoryView.new(),key,mode)


static func view_exists(view:DirectoryView,key:String,mode:="")->bool:''')
    t=segment(t,'static func view_exists(','# Used solely for sorting.',[
       ('''	var status := Domain.directory_status(root)
	if status != "directory":
		return status == "invalid"
	var active := DirAccess.open(root)''','''	var active:=view.find(root)
	if active==null:
		var status:=Domain.directory_status(root)
		if status!="directory":
			return status=="invalid"
		active=DirAccess.open(root)'''),
       ('var marks := slot_marks(key, root)','var marks := _view_marks(key,root,active)'),
       ('var archives := DirAccess.open(originals)','var archives := DirAccess.open(originals) if _entry_exists(active,"before-row-history-v4") else null'),
       ('archive = DirAccess.open(originals.path_join(key))','archive = DirAccess.open(originals.path_join(key)) if _entry_exists(archives,key) else null')])
    t=edit(t,'static func ranking_headers(key: String) -> Array[Dictionary]:','''static func ranking_headers(key: String) -> Array[Dictionary]:
	return view_headers(DirectoryView.new(),key)


static func view_headers(view:DirectoryView,key:String)->Array[Dictionary]:''')
    t=segment(t,'static func view_headers(','# Inspect both sides',[('_slot_family(key,root)','_slot_family(key,root,view)')])
    t=edit(t,'''static func _slot_family(key: String, root: String) -> Dictionary:
	var health := {}
	var active := _candidates(key,false,null,root,health)
	var archive := _candidates(key,true,null,root,health)''','''static func _slot_family(key:String,root:String,view:DirectoryView=null)->Dictionary:
	if view==null:view=DirectoryView.new()
	var health := {}
	var active := _candidates(key,false,null,root,health,view)
	var archive := _candidates(key,true,null,root,health,view)''')
    t=edit(t,'static func metadata(key: String, mode := "", with_texture := true) -> Dictionary:', '''static func metadata(key: String, mode := "", with_texture := true) -> Dictionary:
	return view_record(DirectoryView.new(),key,mode,with_texture)


static func view_record(view:DirectoryView,key:String,mode:="",with_texture:=true)->Dictionary:''')
    t=segment(t,'static func view_record(','static func read(',[
        ('_slot_family(key,root)','_slot_family(key,root,view)'),
        ('var marks := slot_marks(key, root)','var marks := _view_marks(key, root,view.find(root))')])
    t=segment(t,'static func _candidates(','static func _preserve_original_revisions(',[
        ('root := "", health := {}) -> Array[Dictionary]:','root := "", health := {}, view:DirectoryView=null) -> Array[Dictionary]:'),
        ('''	if Domain.directory_status(root) != "directory":
		return candidates
	var marks := slot_marks(key, root)''','''	var current:DirAccess
	if view!=null:current=view.find(root)
	if current==null and Domain.directory_status(root)!="directory":
		return candidates
	var marks:=slot_marks(key,root) if current==null else _view_marks(key,root,current)'''),
        ('var current := DirAccess.open(root)','if current==null:current=DirAccess.open(root)')])
    t=segment(t,'static func slot_marks(','static func annotate(',[
        ('var directory := DirAccess.open(root)','''return _view_marks(key,root,DirAccess.open(root))


static func _view_marks(key:String,root:String,directory:DirAccess)->Dictionary:
	if not is_player_slot(key):return {}''')])
    return t


def hub(t):
    t=edit(t,'var keys: Variant = null if write else TitleProgress.ranking_keys()','var view:=Store.DirectoryView.new()\n\tvar keys: Variant = null if write else TitleProgress.ranking_keys()')
    t=segment(t,'func _pick(','static func has_continue(',[
        ('Store.ranking_headers(key)','Store.view_headers(view,key)'),
        ('Store.metadata(key,"",false)','Store.view_record(view,key,"",false)'),
        ('Store.has_revision(key)','Store.view_exists(view,key)')])
    t=segment(t,'static func has_continue(','func latest_slot(',[
        ('var keys: Variant = TitleProgress.ranking_keys(mode)','var view:=Store.DirectoryView.new()\n\tvar keys: Variant = TitleProgress.ranking_keys(mode)'),
        ('Store.metadata(key,mode,false)','Store.view_record(view,key,mode,false)')])
    t=segment(t,'func _has_records(','func unavailable_quick(',[
        ('for bank: int in banks:','var view:=Store.DirectoryView.new()\n\tfor bank: int in banks:'),
        ('Store.has_revision(_bank_key(bank,i))','Store.view_exists(view,_bank_key(bank,i))')])
    t=edit(t,'''	if region.size != frame.get_size():
		frame = frame.get_region(region)
	var target := Vector2i(480, clampi(roundi(480.0*frame.get_height()/frame.get_width()),1,640))
	frame.resize(target.x,target.y,Image.INTERPOLATE_BILINEAR)''','''	var target := Vector2i(480, clampi(roundi(480.0*region.size.y/region.size.x),1,640))
	var scaled:=preload("res://fast/scale.gd").sample(frame,region,target)
	if scaled!=null:
		frame=scaled
	else:
		if region.size!=frame.get_size():frame=frame.get_region(region)
		frame.resize(target.x,target.y,Image.INTERPOLATE_BILINEAR)''')
    return t

def install(src,new):
    for k,f in [('formal/player_storage.gd',storage),('system/hub.gd',hub)]:
        new[k]=f(new.get(k,src[k]).decode()).encode()
    # Preserve the one-argument provider contract for the stock UI.
    k='formal/ui/storage.gd'
    t=add(new.get(k,src[k]).decode(),'var _scan:Store.DirectoryView\n')
    t=segment(t,'func _render_page()','func _change_page(',[
       ('if _record_provider.is_valid():','if _record_provider.is_valid():\n\t\t_scan=Store.DirectoryView.new()'),
       ('Store.has_revision(key_at(index))','Store.view_exists(_scan,key_at(index))'),
       ('\tsuper()','\t\t_scan=null\n\tsuper()')])
    new[k]=t.encode()
    k='formal/ui/player_ui.gd'
    t=edit(new.get(k,src[k]).decode(),'var record := Storage.metadata(storage.key_at(index))','var record := Storage.view_record(storage._scan,storage.key_at(index)) if storage._scan!=null else Storage.metadata(storage.key_at(index))')
    new[k]=t.encode()
    k='system/storage.gd'
    t=edit(new.get(k,src[k]).decode(),'\tfor i in range(12, _quick_visible, -1):','\tvar view:=Store.DirectoryView.new()\n\tfor i in range(12, _quick_visible, -1):')
    new[k]=edit(t,'Store.has_revision("quick-%02d" % i)','Store.view_exists(view,"quick-%02d" % i)').encode()
    _ranking(src,new)

def _ranking(src,new):
    k='formal/title_opening_progress.gd'
    t=new.get(k,src[k]).decode()
    t=edit(t,'static func ranking_keys(mode := "") -> Variant:','static func ranking_keys(mode:="",roster:Variant=null)->Variant:')
    t=edit(t,'\t\t\tkeys[leaf.left(-7)] = true','''			keys[leaf.left(-7)] = true
			if roster!=null:
				var key:=leaf.left(-7)
				roster[key]=int(roster.get(key,0))|(1 if leaf.ends_with(".a.save") else 2)
		elif roster!=null and leaf.ends_with(".marks.cfg"):
			roster[leaf.left(-10)]=4''')
    t=edit(t,'\t\t\tkeys[file.to_lower()] = true','\t\t\tkeys[file.to_lower()] = true\n\t\t\tif roster!=null:roster[file.to_lower()]=4')
    new[k]=t.encode()
    k='system/hub.gd'
    t=new[k].decode()
    stamp=t[t.index('static func _stamp(record'):t.index('const TitleProgress')].rstrip()
    new['fast/ranking.gd']=edit(read('rank.gdpart'),'#STAMP_SOURCE#',stamp).encode()
    t=edit(t,'\tvar keys: Variant = null if write else TitleProgress.ranking_keys()', '''	var roster:={}
	var keys:Variant=null if write else TitleProgress.ranking_keys("",roster)
	if keys==null:roster.clear()
	var pending:=PackedStringArray()''')
    t=edit(t,'''				var cap := -1
				for header in Store.view_headers(view,key):
					cap = maxi(cap,_stamp(header))
				if cap>=0:
					ranked.append({"key":key,"cap":cap})''','''				pending.append(key)''')
    t=edit(t,'\tranked.sort_custom(','''	if not pending.is_empty():
		ranked=preload("res://fast/ranking.gd").new().ranked(pending,roster)
	ranked.sort_custom(''')
    new[k]=t.encode()
