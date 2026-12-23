"""Build the isolated event overlay from the fixed product and the audited trial."""
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import re
from measure import ROOT, HERE, I, OUT, B, S, PIN, checked, encode, inventory, require, sha, write_new
from projection import MEASURE

PROJECTION='ee5fb9232b63d56c4656e56196af11088aaa47543ed0c2fc8f6df1f2d228ba57'
# Experimental revisions stay outside the signable overlay.
REVISIONS={
    '41':('04941a6ae0ca29a9dc9d93ad65ccd849c2b206aed4cbd25244177e84e882d6b8',
          '7623c4619b104e76bb4f1bf02d5a184537dd13f1e5642ec52a8be226bb104b83'),
    '33':('3abbfe83b09908d9dcb0878b1e4927cd59f70ca7708be2aeadd9e65bd06c5226',
          '4f90bc584d2c221b57c22ab400d97ade4a2f0221861f81bc05affe7744e3eee1')
}
FINAL=None
HOLD={'cg:cg_miy05','cg:kob27','cg:kob28','cg:nar13','cg:nar25'}
SHARED='abe7000851277832ce1e5d8577ee27c527db216c44d1d93bf3f615ffd4458216'
PATHS=['gallery/viewer.gd','formal/otv_full_stage_host.gd','motion/events.gd',
       'motion/events/hooks.gd','motion/events/index.json','motion/events/links.json',
       'motion/events/paper.gdshader','motion/events/surface.gd','motion/events/contract.gd']

def decision(record, projected):
    # 8-bit RGB errors at common scale. Different source, missing geometry or
    # shifted joints never fall through to the nearest named card.
    if not record['opaque'] or projected['sheet']>5.0 or not projected['poses']:
        return 'static'
    for feature in projected['poses']+projected['eyes']:
        if not feature['inside'] or feature.get('shift')!=[0,0]:
            return 'static'
    if any(m['mae']>6.0 or m['p95']>20. for m in projected['poses']):
        return 'static'
    if (record['id'] in HOLD or not projected['eyes']
            or any(m['mae']>8.0 or m['p95']>28. for m in projected['eyes'])):
        return 'breath'
    return 'motion'

def build_map():
    base=json.loads(checked(OUT/'measure01.json',MEASURE))
    projected=json.loads(checked(OUT/'projection01.json',PROJECTION))
    cards,pairs,gallery,story,skips=inventory()
    require((gallery,story,skips)==(base['gallery'],base['story'],base['skipped']),'inventory drift')
    require(projected['measure_sha256']==MEASURE and len(pairs)==len(projected['pairs'])==470,'projection')
    links={'v':1,'story':{},'gallery':{}}
    by_original=defaultdict(set)
    for r in gallery:
        by_original[r['formal']].add(r['id'])
    receipt=[]
    for kind,rows in [('story',story),('gallery',gallery)]:
        for r in rows:
            pair=r['pair']
            data=base['comparisons'][pair]
            proj=projected['pairs'][pair]
            require(data['id']==proj['id']==r['id'] and pair.startswith(cards[r['id']]['sha256']+'/'),r['id'])
            state=decision(data,proj)
            why=''
            if kind=='gallery':
                if len(by_original[r['formal']])!=1:
                    why='ambiguous'
                elif not r['visual']:
                    why='no_gallery_visual'
            if state=='static':
                why='projection'
            if why:
                state='static'
            entry={'id':r['id'],'mode':state,'rect':[round(x,4)for x in proj['rect']]}
            key=r['formal'] if kind=='gallery' else str(r['request']['use_id'])
            if kind=='gallery':
                entry.update(kind=r['kind'],image=r['image'])
            else:
                entry.update(request=r['request'],sha=r['hash'],size=r['size'])
            if state!='static':
                prior=links[kind].setdefault(key,entry)
                require(prior==entry,'two interpretations: '+key)
            receipt.append({'surface':kind,'key':key,'source':r['source'],'id':r['id'],'state':state,
                            'held':why,'pair':pair,'projection':proj['project'],'exact':data['exact']})
    require(len(links['story'])==439 and len(links['gallery'])==74,'unreviewed coverage')
    return cards,links,receipt

def replace_once(text,old,new):
    require(text.count(old)==1,'anchor: '+repr(old))
    return text.replace(old,new)

def viewer():
    src=checked(B/'gallery/viewer.gd').decode()
    src=replace_once(src,'signal selected(group:int,variant:int)',
            'signal selected(group:int,variant:int)\nconst Motion := preload("res://motion/bridge.gd")\n'
            'const EventHooks := preload("res://motion/events/hooks.gd")')
    src=replace_once(src,'\t_picture.texture=_resolve.call(variants[_variant])',
            '\tEventHooks.discard(_picture)\n\t_picture.texture=_resolve.call(variants[_variant])')
    return replace_once(src,'\t_position()\n\tselected.emit(_group,_variant)',
            '\t_position()\n\tif _picture.texture != null:\n'
            '\t\tvar events: Variant = Motion.service(self,"events")\n'
            '\t\tif events != null:\n\t\t\tevents.gallery(_picture,variants[_variant])\n'
            '\tselected.emit(_group,_variant)').encode()

OTV_HELPER='''
func _event_front(node:Sprite2D,scene:String)->bool:
 if not is_visible_in_tree() or _entry.get("scene")!=scene or node.get_viewport()!=_front:
  return false
 var shader:=node.material as ShaderMaterial
 if shader==null or shader.shader==null or shader.shader.code!=SPRITE_SHADER:
  return false
 return shader.get_shader_parameter("grayscale")==0.0 and shader.get_shader_parameter("gamma_value")==Vector3.ONE and shader.get_shader_parameter("use_rule")!=true

func _event_sprite(n:Sprite2D,row:Dictionary,b:Dictionary)->void:
 var scene:String=_entry.get("scene","")
 var site:Dictionary=row.get("site",{})
 if scene.is_empty() or site.get("coordinate")!="PSV_BYTE" or site.get("line")==null or row.get("task")==null:
  return
 if b.get("role") not in ["stage-background","staged-picture","stage-sprite"] or not row.get("all_original_use_ids",[]).has(b.get("use_id")):
  return
 if n.texture==null or not n.texture.has_meta(EventHooks.VERIFIED):
  return
 var request:Dictionary={"source":"OTV","scene":scene,"site":"Task%d:L%d"%[int(row.task),int(site.line)],
  "use_id":b.use_id,"asset_key":b.asset_key,"role":b.role}
 EventHooks.display(self,n,{"image_selection_request":request},{"event_front":_event_front.bind(n,scene)})
'''

def otv():
    src=checked(B/'formal/otv_full_stage_host.gd').decode()
    src=replace_once(src,'var actors\n','var actors\nconst EventHooks=preload("res://motion/events/hooks.gd")\n')
    src=replace_once(src,'func _new_sprite(',OTV_HELPER+'func _new_sprite(')
    src=replace_once(src,' n.material=m;parent.get_node("rows").add_child(n)\n',
                         ' n.material=m;parent.get_node("rows").add_child(n)\n _event_sprite(n,row,b)\n')
    for label,target in [('if node.name=="rows":','EventHooks.still(child)'),
                         ('elif node.name=="actors":','preload("res://motion/actors/hooks.gd").still(child)')]:
        anchor=label+'\n    for child:Node in node.get_children():_capture.get_node("rows").add_child(child.duplicate())'
        src=replace_once(src,anchor,anchor.replace('child.duplicate()',target))
    return src.encode()

def surface(revision,cards):
    source=I.parent/'speech/inspection/eventcritical/revisions'/revision
    sig=REVISIONS[revision]
    raw=checked(source/'surface.gd',sig[0]).decode()
    shader=checked(source/'paper.gdshader',sig[1])
    begin=raw.index('const ApprovedMedia := preload(')
    end=raw.index('func bind_art(',begin)
    links=json.loads(next(line.split(':= ',1)[1]for line in raw[begin:end].splitlines()if line.startswith('const LASH_PAIR')))
    require({rid for rid,card in cards.items() if card['sha256'] in links}==HOLD and len(links)==5,'lash scope')
    # No second subject, route or expression file may be fetched by the player.
    raw=raw[:begin]+'''func _lash_reference(_card:Dictionary) -> void:
	_mat.set_shader_parameter(&"cg_original_lid",null)
	_mat.set_shader_parameter(&"cg_has_lid",false)
	_detail.closed_brush=""
	_detail.lid_us=0

'''+raw[end:]
    raw=replace_once(raw,'res://motion/cg/paper.gdshader','res://motion/events/paper.gdshader')
    require(all(term not in raw for term in ['LASH_PAIR','ApprovedMedia','res://motion/assets/','asset_io.gd','FileAccess.']),'side load')
    return raw.encode(),shader

def contract(data):
    pins={'LINKS':sha(data['motion/events/links.json']),'INDEX':sha(data['motion/events/index.json']),
          'SHADER':sha(data['motion/events/paper.gdshader']),'SURFACE':sha(data['motion/events/surface.gd']),
          'SKIN':SHARED}
    ids=sorted(int(key)for key in json.loads(data['motion/events/links.json'])['story'])
    return ('extends RefCounted\n'+''.join(f'const {k} := "{v}"\n'for k,v in pins.items())
            +'const USES := {'+','.join(str(key)+':true'for key in ids)+'}\n').encode()


CONTEXT='a05852dacf0f12d806ec1066da3e2891bcafba4e609cf20d6c7ca76e874a6ba1'

def add_cockpit(cards,links,receipt):
    from context import cockpit,RID,HD,SD
    doc=cockpit()
    require(sha(encode(doc))==CONTEXT,'OTA context evidence drift')
    stage=(HERE.parent/'actors/project/formal/ota_original_stage.gd').read_bytes().decode()
    func=stage[stage.index('func _cockpit_texture('):stage.index('func _draw(index: int)')]
    require(sha(func.encode())==doc['cockpit'],'OTA display changed')
    for key,identity in [('82595',HD),('77571',SD),(doc['formal'],SD)]:
        data=doc['proof'][identity]
        mode=decision(data['prior'],data['projected'])
        require((mode=='motion' and key=='82595') or (mode=='static' and key!='82595'),'unexpected alternate version')
        kind='gallery' if key==doc['formal'] else 'story'
        require(key not in links[kind],'duplicate cockpit mapping')
        if mode=='motion':
            links['story'][key]={'id':RID,'mode':mode,'rect':data['projected']['rect'],
                                 'request':doc['sites'][key],'sha':identity,'size':cards[RID]['size']}
        receipt.append({'surface':kind,'key':key,'source':'OTA','id':RID,'state':mode,
                        'held':'projection' if mode=='static' else '','pair':HD+'/'+identity,
                        'projection':'full','exact':identity==HD})
    require(len(links['story'])==440 and len(links['gallery'])==74,'unexpected sites')

def generate(revision,context=False):
    cards,links,receipt=build_map()
    if context:
        add_cockpit(cards,links,receipt)
    surface_data,shader=surface(revision,cards)
    data={'gallery/viewer.gd':viewer(),'formal/otv_full_stage_host.gd':otv(),
          'motion/events/index.json':checked(S/'cg/index.json'),'motion/events/links.json':encode(links),
          'motion/events/surface.gd':surface_data,'motion/events/paper.gdshader':shader}
    data['motion/events/contract.gd']=contract(data)
    first=OUT/'candidate03'
    original=json.loads(checked(first/'manifest.json','3ca4feab3a1d3fed4550f7bf065b093c4950fee92cb00d7a095701a956ebd30c'))
    for name in ('motion/events.gd','motion/events/hooks.gd'):
        data[name]=checked(first/'project'/name,original['files'][name])
    if int(revision)>=41:
        import resume
        data['motion/events.gd']=resume.service(data['motion/events.gd'])
        data['gallery/viewer.gd']=resume.viewer(data['gallery/viewer.gd'])
    require(set(data)==set(PATHS),'package')
    return data,receipt

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('revision',choices=list(REVISIONS))
    ap.add_argument('label',type=str)
    ap.add_argument('--final',action='store_true')
    ap.add_argument('--context',action='store_true')
    ap.add_argument('--check',action='store_true')
    arg=ap.parse_args()
    require(not arg.final or arg.revision==FINAL,'unfrozen trial')
    require(re.fullmatch(r'[a-z][a-z0-9_-]*',arg.label),'label')
    out=OUT/arg.label
    project=(HERE if arg.final else out)/'project'
    require(not arg.final or arg.context,'context not included')
    data,receipt=generate(arg.revision,arg.context)
    def put(path,blob):
        if arg.check:
            require(path.read_bytes()==blob,path)
        else:
            write_new(path,blob)
    for rel,blob in data.items():
        put(project/rel,blob)
    put(out/'coverage.jsonl',b''.join(encode(r)for r in receipt))
    result={'revision':arg.revision,'candidate':not arg.final,'files':{n:sha(x)for n,x in data.items()},
            'source':dict(zip(('surface','shader'),REVISIONS[arg.revision])),
            'geometry':[MEASURE,PROJECTION],'coverage_sha256':sha((out/'coverage.jsonl').read_bytes())}
    if arg.context:
        result['context']=CONTEXT
    put(out/'manifest.json',encode(result))
    if arg.final:
        put(HERE/'production.txt',('\n'.join(PATHS)+'\n').encode())
    print('manifest',sha(encode(result)),Counter((r['surface'],r['state'])for r in receipt))
if __name__=='__main__':
    main()
