"""B2 all-entry verification. From the repo root run Python -B -X utf8 verify.py."""
import os,sys,re,json,hashlib,math
from pathlib import Path
from collections import Counter,defaultdict
HERE=Path(__file__).resolve().parent
ROOT=next(v for v in HERE.parents if (v/'Galgame.md').is_file())
Y=HERE.parents[1]
TEMP=ROOT/'临时/Wingless-CGBreath-20261220'
WORK=TEMP/'geometry'
OUT=WORK/'rerun'
BASE=ROOT/'临时/Wingless-Gallery-20261220/release/preview10/Wingless.pck'
DATA=ROOT/'成品/我们没有翅膀 重制版/formal_data'
CAND=HERE.parent/'motion'
TMP=WORK/'tmp';TMP.mkdir(exist_ok=True,parents=True)
for k in ['TEMP','TMP','TMPDIR','APPDATA','LOCALAPPDATA','XDG_CACHE_HOME']:os.environ[k]=str(TMP)
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[k]='1'
sys.dont_write_bytecode=True
sys.path.insert(0,str(Y/'ui-r40/release'))
from pck40 import parse
from mesh import *
BASE_SHA='ee3da3d4bde423151a3f83be020f01bd94bb0460a60d211aab50b6692a32d5de'
CAND_SHA='24327d44505517e2cc774be3be73ee4142ead0220d4318be182be54521737071'
AGE_SHA='550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf'
CAT_SHA='77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059'
CASES=('cg:asu10a','cg:kob18','cg:kob18a','cg:nar11a','cg:yy_18','cg:aki61b')
TARGETS={'cg:ai_07':('AI_07',8,7,'1bd3a6951c40dad9bedcd257d7e0ba03acdb65e051727ad5d418e420d54378e1'),
         'cg:cg_ai_02':('AI_02',2,5,'429880b3a21c9c5efda00faf34a9e5d7a00f1911454c2fa90c5523805b910ae3')}
def sha(b):return hashlib.sha256(b).hexdigest()
def pinned(f,h):
    b=f.read_bytes()
    assert sha(b)==h,str(f)
    return b
def compact(obj):return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))
def write(name,value):
    OUT.mkdir(exist_ok=True,parents=True)
    body='\n'.join(map(compact,value)) if name.endswith('.jsonl') else json.dumps(value,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)
    (OUT/name).write_bytes((body+'\n').encode('utf8'))
def gdconst(text,name):return json.JSONDecoder().raw_decode(text.split('const '+name+' := ',1)[1])[0]
def inputs():
    pack=parse(pinned(BASE,BASE_SHA))
    seal=json.loads(pinned(CAND/'r02/r02.json',CAND_SHA))
    assert len(seal['hashes'])==7
    delta={}
    for k,h in seal['hashes'].items():
        path=CAND/'r02/project'/k
        if not path.is_file():path=CAND/'project'/k
        delta[k]=pinned(path,h)
    # Verify the actual shared shader equations, including lookup-backed programs.
    stem='motion/events/'
    eq={};new_eq={};frags={}
    for name in ['plain','basic','custom','paper']:
        k=stem+name+'.gdshader'
        a,b=(x[k].decode() for x in (pack,delta))
        old=a[a.index('float field_at('):a.index('cg_affected =')]
        old=re.sub(r'texelFetch\(cg_lookup,ivec2\((\w),(\d)\),0\)',lambda m: ['cg_joints','cg_indices_a','cg_indices_b','cg_zone','cg_turn'][int(m[2])]+'['+m[1]+']',old)
        eq[name]=sha(re.sub(r'\s+','',re.sub(r'//[^\n]+','',old)).encode())
        new_eq[name]=sha(b[b.index('void vertex()'):b.index('cg_affected =')].encode())
        a_tail=a[a.index('\n}',a.index('cg_affected ='))+2:].lstrip('\n')
        assert a_tail==b[b.index('\n}',b.index('cg_affected ='))+2:].lstrip('\n')
        frags[name]=sha(a_tail.encode())
    assert eq['plain']==eq['basic']!=eq['custom']==eq['paper']
    assert len(set(new_eq.values()))==1
    surface=delta[stem+'surface.gd'].decode();old=pack[stem+'surface.gd'].decode()
    for name in ('FINISH','CUSTOM_PICTURES'):assert gdconst(surface,name)==gdconst(old,name)
    assert old[old.index('static func _lattice'):old.index('static func _v4s')]==surface[surface.index('static func _lattice'):surface.index('static func _v4s')]
    assert old[old.index('static func _shader_for'):]==surface[surface.index('static func _shader_for'):]
    assert old[old.index('static func _lid'):old.index('func apply_frame')]==surface[surface.index('static func _lid'):surface.index('func apply_frame')]
    assert b'{"static": 0, "low": 12, "standard": 24, "high": 30}' in pack['motion/bridge.gd']
    index=json.loads(pack[stem+'index.json'])['items'];links=json.loads(pack[stem+'links.json'])
    rest=gdconst(surface,'REST')
    quiet=gdconst(delta[stem+'contract.gd'].decode(),'BLINK_ONLY')
    assert len(links['gallery'])==229 and len(links['story'])==440
    allkeys={v['id'] for s in ('gallery','story') for v in links[s].values()}
    assert allkeys=={k for k,r in index.items() if r['mode']=='motion'}
    for k in allkeys:
        d=index[k];zones=rest[d['sha256']]
        assert len(zones)==len(d['people']) and (not any(z[2] for z in zones))==(k in quiet)
    assert len(rest)==len(allkeys)
    fingerprints=dict(pack=BASE_SHA,seal=CAND_SHA,candidate=seal['hashes'],old_vertex=eq,new_vertex=new_eq,post_vertex=frags,
        base_members={k:sha(pack[k]) for k in [*delta,stem+'index.json',stem+'links.json','motion/bridge.gd','gallery/gallery.gd','gallery/viewer.gd']})
    return index,links,rest,gdconst(surface,'FINISH'),gdconst(surface,'CUSTOM_PICTURES'),fingerprints
def permitted(links):
    # Only these explicitly pinned, all-age pictures can be opened by B2.
    age=json.loads(pinned(DATA/'age-rating-r01.json',AGE_SHA))
    cat=json.loads(pinned(DATA/'gallery-catalog/index.json',CAT_SHA))
    assert age['gallery_catalog_sha256']==CAT_SHA
    groups={};ai=[];dyn=[];permitted={}
    for row in cat['pictures']:
        m=re.fullmatch(r'([A-Z]+_?[0-9]+)([A-Z]{1,2})?',row['label'].upper())
        gid=compact([row['kind'],m[1],row['sources'],row['image']['size'],row['routes']]) if m else row['id']
        groups.setdefault(gid,[]).append(row['id'])
        if row['kind']=='cg' and [r for r in row['routes'] if r in ('asuka','kyo','hiyoko','naru','misaki','kobato','ai')]==['ai'] and gid not in ai:ai.append(gid)
        r=links['gallery'].get(row['id'])
        if not r:continue
        assert r['image']==row['image'] and r['kind']==row['kind']
        if gid not in dyn:dyn.append(gid)
        key=r['id']
        if key not in CASES and key not in TARGETS:continue
        assert row['id'] in age['all_ages_gallery_entries'] and row['id'] not in age['gallery_entries']
        assert not any(s.split('/')[-1].lower()==(row['label']+'.elg').lower() for s in age['gallery_assets'])
        digest=row['image']['sha256']
        assert row['image']['file']==f'gallery-catalog/objects/{digest[:2]}/{digest}.png'
        if key in TARGETS:
            assert (row['label'],ai.index(gid)+1,dyn.index(gid)+1,digest)==TARGETS[key]
        pinned(DATA/row['image']['file'],digest)
        permitted[key]=dict(label=row['label'],id=row['id'],digest=digest,rect=r['rect'],group=gid,dynamic_index=dyn.index(gid)+1)
    assert len(permitted)==8 and len(groups)==750 and len(dyn)==138
    assert sum(bool(set(ids).intersection(age['all_ages_gallery_entries'])) for ids in groups.values())==688
    for key in TARGETS:
        g=permitted[key]['group']
        assert len(groups[g])==1
    return permitted
def shaders(card,entry,finish,custom):
    eyes=[e for p in card['people'] for e in p['eyes']]
    edits=finish.get(card['sha256'],{})
    simple=True
    for n,e in enumerate(eyes):
        adj=edits.get(str(n),{});a=adj.get('aperture',[])
        if e['style']!=0 or adj.get('code')!=1 or len(a)!=4 or a[3]!=0 or len(e.get('knots',[]))!=17:simple=False
    fixed=entry['mode']=='breath'
    if card['sha256']!=PAPER:
        if not eyes or fixed:return ['plain']
        if simple:return ['basic']
    image=entry.get('image',entry)
    display=image.get('sha',image.get('sha256'))
    if not fixed and custom.get(display)==[card['sha256'],*image['size'],*entry['rect']]:return ['custom','paper']
    return ['paper']
def run():
    index,links,rest,finish,custom,pins=inputs()
    safe=permitted(links)
    todo=defaultdict(list)
    for scope in ('gallery','story'):
        for use,e in links[scope].items():todo[e['id'],tuple(e['rect'])].append((scope,use,e))
    rows=[];charts={}
    for (key,rect),group in todo.items():
        card=index[key];people=card['people']
        data=evaluate(key,card,rect,rest[card['sha256']])
        for scope,use,e in group:
            pic=e.get('image',e);scale=screen(pic['size'],rect)
            cache=key+'|'+compact(rect)+'|'+compact([round(float(x),10) for x in scale])
            if cache not in charts:
                charts[cache]=measures(data,rect,scale,people)
            metrics=charts[cache]
            eyes=sum(len(p['eyes']) for p in people) if e['mode']=='motion' else 0
            body=sum(bool(c) for c in metrics['support'])
            mode=('both' if eyes else 'breath') if body else ('eyes' if eyes else 'still')
            assert (mode=='still')==(e['mode']=='breath' and body==0)
            record=dict(scope=scope,use=use,card=key,mode=mode,old_mode=e['mode'],people=len(people),eyes=eyes,active_people=body,chart=cache,
                        image=pic.get('sha',pic.get('sha256')),size=pic['size'],rect=rect,px_scale=scale.tolist(),programs=shaders(card,e,finish,custom))
            if scope=='story':record['source']=e['request']['source']
            else:record['kind']=e['kind']
            rows.append(record)
    assert len(rows)==669 and len(todo)==237
    assert {r['card'] for r in rows if r['scope']=='gallery' and r['mode']=='still'}==set(CASES)
    def summary(group):
        m=[charts[r['chart']] for r in group]
        res=dict(count=len(group),modes=Counter(r['mode'] for r in group),programs=Counter(k for r in group for k in r['programs']),
                 actors=Counter(r['people'] for r in group),old_modes=Counter(r['old_mode'] for r in group))
        for v in ('old','new'):
            def peak(k):
                hi=max(range(len(group)),key=lambda i:m[i][v][k])
                return [m[hi][v][k],group[hi]['card'],group[hi]['use']]
            res[v]={k:peak(k) for k in ['upper_sheet','manual_sheet','grad_frob_upper','n_active_verts']}
            for k in ('clock_screen_px','upper_screen','clock_sheet_px'):
                res[v][k]=np.max([x[v][k] for x in m],axis=0).tolist()
            res[v]['affected_regions']={k:sum(x[v]['regions'][k]>1e-8 for x in m) for k in m[0][v]['regions']}
        return res
    stats=dict(total=len(rows),grids=len(todo),profiles=len(rest),scaled_charts=len(charts),ticks=len(SAMPLE),rates=RATES,
               all_entries=summary(rows),static_inputs=[r for r in rows if r['mode']=='still'])
    for scope in ('gallery','story'):
        stats[scope]=summary([r for r in rows if r['scope']==scope])
    stats['multi']=summary([r for r in rows if r['people']>1])
    support=[s for x in charts.values() for s in x['support'] if s]
    stats['max_occupied_coat_gauge']=max(s['max_coat'] for s in support)
    stats['min_protected_clearance_lb']=min(s['clearance_lb'] for s in support)
    stats['all_active_12s_min_95pc_lid_ticks']=np.min([a for r in rows if r['eyes'] for a in charts[r['chart']]['blink_ticks_above_95']],axis=0).tolist()
    write('bindings.json',pins);write('safe.json',safe);write('entries.jsonl',rows);write('charts.json',charts);write('summary.json',stats)
    print(compact(stats['all_entries']))
if __name__=='__main__':run()
