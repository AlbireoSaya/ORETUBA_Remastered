"""S1 r05 verification. Metadata and signed QA telemetry only, no image decoding."""
from r05 import *
target=HERE/'r05'
temporary=TMP.parent
qa=temporary.parent/'qa'
evidence={}
def compact(d):
    return (json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode('utf8')
def save(name,b):
    p=target/name
    if '--record' in sys.argv and not p.exists():
        with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b,p
    evidence[name]=sha(b)
def record(name,d):save(name,(json.dumps(d,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode('utf8'))
def report_qa(rel,tag):
    folder=qa/rel
    log=folder/'result.json'
    data=j(log); end=j(folder.parent/'complete.json')
    assert end['exit']==0 and end['receipt']['result.json']==sha(log.read_bytes()) and data['ok'] and data['all_ages'] and not data['errors'] and all(data['checks'].values())
    assert data['pin']==tag
    evidence['qa/'+rel+'/result.json']=sha(log.read_bytes())
    return data
def proof(base,changed):
    prior=report_qa('before01/scene',PIN)['records']
    for k in ('auto-hidden','auto-target','off-target','auto-line-162','load'):
        entry=prior[k];assert entry['background']['asset']['asset_key'].endswith('bg05a.elg')
        assert set(entry['sprites'])=={'1'} and abs(entry['layers'][0]['bottom']-945)<.01
    latest=(qa.parent/'release/preview08/Wingless.pck').read_bytes()
    package=sha(latest);assert package.startswith('0f5996d164ab8094')
    entries=parse(latest)
    assert entries.keys()-base.keys()=={'motion/actors/transition_pages.gd','formal/otr_06a_haze_rows.gd'}
    assert list(base)==[name for name in entries if name in base]
    for name,v in changed.items():
        if name.endswith('/presentation_optional_inputs.gd'):
            # S6 changes other guarded inputs. Only the existing digest changes again.
            assert re.sub(b'[a-f0-9]{64}',b'@',entries[name])==re.sub(b'[a-f0-9]{64}',b'@',v)
            owner=v.decode();graph=re.findall(r'"res://([^"]+)"',owner[owner.index('const CODE_SCRIPTS'):owner.index('const INPUTS :=')])
            expected=sha('\n'.join(sha(entries[p])for p in graph).encode())
            assert len(graph)==19 and expected.encode() in entries[name]
        else:assert entries[name]==v,name
    check=report_qa('legacy05/recheck',package)
    assert len(check['records'])==13
    for label,v in check['records'].items():
        line=v['location'][-1]
        assert len(v['layers'])==1 and set(v['sprites'])=={'0'} and abs(v['layers'][0]['bottom']-1080)<.01
        gray=line=='line-154';bg=v['background'];actor=v['sprites']['0']['asset']
        assert bg['asset']['asset_key']==('OT:PIC.LPK/bg30a.elg' if gray else 'OT:PIC.LPK/bg05a.elg')
        assert bg['args'].get('ot_approx_bg_effects',{}).get('processing_word',0)==int(gray)
        assert actor['ot_portrait_effect_word']==(1 if gray else 5)
        expected='asu04f' if gray else ('kur01h' if line=='line-169' else 'kur01b')
        assert actor['asset_key']=='OT:CHR.LPK/'+expected+'.elg'
    colors=check['colors']
    for color in colors.values():
        assert color['shader_word']==1 and max(v['blink'] for v in color['stages'])>.9 and max(v['max_chroma']for v in color['stages'])==0
    assert [v['field']for v in colors['slot2']['stages']]==[v['field']for v in colors['prev-slot1-line-154']['stages']]
    projected=report_qa('fallback01/others',package)
    for k,v in projected['records'].items():
        if k.startswith('g08:'):
            assert abs(v['bottom']-1080)<.01 and v['canvas']==[1440,1080] and v['clip']
        else:
            assert k in ('full','offset','scaled','other') and v['canvas']==[1920,1080] and not v['clip']
    extra=report_qa('s04sample01/common210',package)['records']
    for v in extra.values():
        assert v['host_active'] and all(v['owner'][k] for k in ['whole_nonempty','approx_nonempty','live','known'])
    slots=extra['line-26']['host_model']['physical'][1]['slots']
    assert {v['asset_key'].split('@')[0]for v in slots if v['occupied'] and v['effect_word']==1}=={'AI_01G','CIN_BLK2'}
    for k,num in [('line-37',2),('line-57',3)]:
        assert len(extra[k]['sprites'])==num and all(v['asset']['ot_portrait_effect_word']==1 for v in extra[k]['sprites'].values())
    return {'pack':package,'stage_slots':len(check['records']),'color_checks':list(colors),'projection_checks':list(projected['records']),'s04_01b2_live':list(extra)}
def other_sources():
    root=DATA/'执行稿/r07';stats=defaultdict(Counter)
    for scene in j(root/'manifest.json')['scenes']:
        blob=(root/scene['file']).read_bytes();assert sha(blob)==scene['sha256']
        count=stats[scene['source']];count['manifest']+=1
        for v in json.loads(blob)['steps']:
            if v.get('command')!='stage.sprite_show':continue
            a=v['args'];assert a.get('canvas')==[1920,1080] and v['origin']['system']=='legacy_production'
            count[a['operation']]+=1
            if a.get('rect') and sum(a['rect'][1::2])==1080 and a['rect']!=[0,0,1920,1080]:count['bottom']+=1
    return stats
def negative(base,unresolved):
    rows=[r for r in unresolved if r['sha']]
    keys={r['sha']for r in rows}
    assert len(keys)==164 and len(rows)==444
    sources=['restore-aliases.json','retired-portrait-recipes.json','platform-view-restore.json']
    files=['chapter_picture_recipes.gd','legacy_ot_portrait_pin.gd','aki02_product_actor.gd']
    address=['media','media/r05/objects','media/build16-fallback','media/build16-save-compat','media/r04/objects','image-library/objects']
    for leaf in sources:
        data=(DATA/'image-library'/leaf).read_bytes()
        assert not any(k.encode() in data for k in keys)
    for name in files:
        assert not any(k.encode()in base['formal/'+name]for k in keys)
    assert not any(k.encode() in body for name,body in base.items() if name.startswith('formal/') and name.endswith('.gd') for k in keys)
    for k in keys:
        for p in address:
            name=f'{p}/{k[:2]}/{k}.png'
            assert name not in base and not (DATA/name).exists()
        assert not (DATA/'chapter-entry/pictures'/(k+'.png')).exists()
    assert all(k.encode() in base['motion/identity/index.json'] and k.encode() in base['motion/resources/index.json']for k in keys)
    separate=[r for r in unresolved if not r['sha']]
    assert len(separate)==8 and {r['scene']for r in separate}=={'s04_12a.sob'}
    item,=[r for r in j(DATA/'presentation-media-index-visual-v2.json')['scenes']if r['source']=='OT'and r['scene']=='s04_12a.sob']
    rr={v['reference']['step_id']:v for v in j(DATA/item['file'])if 'exact_product_actor_recipe'in v}
    for row in separate:
        recipe=rr[row['id']]['exact_product_actor_recipe']
        assert recipe['source']=='OT' and recipe['canvas']==[1920,1080] and recipe['source_size']==row['rect'][2:] and recipe['product_asset'].endswith('__'+row['key']+'.png')
        row['special_recipe']=recipe['old_sha256']
    return {'unavailable_by_old_path':len(rows),'distinct_uris':len(keys),'dedicated_AKI02':len(separate),'inspected_paths':address,'inspected_aliases':sources,'inspected_special_files':files}
def gray_list(rows):
    def scenes(leaf):return j(DATA/('presentation-ot-'+leaf+'-v1.json'))['scenes']
    originals={(sc['scene'],a['origin_site']['offset'])for sc in scenes('source-visual-program')for a in sc['actions']for op in a['operations']if op['method']=='portrait_effect'and op['args'].get('effect_word')==1}
    assert len(originals)==126
    byid={r['id']:r for r in rows}
    notes=[];labels=Counter()
    for p in ('whole','opening','inherited'):
        for sc in scenes(p+'-owner-program'):
            for a in sc['actions']:
                pc=a['origin_site']['offset'];scene=sc['scene'];anchor=a['anchor']
                for op in a['operations']:
                    if op['method']!='portrait_effect'or op['args'].get('effect_word')!=1:continue
                    if (scene,pc)in originals:labels['also_default']+=1;continue
                    if (scene,pc)==('s01_14j1.sob',7116):labels['S1']+=1;continue
                    row=byid.get(anchor,{})
                    notes.append({'program':p,'scene':scene,'sha256':sc['source_sha256'],'pc':pc,'anchor':anchor,'group':op['args'].get('group'),'slot':op['args'].get('slot'),'legacy':row.get('key'),'binding':row.get('bound'),'fallback_frame':row.get('reason'),'status':'owner active; sampled lines 26/37/57' if scene=='s04_01b2.sob' else 'alternate-only, entry-dependent'})
                    labels[scene]+=1
    assert len(notes)==47 and labels['also_default']==1 and labels['S1']==1
    save('gray-47.jsonl',b''.join(compact(x)for x in notes))
    return labels
def main():
    base=files();frames,rows,moves,programs=inventory()
    change=r05(base,frames)
    assert len(change)==5 and len(base)==782
    for name,data in change.items():assert (target/'project'/name).read_bytes()==data
    assert len(frames)==135 and len(rows)==16259
    live=[r for r in rows if r['cover']=='none']
    hit=[r for r in live if r['reason']=='matched']
    active=[r for r in rows if r['reason']=='matched']
    assert len(hit)==171 and len(active)==1646 and len(live)==723
    # 16:9 view: 240 px left pillar. 4:3 view: no outer pillar. A save
    # serializes current local coordinates, so no second margin subtraction.
    for v in active:
        x,y,w,h=v['rect']
        for vw,vh in [(1440,1080),(1920,1080),(960,720),(1280,720),(800,600)]:
            ratio=min(vw/1440,vh/1080);left=(vw-1440*ratio)*.5;top=(vh-1080*ratio)*.5
            pos=(left+(x-240)*ratio,top+y*ratio)
            assert abs((pos[0]-left)/ratio+240-x)<1e-5 and abs(pos[1]+h*ratio-vh)<1e-5
            assert y+h==1080
    candidate={'tested_grids':len(frames),'matched_scenes':len({r['scene']for r in hit}),'matched_uris':len({r['sha']for r in hit}),'matched_uncovered':len(hit),'matched_with_conditional_fallbacks':len(active),'matched_ops':Counter(r['op']for r in hit),'matched_anchors_by_scene':Counter(r['scene']for r in hit)}
    outcome={'base':PIN,'qa':proof(base,change),'sources':other_sources(),'OT_projections':candidate,
        'ot_show_by_overlay':Counter(r['cover']for r in rows),'uncovered_by_reason':Counter(r['reason']for r in live),
        'special':negative(base,[r for r in live if r['reason']=='unresolved']),'ot_move_by_overlay':dict((k[-1],v)for k,v in moves.items()),
        'color_checks':gray_list(rows),'programs':programs,'bookmark_lines':len(globals()['rows']())}
    save('fallback-723.jsonl',b''.join(compact(x)for x in live))
    record('coverage.json',outcome)
    manifest={'candidate':{n:sha(d)for n,d in change.items()},'base':PIN,'scripts':{p.name:sha(p.read_bytes()) for p in HERE.iterdir()if p.suffix in ('.inc','.py')},'evidence':evidence.copy()}
    record('freeze.json',manifest)
    print('binding',evidence['freeze.json']);print('coverage',candidate)
if __name__=='__main__':main()
