"""Isolated game probes with audio routed only to Dummy, no personal data."""
from wingguide_qa import *
def run(label,script,*args):
    assert re.fullmatch('[a-z_]+',script)
    personal='personal'in args
    patch=next((QA/'map'/(k[2:]+'.pck') for k in args if k.startswith('p=')),None)
    if script=='recover':
        # Redirect just the first attempt. Never rename or edit the actual ED.
        pk,h,_=pck()
        base=pk.parse(patch.read_bytes()) if patch else {}
        key='formal/ui/ending/film.gd'
        text=(base.get(key) or pk.parse((GAME/PCK).read_bytes())[key]).decode()
        text=edit(text,'\t\t_failed=false\n\t\t_paused=false',
            '\t\tif not has_meta("fault_qa"):\n\t\t\tmovie_path+=".missing"\n\t\t\tset_meta("fault_qa",true)\n\t\t_failed=false\n\t\t_paused=false')
        patch=QA/'map'/(label+'.pck')
        safe_write(patch,pk.encode(h,base|{key:text.encode()}))
    if 'spans' in args:
        import meter
        assert patch and script=='bench'
        pk,h,_=pck()
        patch,_,_=meter.instrument(label,base=pk.parse(patch.read_bytes()))
    code=source('curtain_'+script,personal,patch)
    if 'expire' in args:
        assert script=='bench' and not patch and personal and 'natural' in args
        # Exercise the real expiry path without sleeping at the title for
        # 90 seconds. No change to the system clock or the installed code.
        code=edit(code,'\tdata.warm=[game._shared_opening', '''	var buffer=game.get_node_or_null("/root/WinglessBoot/TitleBuffer")
	if not check(data.has("reserve") and buffer!=null and buffer._active and buffer._expires>Time.get_ticks_msec()+70000,"reserved"):return
	buffer._expires=Time.get_ticks_msec()-1
	if not check(await wait_until(func():return not game.has_node("/root/WinglessBoot/TitleBuffer"),2300) and not catalog.has_meta(&"wingless_opening_preflight") and store._first_images.is_empty(),"expired"):return
	data.warm=[game._shared_opening''')
        code=edit(code,'\tdata.timeline=timeline\n','\tdata.timeline=timeline\n\tif not check(data.get("used",-1)==0 and data.retained==[0,false,0],"cold-path"):return\n')
    if script=='instant':
        assert personal
        code=edit(code,'\tdrive.call_deferred()','\tinstant.call_deferred()')
        code=edit(code,'if n.scene_file_path=="res://formal/player.tscn":game=n)',
            'if n.scene_file_path=="res://formal/title_startup.tscn":_prior_title=n\n\t\tif n.scene_file_path=="res://formal/player.tscn":game=n)')
    if 'spans' in args:
        code=edit(code,'\tvar pt:=w.get_stretch_transform()', '\tload("res://fast/qa_span.gd").arm()\n\tvar pt:=w.get_stretch_transform()')
        code=edit(code,'\tdata.gaps=_gaps', '\tload("res://fast/qa_span.gd").flush(folder.path_join("first.spans"))\n\tdata.gaps=_gaps')
    if script=='names':
        from curtain_names import reviewed
        _,options,cases=reviewed()
        code=edit(edit(code,'@@CASES@@',json.dumps(cases)),'@@OPTIONS@@',json.dumps(options))
    code=edit(code,'func _process(_dt:float)->void:\n','func _process(_dt:float)->void:\n\twatch_maker()\n')
    code=edit(code,'func run_case()->void:',read('curtain_probe.gdpart')+'\nfunc run_case()->void:')
    limit=330 if 'full'in args else 180
    code=edit(code,'deadline=Time.get_ticks_msec()+142000','deadline=Time.get_ticks_msec()+'+str(limit*1000))
    extra={'WFO_MAP':' '.join(args)}
    if patch:extra['WFO_MOUNT']='1'
    seed=None if personal else cleared
    if script=='reboot':
        prior=next(k[6:] for k in args if k.startswith('prior='))
        assert not personal and re.fullmatch(r'remCG[A-Za-z0-9_-]*',prior)
        last=QA/'windows'/prior/'map'
        previous=load(last/'result.json')
        assert previous['ok'] and previous['pin']==digest(GAME/PCK) and previous.get('change')==(digest(patch) if patch else None)
        def seed(out):
            from take_evidence import regular
            cleared(out)
            cfg=Path(PROFILE)/'formal-saves-cleared/settings.cfg'
            payload=regular(last/cfg,QA).read_bytes()
            assert b'motion_art=false' in payload and b'motion_quality="low"' in payload
            safe_write(out/cfg,payload)
    data=run_case(label,'map',code.encode('utf8'),limit+12,seed=seed,extra=extra)
    if patch:assert data['change']==digest(patch)
    print(label,script,len(data['checks']),list(data.get('screens',{})),data.get('start',[]),flush=True)
if __name__=='__main__':run(*sys.argv[1:])
