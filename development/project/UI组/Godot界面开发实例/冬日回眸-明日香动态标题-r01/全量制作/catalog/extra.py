"""Identify art not represented by a direct original-card match in the legacy HD selection."""
from inventory import *
L=W/'资源组/游戏资源库'
ART=L/'美术'
PUBLIC=L/'原始媒体'
def reduced(row,*keys):return {k:row[k] for k in keys if k in row}
def extra():
    uses=actor_uses()
    chosen=list(lines(HERE/'portraits.jsonl'))
    mapped={(m['source'],m['asset_key'])for a in chosen for m in a['members']}
    original_groups={a['group']for a in chosen if a['eligible'] and a['group']}
    names={a['sha256']:a['id'] for a in chosen if a['eligible']}
    artwork={}
    bases={}
    for a in lines(ART/'索引.jsonl'):
        if a.get('status')!='selected':continue
        if a['category'] in {'technical_base','portrait'}:bases[a['sha256']]=a
        if a.get('representation') in {'runtime_sprite','component_texture'} and a['category'] in {'portrait','portrait_component'}:
            k=a['source'],a['asset_key']
            assert k not in artwork
            artwork[k]=a
    originals={}
    prior={}
    for src in ('OT','OTA','OTR','OTV','NP'):
        for a in lines(PUBLIC/('manifest-'+src+'.jsonl')):
            if a['kind']=='image' and a['source']=='OTV' and a.get('original_sha256'):
                prior[a['source'],a['asset_key']]=a
            if a['kind']=='image' and a['status']=='available' and a.get('media_format')=='png':
                originals[src,a['asset_key']]=a
    checked={}
    def verify(x,root=ART):
        p=root/x['path']
        assert p.resolve().is_relative_to(root.resolve())
        if root==ART:assert x['path'].startswith('现行/')
        else:assert x['path'].startswith('blobs/')
        if p not in checked:checked[p]=pic(p)
        info=checked[p].copy()
        assert info['sha256']==x['sha256'] and info['bytes']==x['bytes'] and info['size']==[x['width'],x['height']],x['path']
        return info
    for g in lines(Q/'主图分组.jsonl'):
        for c in g['reference_cards']:
            source=c['source']
            s,k=source['source'],source['key']
            ms=c['original_members']
            if any((m['source'],m['key']) in mapped for m in ms):continue
            scene=set().union(*(uses[m['source'],m['key']] for m in ms))
            rated=scene.intersection(A['scenes'])
            code=g['number'].lower().replace('-','_')
            master=c['card']==g['proposed_master']['card']
            if not master:code+='_v'+str(c['index'])
            row=dict(id='portrait:extra_'+code,variant=stem(source['name']),character_id=g['character_id'],actor_id=g['character_id'],actor=g['character'],
                     source=s,asset_key=k,sources=sorted({m['source']for m in ms}),group=g['number'],pose_group_id=g['pose_group_id'],card=c['card'],
                     members=[dict(source=m['source'],asset_key=m['key'],size=m['native_canvas'],anchor=m['inherited_original_anchor']['origin_elg_or_embedded_anchor'],relation=m['relation_to_card_master'])for m in ms],
                     native_size=source['size'],native_origin=source['anchor'],pose_evidence=g['evidence_pose_descriptions'],source_hints=g['source_pose_hints'],
                     group_unrepresented=g['number'] not in original_groups,composition=c['composition'],selected_name=source['name'],identity_basis='source_member',
                     art_action=c['art_inventory_action'],script_scene_count=len(scene),rated_scene_count=len(rated),visits=sorted(scene-rated),eligible=False,reason='')
            x=artwork.get((s,k))
            if source['name'].lower().startswith('f_mis') and any(t['art_class']=='头像' and t['selected_name'].lower()=='ota_'+stem(source['name'])+'.png' for t in chosen):
                row['reason']='icon'
            elif any(m['key'].casefold() in blocked for m in ms):row['reason']='rating'
            elif scene and scene==rated:row['reason']='only_rated_scripts'
            elif x and x.get('content_review'):row['reason']='review_needed'
            elif x:
                row['job_id']=x['job_id']
                row['representation']=x['representation']
                if x['representation']=='runtime_sprite':
                    row.update(verify(x))
                    row['geometry']=reduced(x['geometry'],'native_canvas','native_anchor','stage_size','relative_scale','candidate_stage_box')
                else:
                    placement=x['geometry']
                    assert placement['runtime_replace_mode']=='replace_rgba_without_alpha_blend' and placement['runtime_rect_space'] in {'accepted_master_local','technical_base_local_1080_stage_raster'}
                    left,top,right,bottom=placement['runtime_rect']
                    parent=bases[placement['runtime_base_sha256']]
                    assert (parent['category']=='technical_base')==(placement['runtime_rect_space']=='technical_base_local_1080_stage_raster')
                    assert left>=0 and top>=0 and right<=parent['width'] and bottom<=parent['height'] and [right-left,bottom-top]==[x['width'],x['height']]
                    seq=[]
                    for im,op,at in [(parent,'base',[0,0]),(x,'replace',[left,top])]:
                        info=verify(im)
                        info.update(id='part:'+im['sha256'],eligible=True,op=op,offset=at)
                        seq.append(info)
                    signature=sha(js([[p['sha256'],p['op'],p['offset']] for p in seq]).encode())
                    row.update(parts=seq,size=seq[0]['size'],recipe_id=signature,geometry=reduced(placement,'runtime_rect','runtime_rect_space','runtime_replace_mode','native_rect','native_origin_shift'))
            else:
                cand=[originals[m['source'],m['key']]for m in ms if (m['source'],m['key'])in originals]
                cand.sort(key=lambda a:(a['source']!=s or a['asset_key']!=k,-a['width']*a['height']))
                if cand:
                    v=cand[0]
                    row.update(source=v['source'],asset_key=v['asset_key'],representation='native_png',**verify(v,PUBLIC))
                    sm=next(m for m in ms if m['key']==v['asset_key'] and m['source']==v['source'])
                    row.update(native_size=sm['native_canvas'],native_origin=sm['inherited_original_anchor']['origin_elg_or_embedded_anchor'])
                else:
                    ref=prior.get((s,k),{})
                    path=W/'资源组/krkr素材库/otv/chr'/('otv_'+source['name'].lower())
                    if ref and path.is_file() and digest(path)==ref['original_sha256']:
                        row.update(representation='native_png_prior',**pic(path))
                    else:row['reason']='no_verified_standalone_or_replacement'
            if row.get('sha256') in names:
                row['reason']='same_file_existing'
                row['alias']=names[row['sha256']]
            if not row['reason']:
                row['eligible']=True
                if row.get('sha256'):names[row['sha256']]=row['id']
            yield row
if __name__=='__main__':
    data=list(extra())
    assert len({x['id'] for x in data})==len(data)
    rows(HERE/'portraits.extra.jsonl',data)
    print(Counter(x.get('representation',x['reason']) for x in data))
    print(Counter(x['reason'] for x in data))
    print('added group candidates',len({x['group']for x in data if x['eligible']and x['group_unrepresented']}))
