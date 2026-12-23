"""Last settings page and personal endings only. Runs after the curtain changes."""
from overlay import edit,read,block,add
from paths import sha
from textwrap import indent,dedent

RETIRED="r40/options/all.pcm"
RETIRE_PIN="46a392297bb409b23467fab9e77595d49e6b4d1c61acec7a316dc0ad1bb475da"

def settings(t):
    t=edit(t,'const ORDER := [0,1,9,2,3,4,5,6,7,8]',
        'const ORDER := [0,10,1,9,2,3,4,5,6,7,8]')
    for name,value in [('TABS','重制版功能'),('ENGLISH','Remastered'),('ICONS','quill'),
                       ('HINTS','攻略模式与立绘、CG 动效可分别设置。')]:
        ln=next(l for l in t.splitlines()if l.startswith('const '+name+' := ['))
        assert ln.endswith(']')
        t=edit(t,ln,ln[:-1]+',"'+value+'"]')
    t=edit(t,'"note_hover_pause":false}]','"note_hover_pause":false},\n\t{"motion_art":true}]')
    t=edit(t,'Rect2(41,128+58.65*ORDER.find(i),221,55)','Rect2(41,125+53.25*ORDER.find(i),221,50)')
    t=edit(t,'const SEARCH_TERMS := {','''const SEARCH_TERMS := {
	"攻略模式":"路线 角色 自动选择 仅提示 流程图 攻略目标 蓝钻 回收",
	"动态立绘与 CG":"动态立绘CG 动态 CG 立绘 事件图 动效 静态 原画 眨眼 口型 插画",''')
    t=edit(t,'\t_targets.append([index,"分类",_tabs[index]])','''	_targets.append([index,"分类",_tabs[index]])
	if index==REMAKE_TAB:
		_build_remake(page)
		return''')
    t=edit(t,'\tif _active==1: _preview.refresh()', '''	if _active==REMAKE_TAB and is_visible_in_tree():_refresh_remake()
	if _active==1: _preview.refresh()''')
    t=edit(t,'\tmatch _values.motion_quality:', '''	if not _values.motion_art and _values.motion_quality!="off":
		return "立绘和 CG 已关闭动效，可在「重制版功能」开启。"
	match _values.motion_quality:''')
    t=edit(t,'"Movie":"all","Effect":"stamp"','"Movie":"gain","Effect":"stamp"')
    return t+'\n'+read('remake_settings.gdpart')

def preferences(t):
    return edit(t,'\t_domain.text = "全通关进度" if _progress_active == CLEARED_PROGRESS else "我的进度"',
      '''	_domain.text = "全通关进度" if _progress_active == CLEARED_PROGRESS else "我的进度"
	if _active==REMAKE_TAB and is_visible_in_tree():_refresh_remake()''')

def sheets(t):
    # Cancel and hint-only return to the surface that invited the guide.
    # A successful plan uses dismiss() and keeps the player's chosen map open.
    t=edit(t,'func guide(return_id := "") -> void:', '''var _preferences_back:=Callable()

func guide(return_id := "", preferences_back:=Callable()) -> void:
	_preferences_back=preferences_back''')
    t=edit(t,'func cancel() -> bool:\n\tif not visible:\n\t\treturn false', '''func cancel() -> bool:
	if not visible:
		return false
	if mode=="Guide" and _preferences_back.is_valid():
		var resume:=_preferences_back
		dismiss()
		resume.call()
		return true''')
    return edit(t,'func dismiss() -> bool:\n','func dismiss() -> bool:\n\t_preferences_back=Callable()\n')

def motion(t):
    t=edit(t,'["motion_quality", "motion_title", "reduce_motion"]','["motion_quality", "motion_title", "reduce_motion", "motion_art"]')
    t=edit(t,'\tvar next_mode := _quality()', '''	var next_mode := _quality()
	# The title has its own choice. Turning off artwork must not force
	# the title, original stage effects or the film player to go static.
	if (_host._playing or _in_gallery()) and not _host._ui.values.get("motion_art",true):
		next_mode = "static"''')
    t=edit(t,'\t\t_stock_changed(restored)\n\tif _mode == "static":','''		_stock_changed(restored)
	# A first story visit can arrive directly from a live title.
	if _mode!="static" and _host._playing and not _host._ui.values.get("motion_art",true):
		_clear("static-art")
		_mode="static"
		_sync_pause()
	if _mode == "static":''')
    return t

def title(t):
    return edit(t,'var with_actors:bool=settings.get_value("formal_ui","motion_quality","auto")',
        'var with_actors:bool=settings.get_value("formal_ui","motion_art",true)!=false and settings.get_value("formal_ui","motion_quality","auto")')

def gallery(t):
    t=edit(t,'return not _settings.get("reduce_motion",false) and _settings.get("motion_quality","auto")',
           'return _settings.get("motion_art",true) and not _settings.get("reduce_motion",false) and _settings.get("motion_quality","auto")')
    t=edit(t,'else "动态效果已设为「原画」"', 'else "可在「重制版功能」开启动效" if not _settings.get("motion_art",true) else "动态效果已设为「原画」"')
    start=t.index('\tvar all_open:=opened.size()')
    stop=t.index('\t_hint("quill","播放 ED 后显示结尾定格。")',start)
    t=t[:start]+t[stop:]
    t=edit(t,'if (key=="all" and L.unlocked(_progress,_domain).size()!=7) or (key!="all" and not L.cleared(key,_progress,_domain)):return',
        'if key not in L.PEOPLE or not L.cleared(key,_progress,_domain):return')
    for a,b in [('882,182+i*86.,349,82','882,182+i*96.,349,95'),('Vector2(37,41),56','Vector2(37,47.5),60'),
                ('Rect2(82,0,220,82)','Rect2(82,0,220,95)'),('Rect2(305,30,21,21)','Rect2(305,37,21,21)')]:
        t=edit(t,a,b)
    return t

def viewer(t):
    return edit(t,'请在设置中开启动态效果并关闭「减少动态效果」',
        '在「重制版功能」开启动态立绘与 CG，并关闭「减少动态效果」')

def library(t):
    t=edit(t,',"all":"bg72b"','')
    # Old profiles may still contain BRANCH.all. Leave that field alone,
    # without ever using it to infer ownership of the seven original EDs.
    t=t[:t.index('static func mark_once(')]
    return t+'''static func mark_once(profile: Dictionary, mode: String, key: String, verified_ai: bool) -> bool:
	if mode!="personal" or key not in PEOPLE:
		return false
	if key=="ai":
		if not verified_ai:return false
	elif not Progress.has_return(key,profile):
		return false
	return mark(profile,BRANCH,key)
'''

def completion(t):
    t=block(t,'\tif _host._current_product=="main" and (key in ["ot-main-reset"','func observe_receipt(','')
    t=edit(t,'var _grand:=false\nvar _prior:Array=[]\nvar _previous_epoch:=""\n','')
    t=edit(t,'\t_hero=""\n\t_grand=false','\t_hero=""')
    t=edit(t,'\t\tvar prior:=_prior if _previous_epoch==_started else L.unlocked(progress,mode)\n','')
    t=edit(t,'var update:=L.mark_once(progress,mode,candidate,ai,prior)\n\t\t\tif update.write:',
        'if L.mark_once(progress,mode,candidate,ai):')
    t=edit(t,'\t\t\t_grand=update.grand\n','')
    t=edit(t,'_photo_done.bind(key),CONNECT_ONE_SHOT','_photo_done,CONNECT_ONE_SHOT')
    return block(t,'\tif key=="all":FX.cue("all")','func _clear() -> void:', '''	if key in L.PEOPLE:FX.cue("finish")

func _photo_done() -> void:
	if _hero.is_empty():_other()
	else:_benefits()''')

def photo(t):
    t=edit(t,'var _birds: Array[Control]=[]\n','')
    t=edit(t,'\t_birds.clear()\n','')
    t=edit(t,'var texture:=H.paper_texture() if key=="all" else Library.photo(key)','var texture:=Library.photo(key)')
    t=block(t,'func _grand() -> void:','func _process(_dt:float) -> void:','')
    for a,b in [('\tif key=="all":','\t_paint(4.0 if still else 0.0)'),('\tif _key=="all":','\tif frozen:set_process(false)')]:
        i=t.index(a)
        j=t.index('\telse:\n',i)+len('\telse:\n')
        k=t.index(b,j)
        t=t[:i]+indent(dedent(t[j:k]),'\t')+t[k:]
    return t

def tones(t):
    t=edit(t,', "all":"全通纪念"','')
    return edit(t,'''		for fanfare: String in ["finish","all"]:
			if key != fanfare and _bank.has(fanfare):
				_cut(_bank[fanfare])''','''		if key!="finish" and _bank.has("finish"):
			_cut(_bank["finish"])''')

def help_text(t):
    t=edit(t,'七条个人线全部通关后，可再次观看全通画面。','每条个人线通关后，可在这里重温她的结局。')
    return edit(t,'"prefs":["系统设置","左侧切换分类。','"prefs":["系统设置","在「重制版功能」中选择攻略目标，或切换立绘与 CG 的动效。","左侧切换分类。')

def install(src,new):
    for key,operation in {'system/settings':settings,'formal/ui/preferences':preferences,
        'flowchart/flow_sheets':sheets,'motion/bridge':motion,'formal/title_startup':title,
        'gallery/gallery':gallery,'gallery/viewer':viewer,'formal/ui/ending/library':library,'formal/ui/ending/photo':photo,
        'formal/ui/story_completion':completion,'formal/ui/interface_audio':tones,
        'system/help':help_text}.items():
        k=key+'.gd'
        s=(new[k] if k in new else src[k]).decode('utf8')
        final=operation(s)
        assert s!=final and all(x not in final for x in ('七线全通','七 线 全 通','_grand','全通画面','全通纪念','AllClear')),k
        new[k]=final.encode('utf8')
    # src is a fresh in-memory PCK parse. Never touch the original file.
    assert RETIRED not in new and sha(src[RETIRED])==RETIRE_PIN
    del src[RETIRED]
