"""Supplement r01 with compiled visual promotions, predecessor backdrops and placement controls."""
import sys
if sys.flags.optimize or not sys.dont_write_bytecode:
    raise SystemExit('Requires python -B and an X: Galgame root')
from replay import *

PENDING={'ota.original_pending','ota.native_graph.unimplemented','ota.route13.unimplemented',
         'ota.route14.unimplemented','ota.chapter_source_action_pending'}
cmd_text=tracked(B/'ota_compiled_program.gd').decode('utf8')
for f in ['presentation.gd','ota_actor_ambient.gd','ota_stage_ops.gd','ota_foreground_rows.gd','ota_original_stage.gd','ota_stage_display_more.gd','ota_stage_extra_display.gd','ota_actor_style.gd']:
    tracked(B/f)
VISUAL=set(json.loads(re.search(r'const VISUAL_OPS := (\[.+?\])',cmd_text)[1]))
assert sha(D/'ota-compiled-r01/manifest.json') in cmd_text
def site(s):
    z=s.get('origin',{}).get('site')
    return z if isinstance(z,dict) else {}
def promoted(s):
    cmd=s.get('command')
    if cmd=='ota.chapter_visual':
        assert s.get('native_dispatched') and s['origin']['system']=='OTA'
        return True
    wh=site(s); op=wh.get('opcode')
    if cmd not in PENDING or op not in VISUAL:return False
    if s.get('native_dispatched') is True:return True
    if cmd!='ota.chapter_source_action_pending':return False
    a=s['args']
    return s['kind']=='action' and s['origin']['system']=='OTA' and wh['coordinate']=='TOB_FILE' and all(re.fullmatch('[0-9a-fA-F]{64}',v) for v in [wh['record_sha256'],s['origin']['source_sha256']]) and a['rule']==f'tob.{op}' and isinstance(a['parameters'],list) and a['guard'].get('kind')=='always' and a['guard'].get('value')==1

def neighbors(steps,i):
    def line(rng):
        return next((steps[z]['id'] for z in rng if steps[z].get('kind')=='line'),None)
    return [line(range(i-1,-1,-1)),line(range(i+1,len(steps)))]

def key(a):
    return (a['scene'],a['pc'],a['slot'],a['to_slot'],a['previous'],a['current'])

def ota_replay():
    src='OTA'
    maprows(src)
    exp=Counter()
    links=defaultdict(list)
    evidence={}
    end_bg={}
    normalized={}
    evidence_paths=[]
    steps_by_scene={}
    same_moves=[]
    for sc,d in compiled(src):
        steps=steps_by_scene[sc]=d['steps']
        rows=[]
        for ix,s in enumerate(steps):
            if s.get('kind')=='dispatch':
                for dest in s.get('candidates',[]):
                    if dest.get('scene') not in (None,sc) and dest.get('source')==src:
                        links[dest['scene']].append([sc,site(s).get('offset'),dest.get('step')])
            if not promoted(s):continue
            wh=site(s);op=wh['opcode'];pc=wh['offset']
            if op is None or op<0:continue
            assert s['args']['guard']['kind']=='always'
            a=s['args']
            vs=[w.get('signed',w.get('decoded')) for w in a['parameters']]
            v=[int(w) if type(w)==float and w.is_integer() else w for w in vs]
            res=[q for q in dic(a['resources']) if q.get('site')=='tob:'+str(pc) and q.get('asset_key')]
            extra=s['command']!='ota.chapter_visual'
            if extra:
                exp[str(op)]+=1
                if op in (90,95,96,97,99,100,104):evidence_paths.append([sc,pc,op,s['command']])
            rows.append((ix,pc,op,v,res,extra))
        normalized[sc]=rows
    # Inherited layers are not new identity grants. Propagate only the proven background
    # for the requested predecessor families, never a prior actor across scene boundaries.
    use_links={'11_3b1','11_3b2','11_3d1','11_3d2','11_3d3','12_3a1','12_3a2','12_4c1','12_4c2',
               '14_6a1','14_6a2','14_6a3','14_6b','14_6c1','14_6c2'}
    assert all(links[c] for c in use_links)
    for sc in sorted(normalized):
        inherited=None
        if sc in use_links:
            assert all(step==steps_by_scene[sc][0]['id'] for prior,off,step in links[sc])
            candidates=[end_bg[prior] for prior,off,step in links[sc]]
            assert all(b==candidates[0] for b in candidates)
            inherited=candidates[0]
        bg=[inherited,None]
        pages=[{},{}]
        fx=[False,False]
        steps=steps_by_scene[sc]
        def bgid(n):
            return bg[n][0] if bg[n] else None
        for ix,pc,op,v,res,extra in normalized[sc]:
            def emit(frm,to,duration,kind):
                n=len(events)
                expose(src,sc,pc,'ota.'+str(op),frm,to,bgid(0),bgid(0 if op==73 else 1),duration,kind,
                       motion=any(vv.get('motion')for p in [frm,to]for vv in p.values()),effect=any(fx))
                if len(events)>n:
                    evidence[sc,pc]=[neighbors(steps,ix),bg[0],bg[0 if op==73 else 1]]
                    for e in events[n:]:
                        e['bounds']=neighbors(steps,ix)
                        e['bg_source']=[b[1:] if b else None for b in evidence[sc,pc][1:]]
                        if op==96:e['display']=v
                        if op==96:e['tone']=[frm[e['slot']].get('fx'),to[e['to_slot']].get('fx')]
                        e['before_sources']=[frm[k].get('id')for k in sorted(frm)]
                        e['after_sources']=[to[k].get('id')for k in sorted(to)]
                for slot,x in frm.items():
                    y=to.get(slot)
                    if not x.get('id') or not y or x['id']!=y.get('id') or pointcmp(x['point'],y['point'])!='changed':continue
                    same_moves.append(dict(scene=sc,pc=pc,slot=slot,old=x['point'],new=y['point'],id=x['id'],op=op,old_ref=x['pc'],new_ref=y['pc'],ms=duration,bounds=neighbors(steps,ix)))
            def trans(ms,kind):
                emit(pages[0],pages[1],ms,kind)
                pages.reverse();bg.reverse();fx.reverse()
            def copy():
                for x in pages[0].values():x.pop('motion',None)
                pages[1]=deepcopy(pages[0]);bg[1]=bg[0];fx[1]=fx[0]
            if op in (34,35):
                g=v[1] or 0
                bg[g]=[res[0]['asset_key'] if op==34 else 'rgb:'+str(v[0]),sc,pc]
                fx[g]=False
            elif op in (73,102):
                k=v[0]
                if op==102:copy()
                g=1 if op==102 else v[3]
                table=pages[g];old=deepcopy(table);pr=old.get(k,{})
                pos=pr.get('point',[400,600])
                if not v[1]:
                    table.pop(k,None)
                else:
                    assert len(res)==1
                    if v[2] is not None and v[2]>=0:pos=[[400,600],[200,600],[600,600]][min(v[2],2)]
                    q=res[0];entry=material(src,sc,q['site'],q,pos)
                    if entry['id']:
                        view=refs[src][sc,js(q['site']),entry['uid'],q['role'],entry['key']]
                        entry['size'],entry['origin']=view[4],view[5]
                    if pr.get('key')==entry['key']:
                        entry.update({j:pr[j] for j in ('opacity','motion','fx') if j in pr})
                    table[k]=entry
                if op==102:trans(v[3] or 300,'cross')
                elif not g:emit(old,table,0,'replace')
            elif op==80:pages[v[0]]={}
            elif op==90:copy()
            elif op in (81,82):
                g=v[3 if op==81 else 2] or 0
                ota_motion(v,op,pages[g])
            elif op in (85,86):
                for k,x in pages[0].items():
                    if k==(v[0] or 0):x.pop('motion',None)
            elif op==76:
                x=pages[v[3]].get(v[0])
                if not x:continue
                o=x.get('origin');size=x.get('size')
                x['point']= ([400,1200-o[1]],[400-o[0]-size[0],600],[1200-o[0],600])[v[1]] if o and size else None
                x.pop('motion',None)
            elif op in (74,75):
                x=pages[v[4 if op==74 else 2]].get(v[0])
                if x:x['fx']=[op,v[1]]
            elif op in (78,79):
                x=pages[v[1]].get(v[0])
                if x:x['z']=1 if op==78 else -1
            elif op==93:trans(v[0] or 1000,'cross')
            elif op==94:trans(v[1] or 1000,'rule')
            elif op in (95,96):trans(v[1],'style' if op==95 else 'display')
            elif op in (97,99,100,101,104):
                pages[1]={}
                fx[1]=False
                if op==97:bg[1]=['rgb:0',sc,pc]
                elif op==104:bg[1],fx[1]=bg[0],fx[0]
                else:
                    keys=[q['asset_key'] for q in res if q['role']=='named_scene_image']
                    assert len(keys)==1,(sc,pc,op,len(keys))
                    bg[1]=[keys[0],sc,pc]
                trans(v[{99:1,100:2,101:2}.get(op,0)] or 300,'exit')
            elif op in (37,38,39,40,41,47,48,59,63):fx[0]=fx[1]=True
        end_bg[sc]=bg[0]
    # The cross-slot sample must be clean on both pages. No tint time group matches BG39D/BG58B.
    clean=normalized['11_3b1']
    assert [pc for _,pc,op,*_ in clean if op in (71,74,75) and 1853<pc<=8277]==[]
    assert [pc for _,pc,op,*_ in clean if op==73 and 7721<=pc<=8277]==[7738,8090,8131,8172]
    assert next(v for _,pc,op,v,*_ in clean if pc==8277)==[1,1000,3,550,768]
    assert len(routed[src])==len(refs[src])==5030
    return {'promotion':exp,'page_promotions':evidence_paths,'moves':same_moves,'links':{k:links[k]for k in sorted(use_links)},'ending':{k:end_bg[k]for k in sorted({a[0]for u in use_links for a in links[u]})}},evidence
