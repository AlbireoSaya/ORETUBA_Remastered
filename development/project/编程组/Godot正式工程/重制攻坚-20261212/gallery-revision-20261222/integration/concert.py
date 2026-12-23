"""Link six admitted Prelude originals and the six requested performances."""
import json
import re
import source as b
M=b.PREFIX
CLOCKS={624:'stance',625:'stance',626:'stance',984:'aloft',1097:'rise',1143:'live'}
ADMISSION='7e8c3130dead2d9176a8e36b6ce3706a73557f80081c5361f83950c1967aa6a9'
CUES={'p01_01d.sob:13560':(1111,0),'p03_01d.sob:14756':(1111,0),
      'p02_01a.sob:4856':(1143,0),'p02_01a.sob:5516':(1143,1),
      'p02_01e.sob:6256':(1143,0),'p02_01e.sob:7204':(1143,1)}
def collect(links):
    data=b.DATA/'prelude-image-admission'
    assert b.sha((data/'index.json').read_bytes())==ADMISSION
    pins={p['scene']:p for p in b.load(data/'index.json')['scenes']}
    entries={}
    for slot in [1111,1143]:
        g=links['gallery'][b.picture[slot]]
        assert g['mode']=='motion' and not b.uses_by_slot.get(slot)
        for old in b.mapping[slot]['calls']:
            request=old['request']
            assert old['status']=='held_prelude_activation' and old['rated_script'] is False
            scene=request['scene']
            pc=request['site']['pc']
            site=f'{scene}:{pc}'
            assert request['use_id'] is None and request['source']=='Prelude' and request['role']=='shot_named'
            assert site not in entries and CUES[site][0]==slot
            pin=pins[scene]
            path=data/pin['file']
            assert b.sha(path.read_bytes())==pin['sha256']
            doc=b.load(path)
            call=doc['calls'][str(pc)]
            group='p01-next' if scene.startswith('p01') else 'p02-p04-next'
            program=b.GAME/'prelude-source/stage-work'/group/(scene[:-4]+'-stage-program.json')
            assert b.sha(program.read_bytes())==doc['stage_sha256']
            action,=[row for row in b.load(program)['rows'] if row['pc']==pc]
            assert action['source_sha256']==doc['source_sha256']==pin['source_sha256']
            assert action['id']==call['stage_id']==call['step'] and not call['held']
            assert all(action[k]==call[k] for k in ['method','callee','raw_sha256','raw_span_sha256'])
            assert call['method']=='shot_named' and call['callee']==97920
            args=action['args']
            assert args['asset_key']==request['asset_key'] and args['clear_actors'] and args['group']==1
            assert args.get('processing_word',0)==CUES[site][1]
            row,=[r for r in call['rows'] if r['request']['role']=='named_picture']
            assert row['request']==(request|{'role':'named_picture'})
            assert row['operation']=='file' and row['proof']=='exact_named_stage_wrapper_literal'
            assert row['geometry']=={'native_origin':[0,0],'native_size':[800,600]}
            part=row['parts']['main']
            original=(b.DATA/'image-library'/part['path']).read_bytes()
            assert b.sha(original)==part['sha256']==old['part'] and len(original)==part['bytes']
            assert part['raster_size']==old['raster'] and g['rect']==[0,0,800,600]
            entries[site]=dict(id=g['id'],mode='motion',request=row['request'],rect=g['rect'],
                sha=part['sha256'],size=part['raster_size'],processing_word=args.get('processing_word',0),
                source_sha256=doc['source_sha256'],raw_sha256=call['raw_sha256'],admission_index_sha256=ADMISSION)
    assert entries.keys()==CUES.keys()
    links['prelude']=entries

def install(revision,links,out,sources):
    receipt=b.P/'performance'/revision/'manifest.json'
    manifest=b.load(receipt)
    assert manifest['version']==revision and manifest['base']==b.PIN
    assert {int(k):v for k,v in manifest['slots'].items()}==CLOCKS
    root=b.T/'performance'/revision/'project'
    expected={M+v+'.'+ext for v in set(CLOCKS.values()) for ext in ['bin','gdshader']}|{M+'surface.gd',M+'beat.gd'}
    assert manifest['files'].keys()==expected
    assert {k.relative_to(root).as_posix() for k in root.rglob('*') if k.is_file()}==expected
    assert expected&b.F.keys()=={M+'surface.gd'}
    for k,digest in manifest['files'].items():
        raw=(root/k).read_bytes()
        assert b.sha(raw)==digest
        out[k]=raw
    sources[f'performance/{revision}/manifest.json']=b.sha(receipt.read_bytes())
    for name in ['concert.py','prelude.gd.inc']:
        sources['integration/'+name]=b.sha((b.HERE/name).read_bytes())
    sources['prelude-image-admission/index.json']=ADMISSION
    text=out[M+'surface.gd'].decode()
    table=json.loads(re.search(r'^const PERF_CARD := (.*)$',text,re.M)[1])
    assert table=={b.cards[links['gallery'][b.picture[k]]['id']]['sha256']:v for k,v in CLOCKS.items()}
    perf=json.loads(re.search(r'^const PERF := (.*)$',text,re.M)[1])
    for shader,record in perf.items():
        assert record[0]==b.sha(out[M+shader+'.gdshader'])
        assert record[3]==b.sha(out[M+shader+'.bin']) and record[4]==len(out[M+shader+'.bin'])
    collect(links)
    sites={k:v['request']['asset_key'] for k,v in links['prelude'].items()}
    out[M+'contract.gd']+=b'\nconst PRELUDE := '+b.pack(sites).strip()+b'\n'
    def change(key,old,new):
        assert out[key].count(old.encode())==1,(key,old)
        out[key]=out[key].replace(old.encode(),new.encode())
    out[M+'hooks.gd']+=b'\n'+(b.HERE/'prelude.gd.inc').read_bytes()
    for stage in ['candidate_stage_p01.gd','candidate_stage_p020304.gd']:
        change(stage,'const PortraitHooks :=','const EventHooks := preload("res://motion/events/hooks.gd")\nconst PortraitHooks :=')
        change(stage,' super.rerender(index)\n',' super.rerender(index)\n EventHooks.prelude(self,index)\n')
    e='motion/events.gd'
    change(e,'const Motion :=','const Beat := preload("res://motion/events/beat.gd")\nconst Motion :=')
    change(e,'\tvar entry: Dictionary = _links.story.get(str(int(req.use_id)),{})','''	var entry: Dictionary
	if marker.has("prelude"):
		entry = _links.get("prelude",{}).get(marker.prelude,{})
		for field: String in ["source_sha256","raw_sha256","admission_index_sha256","processing_word"]:
			if not marker.has(field) or not entry.has(field) or not _same(marker[field],entry[field]):
				return
	else:
		entry = _links.story.get(str(int(req.use_id)),{})''')
    change(e,'\tif node is Sprite2D:', '''	if node is TextureRect and marker.has("prelude"):
		return Hooks.prelude_ready(node,marker)
	if node is Sprite2D:''')
    change(e,'\tcard.rect = entry.rect','''	card.rect = entry.rect
	if record.marker.has("prelude") and entry.request.asset_key == "Prelude:PIC.LPK/miy55.elg":
		card.performance_scene = entry.request.scene
		card.concert_mono = entry.processing_word == 1
		record.concert_scene = card.performance_scene''')
    change(e,'\trecord.state.t = record.time\n\tlayer.apply_frame', '''	record.state.t = record.time
	if record.has("concert_scene"):
		record.state.concert_beat = Beat.sample(node,record.concert_scene)
	layer.apply_frame''')
    change(e,'\t\t\trecord.state.t = record.time\n\t\t\tlayer.apply_frame','''			record.state.t = record.time
			if record.has("concert_scene"):
				record.state.concert_beat = Beat.sample(record.node.get_ref(),record.concert_scene)
			layer.apply_frame''')
    change(M+'surface.gd','\t_lash_reference(card)','''	if _performance == "live":
		_mat.set_shader_parameter(&"concert_mono",bool(card.get("concert_mono",false)))
	_lash_reference(card)''')
