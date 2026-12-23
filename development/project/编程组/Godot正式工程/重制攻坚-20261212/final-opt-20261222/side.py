"""Keep a Misaki route's tables per-call, from admission through final ownership."""
from overlay import edit,read

def install(src,new):
    new['fast/side.gd']=read('fast/side.gd').encode()
    k='formal/otv_route_owner.gd'
    t=new[k].decode()
    t=edit(t,'\tvar view := View.new()', '''	var side:=preload("res://fast/side.gd")
	var mode:int=side.policy()
	var books:=[]
	for file:String in [STAGE_FILE,ACTORS_FILE,Bgm.FILE,Se.FILE]:
		var book=side.new()
		book.begin(data.path_join(file),mode)
		books.append(book)
	var result:=_bind(host,dialogue,data,manifest,catalog,books)
	for book in books:book.join()
	return result


static func _bind(host,dialogue:Control,data:String,manifest:Dictionary,catalog,books:Array)->Dictionary:
	var view := View.new()''')
    t=edit(t,'data.path_join(ROUTE_FILE), ROUTE_SHA, catalog):','data.path_join(ROUTE_FILE), ROUTE_SHA, catalog, books[0], books[1]):')
    t=edit(t,'bgm.configure(data, manifest, BGM_SHA)','bgm.configure(data, manifest, BGM_SHA,books[2])')
    t=edit(t,'se.configure(data, manifest, SE_SHA)','se.configure(data, manifest, SE_SHA,books[3])')
    new[k]=t.encode()
    for name in ('bgm','se'):
        k='formal/otv_'+name+'_program.gd'
        t=edit(new[k].decode(),'sha:String)->bool:', 'sha:String,ahead=null)->bool:')
        t=edit(t,'=FastLedger.document(path)','=ahead.take(path) if ahead!=null else FastLedger.document(path)')
        for field,item in [('pins[a.id]','r'),('scenes[s.scene]','s'),('tracks[key]','t')]:
            t=edit(t,field+'='+item+'.duplicate(true)',field+'='+item+' if '+item+'.is_read_only() else '+item+'.duplicate(true)')
        new[k]=t.encode()
    k='formal/otv_full_stage_host.gd'
    t=new[k].decode()
    t=edit(t,'route_sha:String,catalog)->bool:', 'route_sha:String,catalog,stage_book=null,actors_book=null)->bool:')
    t=edit(t,'FastArchive.get_file_as_string(stage_path).is_empty()', 'FastArchive.get_size(stage_path)<=0')
    t=edit(t,'var d:Variant=FastLedger.document(stage_path);','var d:Variant=stage_book.take(stage_path) if stage_book!=null else FastLedger.document(stage_path);')
    t=edit(t,'actors.configure(character_path,character_sha,catalog,_front.get_node("actors"),_spare.get_node("actors"))',
            'actors.configure(character_path,character_sha,catalog,_front.get_node("actors"),_spare.get_node("actors"),actors_book)')
    # Both views are read-only. The only saved-row consumer receives its own
    # snapshot at restoration, instead of cloning all 2,222 rows on startup.
    t=edit(t,'_scenes[s.scene]=s.duplicate(true)','_scenes[s.scene]=s')
    new[k]=t.encode()
    k='formal/otv_route_saved_stage.gd'
    new[k]=edit(new.get(k,src[k]).decode(),'return stage.saved_row_index.get(id, {})','return stage.saved_row_index.get(id, {}).duplicate(true)').encode()
    k='formal/otv_character_action_model.gd'
    t=new[k].decode()
    t=edit(t,'func configure(path:String,sha:String)->bool:',
        'func configure(path:String,sha:String,ahead=null,rows=null)->bool:')
    t=edit(t,'var d:Variant=FastLedger.document(path)','var d:Variant=ahead.take(path) if ahead!=null else FastLedger.document(path)')
    t=edit(t,'  definitions[k]=a.duplicate(true)\n return true',
        '  if not a.is_read_only():FastLedger.seal(a)\n  definitions[k]=a\n if rows!=null:rows.append(d.get("scenes"))\n return true')
    t=edit(t,' definitions={};last_error=""',' _tracks.clear()\n definitions={};last_error=""')
    t=edit(t,'last_error=reason;definitions={};return false','last_error=reason;definitions={};_tracks.clear();return false')
    start=t.index(' var vals:Dictionary={}')
    end=t.index(' return {"action":action',start)
    t=t[:start]+' var vals:=_sample_axes(k,a,frame)\n'+t[end:]
    new[k]=(t+'\n\n'+read('motion_keys.gdpart')).encode()
    k='formal/otv_character_stage.gd'
    t=edit(new[k].decode(),'spare:Node2D)->bool:\n if not _model.configure(path,sha):return false\n var d:Dictionary=FastLedger.document(path);_pins={}\n for s:Dictionary in d.scenes:',
        '''spare:Node2D,ahead=null)->bool:
 var rows:=[]
 if not _model.configure(path,sha,ahead,rows) or rows.size()!=1 or not rows[0] is Array:return false
 _pins={}
 for s:Dictionary in rows[0]:''')
    t=edit(t,'_pins[r.id]={"scene":s.scene,"row":r.duplicate(true)}','_pins[r.id]={"scene":s.scene,"row":r}')
    new[k]=t.encode()
    k='fast/sound_checks.gd'
    new[k]=read(k).encode()
    k='formal/otv_pcm_preflight.gd'
    t=edit(new[k].decode(),'\tvar record := FastData.wave_info(path)','''	return matches_path(path,pin,frames)


static func matches_path(path:String,pin:Dictionary,frames:int)->bool:
	if frames<1 or path.is_empty():return false
	var record := FastData.wave_info(path)''')
    t=edit(t,'\tvar frame_bytes := channels * 2','''	# Only the release's measured PCM32 -> mixer representation is
	# also admissible here. Other 32-bit media take the regular decoder.
	var folded:=record.size()==11
	var width:=4 if folded else 2
	if folded and (record[5]!=32 or record[6]!=frames or record[8]!=44+2*channels*frames or record[3]!=channels or record[4]!=sample_rate):return false
	var frame_bytes := channels * width''')
    new[k]=edit(t,'header.decode_u16(34) == 16','header.decode_u16(34) == 8*width').encode()
    k='formal/otv_full_scene_view.gd'
    t=edit(new.get(k,src[k]).decode(),' if not stage_pilot.scene_preflight(sn,admit.get("allow_actor_count_projection")==true).ok:', ''' var checks:=preload("res://fast/sound_checks.gd").new()
 checks.begin(host._catalog,sn,bgm_plan,se_plan)
 var report:Dictionary=stage_pilot.scene_preflight(sn,admit.get("allow_actor_count_projection")==true)
 checks.finish()
 if not report.ok:''')
    for fn,music in [('BgmRuntime','true'),('SeRuntime','false')]:
        op=fn+'.media_check(host,t)'
        t=edit(t,'func(t):return '+op,'func(t):return checks.available(host._catalog,t,'+music+') or '+op)
    new[k]=t.encode()
