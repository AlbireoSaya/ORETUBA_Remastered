"""Read-only metadata check for Aya06C dispatch in stage01. Does not execute the title or decode art."""
from pathlib import Path
import json,sys,hashlib
HERE=Path(__file__).resolve().parent
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and HERE.drive.upper()=='X:'):
    raise SystemExit('Use python -B -I -X utf8 on X')
sys.path.insert(0,str(HERE.parent/'release'))
import stage_release as g
from stage_release import digest,sha,OUT,canonical
T=OUT.parent/'qa'
target=T/'aya06c-audit01.json'
pin='0f5996d164ab80943573959dece47dbe8762ad03c327dfc7ee7d73c300ec09eb'
scene='s03c_06c.tob'
pack=(OUT/'stage01/Wingless.pck').read_bytes()
assert sha(pack)==pin and digest(g.GAME/g.PACK)==pin
parts=g.pk.parse(pack)
D=g.GAME/'formal_data'
doc={'mode':'stage01 static dispatch and identity only','pck':pin,'script':digest(Path(__file__).resolve()),'scene':scene,'data':{},'members':{},'stock':{},'targets':{}}
def meta(name,pin):
    p=D/name
    assert p.resolve()==p and p.is_file()
    raw=p.read_bytes()
    assert sha(raw)==pin,name
    doc['data'][name]=pin
    return json.loads(raw)
def member(k):
    doc['members'][k]=sha(parts[k])
    return parts[k].decode('utf8')
assert scene not in json.dumps(meta('age-rating-r01.json','550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf')['scenes'])
body=member('formal/otr_aya06_program.gd')
session=member('formal/session.gd')
rt=member('formal/otr_aya06_runtime.gd')
pages=member('motion/actors/transition_pages.gd')
chapter=meta('presentation-otr-aya06c-opening-r05.json','251b19238693e569d00d2268c4aa29d574018e5e1a452b6202a853454d45c42e')
pr=chapter['program']
assert chapter['scene']==scene and chapter['schema']=='wingless-otr-aya06c-complete-visual/4'
assert all(v in body for v in [chapter['tree_sha256'],pr['stock_sha256'],pr['source_sha256'],doc['data']['presentation-otr-aya06c-opening-r05.json'],'scenes[EARLY_06C] = program','return scene.stock.has(step) or scene.lines.has(step) or scene.groups.has(step)','if stock_step.get(k) != pin[k]:','var rows: Array = scenes[scene].groups.get(step, [])'])
assert session.index('if _ready and _otr_aya06.owns(_reference):')<session.index('if _otr_aya06.supersedes(_reference, step):')<session.index('var aya_action: Dictionary = _otr_aya06.take')
assert 'if _otr_aya06.supersedes(_reference, step):\n\t\t\t\t_step_forward()\n\t\t\t\tcontinue' in session
assert 'entry.merged({"canvas":[800,600],"opacity":1.0,"clip_to_canvas":true}' in rt and 'var key := "0:"+slot' in rt
assert 'if effect == -1 and (not before.is_empty() or not after.is_empty()):' in rt and '_live_pages.begin(' in rt
assert 'host._catalog.picture_selection(admitted,{"original_site_admitted":true})' in rt and 'if left.word != right.word' in pages
src=meta('执行稿/r07/scenes/OTR-f820eeb264e7505abb91.json',pr['stock_sha256'])
assert src['scene']==scene and src['source']=='OTR'
steps=src['steps']
idx=meta('image-library/index.json','0f17c30a466145d3c605b738487e63d7b6fdb126287b94b7cda88bf4103d861d')
catalog,=[k for k in idx['scenes'] if k['source']=='OTR' and k['scene']==scene]
lib=meta('image-library/'+catalog['file'],catalog['sha256'])
identity=json.loads(member('motion/identity/source-OTR.json'))
profiles=json.loads(member('motion/identity/profile-kob.json'))
for i,s in enumerate(steps):
    if s.get('command')!='stage.sprite_show' or s['args'].get('slot')!=2:continue
    k=s['id']
    entry=pr['stock'][k]
    assert s['kind']=='action' and entry and all(s.get(name)==v for name,v in entry.items())
    end=next(a['id'] for a in steps[i+1:] if a['id'].startswith('line-'))
    ix=pr['lines'][end]['frame']
    native=pr['frames'][ix]['layers']['0']
    rect=native['rect']
    assert rect[1]+rect[3]==600
    doc['stock'][k]={'stock_slot':s['args']['slot'],'stock_rect':s['args']['rect'],'superseded':True,
                        'next_line':end,'next_frame':ix,'next_native_front':rect,'asset':native['asset']['asset_key']}
assert len(doc['stock'])==23
for n,site,code,w in [(57,30,'kob03d',251),(59,31,'kob03i',251),(65,34,'kob03d',251),(81,44,'kob03f',249),(87,46,'kob03e',267)]:
    k=f'line-{n}'
    frame=pr['lines'][k]['frame']
    assert doc['stock'][f'g08:otr_s03c_06c:stage[{site}]']['next_line']==k
    group=pr['groups'][k]
    transition,=[q for q in group if q.get('render',{}).get('to')==frame]
    effect=transition['render']['effect']['type']
    assert (effect,transition['render']['ms'])==((-2,500) if n==65 else (-1,300))
    f=pr['frames'][frame]
    assert set(f['layers'])=={'0'}
    layer=f['layers']['0']
    assert layer['rect']==[255,102,w,498] and layer['actor_color_word']==6
    asset=layer['asset']
    request=asset['image_selection_request']
    assert request['source']=='OTR' and request['scene']==scene and request['asset_key']==asset['asset_key']==f'OTR:chr.lpk:{code}.elg'
    row,=[r for r in lib['selections'] if r['request']==request]
    assert row['evidence']['upstream_status']=='selected_hd' and row['gate_policy']['requires_original_gate']
    raster=row['rendition']['parts'][0]['raster_size']
    which,=[z[3] for z in identity['scenes'][scene] if z[:3]==[request['site'],request['use_id'],request['role']]]
    view=identity['views'][which]
    assert view[:3]==['portrait:'+code,request['asset_key'],raster] and profiles[view[0]]['eligible']
    doc['targets'][k]={'frame':frame,'source_rect':layer['rect'],'canvas':[800,600],'expected_bottom_1080':(layer['rect'][1]+layer['rect'][3])*1080//600,
                      'slot':'0:0','word':6,'request':request,'selected_hd':raster,'view':which,'motion':view[0],
                      'motion_eligible':True,'transition':transition['origin_site']['native'],'type':effect,
                      'ms':transition['render']['ms'],'eligible_transition_type':effect==-1}
raw=canonical(doc)
if sys.argv[1:]==['--freeze']:g.emit(target,raw)
else:assert not sys.argv[1:]
assert target.read_bytes()==raw
print('verified',len(doc['stock']),'stock,',len(doc['targets']),'source frame mappings',sha(raw))
