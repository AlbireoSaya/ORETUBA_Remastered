"""Four additional Prelude sites with a confirmed standalone dialogue interval."""
import json
import source as b
import concert

CUES={'03_03b.sob:104':(652,0),'03_03b.sob:1028':(652,0),
      'p03_01d.sob:16908':(1134,0),'p04_01c.sob:11092':(1134,0)}
STAGE={'03_03b.sob':('art-work/chapter03-stage-next','candidate_stage_03.gd'),
       'p03_01d.sob':('stage-work/p02-p04-next','candidate_stage_p020304.gd'),
       'p04_01c.sob':('stage-work/p04-trans69-next','candidate_stage_p04trans69.gd')}
LINES={104:[232],1028:[1124,1216,1308,1400,1492,1584,1676,1780],
       16908:[17056,17148,17240,17332,17424],11092:[11184,11276]}
STEPS={104:[104,156,352],1028:[1028,1080,1876],16908:[16908,16976,17016,17548],11092:[11092,11144,11376]}

def collect(links):
    data=b.DATA/'prelude-image-admission'
    assert b.sha((data/'index.json').read_bytes())==concert.ADMISSION
    pins={p['scene']:p for p in b.load(data/'index.json')['scenes']}
    entries=links['prelude']
    assert entries.keys()==concert.CUES.keys()
    for site,(slot,word) in CUES.items():
        scene,s=site.split(':')
        pc=int(s)
        directory,stage=STAGE[scene]
        chapter=scene=='03_03b.sob'
        preparation=pc==16908
        pin=pins[scene]
        script=data/pin['file']
        assert b.sha(script.read_bytes())==pin['sha256']
        registry=b.load(script)
        act=registry['calls'][s]
        path=b.GAME/'prelude-source'/directory/(scene[:-4]+'-stage-program.json')
        assert b.sha(path.read_bytes())==registry['stage_sha256']
        program=b.load(path)
        seq=program['rows']
        pos=next(j for j,r in enumerate(seq) if r['pc']==pc)
        row=seq[pos]
        assert [item['pc'] for item in seq[pos:pos+len(STEPS[pc])]]==STEPS[pc]
        assert seq[pos+len(STEPS[pc])-2]['method']=='stage_wait'
        assert registry['source_sha256']==program['source_sha256']==pin['source_sha256']==row['source_sha256']
        assert row['id']==act['stage_id'] and not act['held']
        assert act['step']==f'prelude:{scene}:'+('pc:' if chapter else 'call:')+s
        assert all(act[k]==row[k] for k in ('method','callee','raw_sha256','raw_span_sha256'))
        assert act['method']==('bg_prepare' if preparation else 'shot_named')
        assert act['callee']==(39472 if preparation else 97920)
        assert row['args']['group']==1 and row['args'].get('processing_word',0)==word
        if preparation:
            assert seq[pos-2]['args'].get('clear_actors') and seq[pos-2]['pc']==16736
            assert [a['pc'] for a in seq[pos-7:pos]]==[16224,16264,16336,16468,16672,16736,16776]
            assert seq[pos-7]['args']['clear_actors']
            cross=seq[pos+1]
            assert cross['method']=='cross' and cross['args']['transition']=='strips86'
            assert cross['args']['wait_inline'] and cross['args']['duration_ms']==500
            assert seq[pos+3]['method']=='quake' and seq[pos+4]['method']=='solid_prepare'
        else:
            assert row['args']['clear_actors'] and row['args']['transition'] in ('cross','rule')
        script=b.load(b.GAME/'prelude-source/integration/full-pack/scenes'/(scene+'.json'))
        source=script.get('prelude_source_sha256',script.get('source_sha256'))
        assert source==row['source_sha256']
        walk=script['steps']
        after=next(n for n,step in enumerate(walk) if step['id']==act['step'])
        prefix=f'prelude:{scene}:'+('pc:' if chapter else 'text:')
        ids=[prefix+str(n)+('' if chapter else ':0') for n in LINES[pc]]
        found=[p['id'] for p in walk[after:] if p['kind']=='line'][:len(ids)]
        assert ids==found
        prior,=[o for o in b.mapping[slot]['calls'] if o['request']['scene']==scene and o['request']['site']['pc']==pc and o['request']['source']=='Prelude']
        assert prior['rated_script'] is False and prior['status']=='held_prelude_activation'
        assert prior['request']['role']==act['method'] and prior['request']['use_id'] is None
        role='background_prepare' if preparation else 'named_picture'
        admitted,=[a for a in act['rows'] if a['request']['role']==role]
        request=admitted['request']
        assert request==prior['request']|{'role':role}
        assert request['asset_key']==row['args']['asset_key']
        assert admitted['proof']=='exact_named_stage_wrapper_literal' and admitted['operation']=='file'
        assert admitted['geometry']=={'native_origin':[0,0],'native_size':[800,600]}
        img=admitted['parts']['main']
        original=(b.DATA/'image-library'/img['path']).read_bytes()
        assert b.sha(original)==img['sha256']==prior['part'] and len(original)==img['bytes']
        assert img['raster_size']==prior['raster']
        g=links['gallery'][b.picture[slot]]
        assert g['mode']=='motion' and g['rect']==[0,0,800,600]
        if slot==652:
            for uid in ('29833','29838'):
                call=b.links['story'][uid]
                assert call['mode']=='motion' and call['id']==g['id']
                assert (call['sha'],call['size'],call['rect'])==(img['sha256'],img['raster_size'],g['rect'])
        else:
            assert img['sha256']==g['image']['sha256'] and img['raster_size']==g['image']['size']
        entries[site]=dict(id=g['id'],mode='motion',request=request,rect=g['rect'],sha=img['sha256'],
            size=img['raster_size'],processing_word=word,source_sha256=registry['source_sha256'],
            raw_sha256=act['raw_sha256'],admission_index_sha256=concert.ADMISSION)
    assert entries.keys()==concert.CUES.keys()|CUES.keys()

def apply(links,out,sources):
    sources['integration/additional.py']=b.sha((b.HERE/'additional.py').read_bytes())
    def replace(key,prior,latest):
        assert out[key].count(prior)==1,(key,prior[:60])
        out[key]=out[key].replace(prior,latest)
    def sites():
        return b.pack({k:v['request']['asset_key'] for k,v in links['prelude'].items()}).strip()
    prev=sites()
    collect(links)
    replace(b.PREFIX+'contract.gd',prev,sites())
    hook=b.PREFIX+'hooks.gd'
    replace(hook,b'or req.role != "named_picture":',b'or req.role not in ["named_picture","background_prepare"]:')
    replace(hook,b'if Contract.PRELUDE.get(site) != req.asset_key',b'''if (req.role == "background_prepare") != (site == "p03_01d.sob:16908"):
		return
	if Contract.PRELUDE.get(site) != req.asset_key''')
    replace(hook,b'if stage.page_nodes[index] != node.get_parent()',b'''if marker.prelude in ["03_03b.sob:104","03_03b.sob:1028","p03_01d.sob:16908","p04_01c.sob:11092"]:
		# A prepared spare page is inert until the original stage promotes
		# it and finishes the transition. Suppress all actor composites.
		if not stage.pages[index].actors.is_empty() or stage.page_nodes[index].get_child_count() != 1:
			return false
		if stage.displays[index].material != null or stage.displays[index].modulate.a < 1.:
			return false
	if stage.page_nodes[index] != node.get_parent()''')
    for stage in ('candidate_stage_03.gd','candidate_stage_p04trans69.gd'):
        replace(stage,b'const PortraitHooks :=',b'const EventHooks := preload("res://motion/events/hooks.gd")\nconst PortraitHooks :=')
        replace(stage,b' super.rerender(index)\n',b' super.rerender(index)\n EventHooks.prelude(self,index)\n')
