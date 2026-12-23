"""Reproduce the supplemental, static-only r01 findings. No runtime packages or media are generated."""
import sys
if sys.flags.optimize or not sys.dont_write_bytecode:
    raise SystemExit('Use python -B without -O')
import ot_boundaries as ot
import ota_dispatched as ota
from replay import *

def cross_controls():
    import replay as rr
    old_expose=rr.expose
    same=[]
    def watch(src,sc,pc,method,before,after,b0,b1,time,mixture,**meta):
        old_expose(src,sc,pc,method,before,after,b0,b1,time,mixture,**meta)
        for i,x in before.items():
            if not x or not x.get('id')or x.get('opacity',1)<=0:continue
            for j,y in after.items():
                if not y or y.get('id')!=x['id']or y.get('opacity',1)<=0:continue
                if i!=j and (rr.sig(before.get(j))==rr.sig(y) or rr.sig(after.get(i))==rr.sig(x)):continue
                if i==j and rr.pointcmp(x.get('point'),y.get('point'))!='changed':continue
                same.append(dict(source=src,scene=sc,pc=pc,method=method,old=x['pc'],new=y['pc'],slot=i,to=j,id=x['id'],old_position=x.get('point'),new_position=y.get('point'),bg=rr.pointcmp(b0,b1),ms=time,anchor=meta.get('anchor'),frames=meta.get('frames')))
    rr.expose=watch
    try:
        rr.r06_scan()
        rr.rmore_scan()
        rr.pre_scan()
        rr.otv_scan()
        rr.np_scan()
    finally:
        rr.expose=old_expose
    
    assert [(x['source'],x['pc']) for x in same]==[('OTR',9979),('OTR',10175),('NP',25040)]
    return same

def main():
    assert sys.argv[1:] in ([],['--verify'],['--emit'])
    assert sha(I/'base/backup/Wingless.pck')=='ca3d7d5b1466e8d70f179641ac23208af5a32fd5b2a3215b4088bc0069722dc0'
    assert sha(FC/'replay.py')=='05ec79efda24ee74d47d2d956e86cc5d64cd4499a50fca3c496880d3e19bb932'
    assert sha(I/'reviews/actors-r01/prelude.json')=='f1ecf2c4f679d591c33b11a5ef007a18d29c987bc402256937c50358a7242f6b'
    raw=gzip.decompress(tracked(IC/'rows-r01.jsonl.gz'))
    assert hashlib.sha256(raw).hexdigest()=='d4189da10bd8d3a653d586f5da1d9840261e8d6d4c95dbcf7958e768477cf1d2'
    rows=[json.loads(l) for l in raw.splitlines()]
    def changed(x):
        return x['pose'] and x['slot']==x['to_slot']
    def nonzero(x):
        return x['duration_ms']>0 and x['method'] not in ('draw_bustshot','ota.73','live.op73','CharacterOpen','pre.actor_prepare')
    def compare(ls):
        p=[x for x in ls if changed(x)]
        q=[x for x in p if nonzero(x)]
        m=[x for x in q if x['bg']=='changed' or x['other_layers']]
        def count(t):
            return dict(pairs=len(t),sites=len({(x['src'],x['scene'],x['pc'])for x in t}),
                        scenes=len({(x['src'],x['scene'])for x in t}),methods=Counter(x['method']for x in t))
        return dict(all=count(p),nonzero=count(q),multi=count(m),unknown_bg=sum(x['bg']=='unknown'for x in q))
    old=[x for x in rows if x['src']=='OTA']
    info,proof=ota.ota_replay()
    now=events[:]
    assert sum(info['promotion'].values())==1178
    assert all(x['src']=='OTA' for x in now)
    new_ref={ota.key(x):x for x in now}
    assert len(new_ref)==len(now)
    earlier={ota.key(x):x for x in old}
    old_unknown=[x for x in old if changed(x) and nonzero(x) and x['bg']=='unknown']
    rest=[x for x in old_unknown if not x['other_layers']]
    assert len(old_unknown)==73 and len(rest)==68
    lookups=[]
    for v in old_unknown:
        h=new_ref.get(ota.key(v))
        if not h:
            assert v['scene']=='12_1d' and v['pc']==7959
        else:
            assert h['old_bg']==h['new_bg'] and h['old_bg']
        lookups.append(dict(key=list(ota.key(v)),earlier_group='68'if not v['other_layers']else '5',
                            source=h['bg_source'][0]if h else None,asset=h['old_bg']if h else None,
                            result='both'if h else 'cleared_at_7442_published_at_7464'))
    old_cross=[x for x in old if x['slot']!=x['to_slot']]
    new_cross=[x for x in now if x['slot']!=x['to_slot']]
    assert len(old_cross)==18 and not {ota.key(x)for x in old_cross}&set(new_ref)
    assert sorted((x['pc'],x['pose'])for x in new_cross)==[(8277,True),(9361,False),(10836,False)]
    assert len(info['moves'])==1 and info['moves'][0]['pc']==17434
    assert all(x['bg']!='unknown' for x in now if changed(x))
    diff={'removed':[list(k)for k in sorted(earlier.keys()-new_ref.keys()) if changed(earlier[k])],
          'added':[list(k)for k in sorted(new_ref.keys()-earlier.keys()) if changed(new_ref[k])],
          'old_cross_excluded':[list(ota.key(v))for v in old_cross]}
    updated=[x for x in rows if x['src']!='OTA']+now
    other_moves=cross_controls()
    subjects,status,n=ot.ot_replay()
    assert n==13974 and status=={'cue_triple':261}
    remain=[v for v in subjects if v['family']=='pending']
    former=[x for x in remain if not ot.pending[x['scene'],x['pc'],x['slot']]['backdrop_known']]
    assert len(former)==14 and sum(x['bg']=='same'for x in former)==13
    assert [(v['scene'],v['pc'])for v in remain if v['bg']=='changed']==[('s01_10c.sob',8880)]
    assert [(v['scene'],v['pc'])for v in remain if v['other'] and v['other_info'][0][1]['area']=='on']==[('s04_23a.sob',55908)]
    assert [(v['scene'],v['pc'])for v in remain if v['gate_chain']]==[('s04_11b.sob',28612)]
    cues=defaultdict(list)
    for v in subjects:cues[v['scene']].append(v)
    xdir=D/'执行稿/r07'
    for q in load(xdir/'manifest.json')['scenes']:
        if q['source']!='OT' or q['scene']not in cues:continue
        p=xdir/q['file']
        assert sha(p)==q['sha256']
        steps=load(p)['steps']
        idx={v['id']:i for i,v in enumerate(steps)}
        for v in cues[q['scene']]:
            i=idx.get(v['anchor'])
            if i is not None:
                v['bounds']=ota.neighbors(steps,i) if steps[i]['kind']!='line' else [ota.neighbors(steps,i)[0],steps[i]['id']]
                v['prior_precedes']=idx.get(v['prior'],len(steps))<i
    examples={'OT': [v for v in subjects if v['scene']in {'s01_10c.sob','s01_12c2.sob','s02_15c.sob','s04_11b.sob','s04_23a.sob'}
                     and v['pc']in {8880,10416,13320,30600,31052,28612,55908}],
              'OTA': [v for v in now if v['slot']!=v['to_slot'] or (changed(v) and v['method']=='ota.96')],
              'OTA_same_image':info['moves'],'other_same_image':other_moves}
    assert len(examples['OT'])==7
    assert all('bounds' in t and t['prior_precedes'] for t in subjects)
    assert {k:len(v)for k,v in diff.items()}=={'added':90,'removed':64,'old_cross_excluded':18}
    report={'type':'static source call sites, no visibility or control-flow certification',
            'signed_identity':sha(FI/'seals/r01.json'),'supplements':sha(IC/'summary-r01.json'),
            'ot_pins':{'matrix':sha(ot.OT_FILE),'filters':sha(ot.FILTER_FILE)},
            'ot':{'other_or_pending':len(remain),'kinds':Counter(x['filter']or 'cross' for x in remain),
                  'old_new_areas':Counter(x['old']['area']+'-'+x['new']['area']for x in remain),
                  'background':Counter(x['bg']for x in remain),'recovered_14':[[v['scene'],v['pc'],v['pages']]for v in former],
                  'relative_order_changed':sum(x['orders'][0]!=x['orders'][1]for x in remain),
                  'other_slots_changed':sum(bool(x['other'])for x in remain),'position_changed':sum(x['point_changed']for x in remain),
                  'controls':Counter(v['family'] for v in subjects),'selected':status,
                  'anchor_in_r07':sum('bounds'in x for x in subjects),
                  'prior_precedes':sum(x.get('prior_precedes',False)for x in subjects)},
            'ota':{'prior':compare(old),'normalized':compare(now),'promotion':info['promotion'],
                   'delta':{k:len(t)for k,t in diff.items()},'recovered':len([x for x in lookups if x['result']=='both']),
                   'inherited':info['links'],'parent_end':info['ending']},
            'five_sources_prior':compare(rows),'five_sources_updated':compare(updated)}
    assert report['five_sources_updated']['all']['pairs']==5377
    assert report['five_sources_updated']['multi']['pairs']==256
    assert report['five_sources_updated']['nonzero']['sites']==3885
    obj={'summary':report,'targets':examples,'ota-backgrounds':lookups,'ota-delta':diff|{'normalized_page_sites':info['page_promotions']}}
    for file in ['replay.py','ot_boundaries.py','ota_dispatched.py','supplement.py']:
        tracked(FC/file)
    obj['pins']=pins
    payload={k+'-supp-r01.json':(js(v)+'\n').encode('utf-8') for k,v in obj.items()}
    for name,items in [('ot',subjects),('ota',now)]:
        payload[name+'-supp-r01.jsonl.gz']=gzip.compress(''.join(js(t)+'\n'for t in items).encode(),compresslevel=9,mtime=0)
    for fname,content in payload.items():
        path=IC/fname
        if '--emit'in sys.argv and not path.exists():
            with path.open('xb') as writer:writer.write(content)
        actual=path.read_bytes()
        if fname.endswith('.gz'):
            assert gzip.decompress(actual)==gzip.decompress(content)
        else:assert actual==content
        print(fname,len(actual),hashlib.sha256(actual).hexdigest())
if __name__=='__main__':
    main()
