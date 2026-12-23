"""OT page coverage supplement. Uses only signed identity data and source visual metadata."""
import sys
if sys.flags.optimize or not sys.dont_write_bytecode:
    raise SystemExit('Use python -B')
from replay import *
for f in [B/'ot_approx_stage_host.gd',B.parent/'ot_portrait_groups.gd',B.parent/'ot_motion_model.gd',
          B.parent/'ot_transition_approx_recipe.gd',B.parent/'ot_transition_clock.gd']:
    tracked(f)
OT_FILE=I/'streaming/ot-ops-r01.json'
FILTER_FILE=I/'streaming/filter-cases-r01.json'
assert sha(OT_FILE)=='554013dee7075447bf35c214ac345f980628531f0927fd687b5fcb88bac0dab1'
assert sha(FILTER_FILE)=='17ecb08943dcc8e8efbf5a52a555a98aa39fe7cfe3b81e14ea1cfbf4587b3745'
ot=load(OT_FILE)
pending={(v['scene'],v['site'],v['slot']):v for v in ot['rows'] if v['category']=='other_or_pending'}
filters={(v['scene'],v['site']):v for v in load(FILTER_FILE)['cases']}
index=table('index.json')
refs_ot={(s,int(pc)):(index['aliases'].get(v[0],v[0]),uid,role,v[1],v[4],v[5]) for (s,pc,uid,role,asset),v in source('OT').items()}
assert len(refs_ot)==13974
allowed_scene={s for s,_ in refs_ot}
clear={106396,106844,108336,108632,109552,109848,116144}

def ot_programs():
    programs=defaultdict(dict)
    owners=defaultdict(lambda:defaultdict(list))
    cues={}
    for typ in ('source-visual','opening-owner','whole-owner','inherited-owner'):
        p=D/f'presentation-ot-{typ}-program-v1.json'
        assert sha(p)==ot['sha256'][p.name]
        for grp in load(p)['scenes']:
            sc=grp['scene']
            if sc not in allowed_scene:continue
            for a in grp['actions']:
                pc=a['origin_site']['offset']
                if pc in programs[sc]:
                    assert a['operations']==programs[sc][pc]['operations']
                programs[sc][pc]=a; owners[sc][pc].append(typ)
        if typ=='source-visual':
            docs=load(D/'presentation-ot-approx-cues-v1.json')['scenes']
        else:
            docs=[g['alternate_cues'] for g in load(D/f'presentation-ot-{typ}-upgrades-v1.json')['rows']]
        for d in docs:
            sc=d['scene']
            if sc not in allowed_scene:continue
            for before in d['before']:
                for a in before['actions']:
                    if a.get('command')=='ot.stage_approx' and a.get('status')=='selected':
                        cues[typ,sc,a['id']]=[before['anchor'],a.get('approx_source_predecessor')]
    return programs,owners,cues

def place(x,seat,off):
    u,w=x['o'],x['s']
    if not off: x['point']=[400 if seat==0 else 200 if seat==1 else 600,0]
    elif seat==0:x['point']=[400,600-u[1]]
    elif seat==1:x['point']=[400-w[0]-u[0],0]
    else:x['point']=[1200-u[0],0]

def order(seq,j,direction):
    if direction not in ('front','back'):return
    seq.remove(j)
    seq.insert(0 if direction=='front' else len(seq),j)

def motion(x,args,seq,j):
    # Endpoints only. Track unfinished jobs as potential uncertainty even when the endpoint is known.
    field=args['source_text']
    for word in field.split():
        i=0;fade=None;timed=False
        while i<len(word):
            m=re.match(r'(a-?\d+|\d+|[iofb]|!?[lrc]|[<>+\-\[\]$_^%]\d*)',word[i:])
            if not m:
                x['uncertain']=True
                return
            k=m[1];i+=len(k)
            if k[0].isnumeric() or k[0]=='a':continue
            if k in ('i','o'):fade=k;continue
            if k in ('f','b'):
                order(seq,j,'front' if k=='f' else 'back')
                continue
            timed=True
            if k[-1] in 'lrc':place(x,{'c':0,'l':1,'r':2}[k[-1]],k.startswith('!'))
            elif k[0] in '<>+-':x['point'][int(k[0] in '+-')]+=int(k[1:] or 1)*25*(-1 if k[0] in '<-' else 1)
        if fade and (timed or not args.get('default_ms')):x['alpha']=255 if fade=='i' else 0
    x['active']=bool(args.get('default_ms'))

def rect(x):
    return [x['point'][0]+x['o'][0]-400,x['point'][1]+x['o'][1],*x['s']]
def onscreen(x):
    u,v,w,h=rect(x)
    return u<800 and v<600 and u+w>0 and v+h>0 and x['alpha']>0
def grade(x):
    if x.get('uncertain') or x.get('active') or x.get('zoom'):return 'uncertain'
    if not x['alpha']:return 'transparent'
    return 'on' if onscreen(x) else 'out'
def pair(a,b):
    return profiles[a['id']]['actor_id']==profiles[b['id']]['actor_id'] and profiles[a['id']]['character_id']==profiles[b['id']]['character_id']
def stamp(x):
    if not x:return None
    return (x.get('key'),x['point'],x['alpha'],x.get('fx'),x.get('zoom'))
def brief(x):
    if not x:return None
    return {k:x.get(k)for k in ['id','key','pc','point','alpha','guard','use']}|{'rect':rect(x),'area':grade(x)}
def gate(x):
    return x['args'].get('source_gate')=={'flag':905,'equals':0}

def ot_replay():
    programs,owners,cues=ot_programs()
    targets=[]
    status=Counter();matching=set();covered=set()
    for sc in sorted(programs):
        rows=programs[sc]
        current=[{},{}];bg=[None,None];z=[list(range(6)),list(range(6))]
        recent=[[],[]];effects=[[],[]]
        order0=sorted(rows)
        sequence={pc:i for i,pc in enumerate(order0)}
        for pc in order0:
            act=rows[pc];callee=act['origin_site']['callee']
            for op in act['operations']:
                m=op['method'];a=op['args'];g=a.get('group');k=a.get('slot')
                if m=='copy_front_to_back':
                    for x in current[0].values():
                        x['active']=False
                        x.pop('zoom',None)
                    current[1]=deepcopy(current[0]);bg[1]=bg[0];z[1]=z[0][:]
                    effects[1]=effects[0][:]
                    recent[1]=[[pc,m]]
                elif m=='clear_group':current[g]={};recent[g].append([pc,m])
                elif m=='stage_visual' and a['op']=='prepare':
                    if a.get('clear'):current[g]={}
                    bg[g]=[a.get('asset_key') or 'rgb:'+str(a.get('color')),pc]
                    recent[g].append([pc,m]);effects[g]=[]
                elif m=='dynamic_background_prepare':
                    bg[1]=['dynamic',pc];recent[1].append([pc,m])
                elif m=='background_effect':
                    for gi in ([g] if g in (0,1) else [0,1]):
                        effects[gi].append([pc,a['op']])
                        recent[gi].append([pc,m,a['op']])
                elif m=='actor':
                    recent[g].append([pc,m,k])
                    if a['key'] in ('','0'):
                        current[g].pop(k,None)
                        continue
                    desc=op['bindings'][a['key']];geo=desc['geometry']
                    origin=geo['native_origin'];size=geo['native_size']
                    old=current[g].get(k,{})
                    identity=refs_ot.get((sc,pc))
                    if identity:
                        matching.add((sc,pc))
                        assert (size,origin)==(identity[4],identity[5]),(sc,pc,size,origin,identity)
                    retained=old.get('key')==a['key'] and not old.get('fx')
                    x={'id':identity[0] if identity else None,'use':identity[1]if identity else None,
                       'pc':pc,'o':origin,'s':size,'point':list(old.get('point',[400,0])),
                       'key':a['key'],'alpha':old.get('alpha',255),'guard':gate(act),
                       'active':bool(old.get('active') and retained)}
                    if old.get('uncertain'):x['uncertain']=True
                    if not retained:order(z[g],k,'front' if callee in (82052,115772) else a.get('order'))
                    current[g][k]=x
                elif m in ('motion','place','layer','portrait_effect','portrait_zoom','force_motion_end','wait_motion') and g in (0,1):
                    recent[g].append([pc,m,k])
                    x=current[g].get(k)
                    if m=='layer':order(z[g],k,a['direction'])
                    if not x:continue
                    if m=='motion':
                        x.pop('zoom',None)
                        motion(x,a,z[g],k)
                    elif m=='place':
                        place(x,a['placement'],a['offstage'])
                        x['uncertain']=False
                    elif m=='portrait_effect':x['fx']=a.get('effect_word')
                    elif m=='portrait_zoom':x['zoom']=a.get('source_scale')
                    elif m in ('wait_motion','force_motion_end'):
                        x['active']=False
                        x.pop('zoom',None)
                elif m=='transition':
                    sp=a['spec'];h=sp['helper'];stack=sp['raw_stack']
                    if h in clear:
                        current[1]={}
                        if h==116144:bg[1]=bg[0]
                        elif h in (106396,106844):bg[1]=['rgb:'+str(0 if h==106396 else 16777215),pc]
                        elif sp.get('prepare_asset_key'):bg[1]=[sp['prepare_asset_key'],pc]
                        elif not sp.get('prepared_by_source'):bg[1]=None
                    oldc,newc=current
                    for i,x in oldc.items():
                        if not x.get('id'):continue
                        for j,y in newc.items():
                            if not y.get('id') or not pair(x,y):continue
                            cross=i!=j
                            if cross and (stamp(x)==stamp(newc.get(i)) or stamp(y)==stamp(oldc.get(j))):continue
                            pending_row=pending.get((sc,pc,i)) if not cross else None
                            same_img=x['id']==y['id']
                            changed_pos=x['point']!=y['point']
                            if not cross and profiles[x['id']]['pose_id']!=profiles[y['id']]['pose_id']:
                                covered.add((sc,pc,i,x['id'],y['id']))
                            boundary=(not cross and not same_img and profiles[x['id']]['pose_id']!=profiles[y['id']]['pose_id'] and ('on'!=grade(x) or 'on'!=grade(y)))
                            if not pending_row and not cross and not (same_img and changed_pos) and not boundary:continue
                            if pending_row:
                                assert x['id']==pending_row['old']['id'] and y['id']==pending_row['new']['id']
                                assert x['pc']==pending_row['old']['site'] and y['pc']==pending_row['new']['site']
                            same_pose=profiles[x['id']]['pose_id']==profiles[y['id']]['pose_id']
                            diff=[slot for slot in sorted(set(oldc)|set(newc))if slot not in(i,j)and stamp(oldc.get(slot))!=stamp(newc.get(slot))]
                            old_order=[k0 for k0 in z[0]if k0 in oldc]
                            new_order=[k0 for k0 in z[1]if k0 in newc]
                            lines=order0[min(sequence[x['pc']],sequence[y['pc']]):sequence[pc]+1]
                            chain=set(act.get('approx_chain',[]))|{act['id']}
                            together=all(rows[v]['id']in chain and gate(rows[v]) for v in lines)
                            chainrows=[(v,rows[v])for v in lines if rows[v]['id']in chain]
                            chosen=[typ for typ in owners[sc][pc]if all((typ,sc,rows[v]['id'])in cues for v in [x['pc'],y['pc'],pc])]
                            delivery=next((cues[typ,sc,act['id']] for typ in chosen),[act['anchor'],act.get('approx_source_predecessor')])
                            status['cue_triple'if chosen else 'program_only']+=1
                            duration=stack[2]or 1000 if h==108908 else (stack[3] or (300 if h==115772 else 1000))if h in (115772,110656) else stack[2]
                            unique=sum(bool(o.get('id'))and pair(x,o) for o in oldc.values())==1 and sum(bool(o.get('id'))and pair(x,o) for o in newc.values())==1
                            same_bg=pointcmp(bg[0][0] if bg[0]else None,bg[1][0]if bg[1]else None)
                            family='pending' if pending_row else 'cross_slot' if cross else 'boundary' if boundary else 'same_image_move'
                            filter_record=filters.get((sc,pc))
                            if h==110656 and pending_row:assert filter_record
                            targets.append({'family':family,'scene':sc,'pc':pc,'actor':profiles[x['id']]['actor_id'],
                                           'slot':i,'to':j,'old':brief(x),'new':brief(y),
                                           'other':diff,'other_info':[[slot,brief(oldc.get(slot)),brief(newc.get(slot))]for slot in diff],'orders':[old_order,new_order],'pose':not same_pose,
                                           'same_image':same_img,'point_changed':changed_pos,'unique':unique,
                                           'helper':h,'ms':duration,'filter':filter_record['kind'] if filter_record else None,
                                           'bg':same_bg,'pages':list(bg),'recent':deepcopy(recent),
                                           'gate_chain':together,'previous_gate':x['guard'],'incoming_gate':y['guard'],
                                           'source_order':x['pc']<y['pc'],'owner':chosen,'anchor':delivery[0],
                                           'prior':delivery[1],'count':len(lines),'chain_count':len(chainrows)})
                    current.reverse();bg.reverse();z.reverse();effects.reverse();recent=[[],[]]
    assert len([t for t in targets if t['family']=='pending'])==len(pending)==241
    assert covered=={(v['scene'],v['site'],v['slot'],v['old']['id'],v['new']['id'])for v in ot['rows']}
    assert len(covered)==6361
    return targets,status,len(matching)
