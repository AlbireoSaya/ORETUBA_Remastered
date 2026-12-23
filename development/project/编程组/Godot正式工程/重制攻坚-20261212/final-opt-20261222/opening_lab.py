"""Compare time to tap, first opening media, handoff and first full line."""
from landing import *
from cold import warm_from
def tune(data,out,opts):
    k='formal/main_opening_player.gd'
    t=data[k].decode()
    src='[SESSION_PATH, PREPARE_PATH, CATALOG_PATH, PRESENTATION_PATH]'
    if 'picture' in opts:t=edit(t,src,'[PRESENTATION_PATH, CATALOG_PATH, SESSION_PATH, PREPARE_PATH]')
    if 'catalog' in opts:t=edit(t,src,'[CATALOG_PATH, SESSION_PATH, PRESENTATION_PATH, PREPARE_PATH]')
    if 'archive' in opts:t=edit(t,src,'["res://formal/ot_approx_program.gd", SESSION_PATH, PREPARE_PATH, CATALOG_PATH, PRESENTATION_PATH]')
    if 'pool' in opts:t=edit(t,'load_threaded_request(path, "Script", false)','load_threaded_request(path, "Script", true)')
    if t.encode()!=data[k]:out[k]=t.encode()
    if 'guide' in opts:
        k='formal/session.gd'
        t=data[k].decode()
        t=edit(t,'return preload("res://formal/flow_guide_run.gd").new().plan','return load("res://formal/flow_guide_run.gd").new().plan')
        out[k]=t.encode()
    if 'hold' in opts:
        k='formal/player.gd'
        out[k]=(data[k]+b'\nconst GuideProgram:=preload("res://formal/flow_guide_run.gd")\n')
    if 'witness' in opts:
        k='formal/main_opening_stage_witness.gd'
        out[k]=edit(data[k].decode(),'var program = preload("res://formal/ot_approx_program.gd").new()','var program = load("res://formal/ot_approx_program.gd").new()').encode()
    if 'spread' in opts:
        k='formal/title_startup.gd'
        out[k]=edit(data[k].decode(),'\tvar prepared := _opening.poll_resources()','''	var prepared := _opening.poll_resources()
	if not _hold_player_for_probe and not _hold_player_for_bg01 and _opening._scripts.has(OpeningPlayer.SESSION_PATH) and _opening._scripts.has(OpeningPlayer.CATALOG_PATH):
		_request_player()''').encode()
def marks(data,out):
    k='formal/ot_opening_source_wait.gd'
    t=data[k].decode()
    t=edit(t,'\tvar approved := Pictures.opening_plan','''	var start:=Time.get_ticks_usec()
	var prev:=start
	var signatures:=0
	var sounds:=0
	var approved := Pictures.opening_plan''')
    t=edit(t,'\tvar count:=0','''	var pic:=Time.get_ticks_usec()-prev
	var count:=0''')
    t=edit(t,'\t\tvar physical:String','''		prev=Time.get_ticks_usec()
		var physical:String''')
    t=edit(t,'\t\tif path.ends_with(".png"):','''		signatures+=Time.get_ticks_usec()-prev
		prev=Time.get_ticks_usec()
		if path.ends_with(".png"):''')
    t=edit(t,'\t\tcount+=1\n\treturn {"ok":true','''		sounds+=Time.get_ticks_usec()-prev
		count+=1
	print("SPAN media ",[start,pic,signatures,sounds,Time.get_ticks_usec()-start,count])
	return {"ok":true''')
    out[k]=t.encode()
    k='formal/main_opening_player.gd'
    t=out.get(k,data[k]).decode()
    for key in ['_pending[path] = true','_scripts[path] = script','_early_session = _session_worker.wait_to_finish()','_early_catalog = _catalog_worker.wait_to_finish()']:
        indent,=re.findall(r'^(\t+)'+re.escape(key),t,re.M)
        t=edit(t,key,key+'\n'+indent+'print("SPAN ","'+key.split(" ")[0]+' ",Time.get_ticks_usec(),'+('path'if '[path]'in key else '""')+')')
    out[k]=t.encode()

def run(label,*options):
    pk,head,_=pck()
    src=pk.parse((GAME/PCK).read_bytes())
    out={}
    tune(src,out,options)
    marks(src,out)
    k='formal/ot_opening_source_wait.gd'
    if b'_first_images' in src['formal/unified_picture_store.gd']:
        out[k]=edit(out[k].decode(),'\tvar approved := Pictures.opening_plan','''	print("SPAN initial ",store._first_images.size())
	var approved := Pictures.opening_plan''').encode()
    if 'jobs' in options:
        k='formal/ot_opening_source_wait.gd'
        t=out[k].decode()
        t=edit(t,'\tif queued:store.finish_caption_reads()', '''	if queued:
		print("SPAN captions ",store._opening_batch._paths.size())
		store.finish_caption_reads()''')
        t=edit(t,'\treturn {"ok":true,"status":"source_media_verified_candidate_held"', '''	var from_time:=Time.get_ticks_usec()
	var jobs:=Pictures._start_opening_backgrounds(catalog,plan)
	var at:=Time.get_ticks_usec()
	var entries:=Pictures.OpeningBackgrounds.finish(jobs,true)
	print("SPAN backgrounds ",[at-from_time,Time.get_ticks_usec()-at,entries.size()])
	for id:Variant in entries:
		var item=entries[id]
		var row:=FastArt.info(item.path)
		print("SPAN bg ",[id,item.sha.left(12),item.bytes,item.raster,item.image!=null,item==jobs.main_job,row.size(),row[4] if row.size()>4 else -1])
	return {"ok":true,"status":"source_media_verified_candidate_held"''')
        out[k]=t.encode()
    helper=QA/(label+'.opening.pck')
    safe_write(helper,pk.encode(head,out))
    prior=next((v.split('=',1)[1] for v in options if v.startswith('--prior=')),None)
    def seed(folder):
        if prior:warm_from(folder,QA/'windows'/prior/'enter')
        if 'static' in options:
            from take_evidence import PROFILE
            safe_write(folder/PROFILE/'settings.cfg',b'[formal_ui]\nmotion_quality="off"\n')
    t=code_for(False,helper)
    r=run_case(label,'enter',t.encode(),80,seed=seed,extra={'STORY_MODE':'live','WFO_MOUNT':'1'})
    path=QA/'windows'/label/'enter'
    lines=[line[5:] for line in (path/'engine.log').read_text('utf8').splitlines() if line.startswith('SPAN ')]
    print(label,{k:r[k]//1000 for k in ('title','intent','early','first_media','handoff','ready','admitted','first')},lines[-2:],flush=True)
    assert r['checks']['home'] and r['checks']['steady'] and r['first_media'] and r['all_ages']
    save_json(path/'launch.json',dict(options=options,events=lines))
if __name__=='__main__':run(*sys.argv[1:])
