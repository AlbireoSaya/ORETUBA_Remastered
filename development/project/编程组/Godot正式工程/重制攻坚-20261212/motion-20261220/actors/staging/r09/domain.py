"""Recompute the r09 story intersection from the fixed #78 survey and r03 identity.
No staging source or pack is used as authority for identity or sampler coverage.
"""
from collections import Counter,defaultdict
import json,re,sys
import inspect_sources as g
from inspect_sources import p,s,r8,coordinate,eye_rect
from build import content,digest,preserve,F,I,FACE,GUIDES,SHADER

PROOF='0d97dd29de472a5b9342ca2e81ac5cd1d077ef1a172b54d7b6054b784525b41a'
RECEIPT='4db201e5847ce8c7d1064d01ac63cc7f1ffc7583d3870844ef2bce026ab7028a'
MAP='050d35c48aaeb34079149a9530fad812f20bf9a0b44c3c31d0761169cddc973e'
BASE='de6aea76cde0c4fc6f47f18c4a472bc6c31c872eb01a92b15e7a9ec20d9cb94d'
PRIOR='e238d1542039f1470cb331529bda936ecbb6731393dca3ad05b0487e98d5b5e3'
PREFIX='portrait:'
def keys(s):
    return {PREFIX+n for n in s.split()}
EXCLUDE=keys('asu_a11l asu_a11x asu_g08l asu_g08x extra_kob_019_v775 extra_kob_020_v101 extra_kob_023_v787 extra_kob_024 hiy04b hiy_c16l kob06f kob06g')
HAD_LEFT=keys('kob03h kob07h')
BOTH=HAD_LEFT|keys('kob03b')
NATIVE=keys('asu01j kin02 kin02i kin02n kin03 kin03i kin03n kob03g kob07g kob08g')
LEGACY=keys('kob07k kob07n')
ONE_EYE=keys('miy01 miy01b miy02b miy03 miy07')
SPECIAL=keys('extra_hiy_024_v1204 kin02i kob03g kob07g kob08g min01e')

def asset(row):
    if 'parts' in row:
        assert row['parts'] and all(part['eligible']and part['id']=='part:'+part['sha256'] for part in row['parts'])
        return {part['id']:part['sha256']for part in row['parts']}
    return {row['id']:row['sha256']}

def prior(face,targets):
    src=face.decode()
    def section(name):
        part=src.split('var '+name+' := ',1)[1].split('set_shader_parameter(&"motion_'+('cheek'if name=='mark'else name)+'",'+name+')',1)[0]
        subset=targets&set(re.findall(r'"(portrait:[a-z0-9_]+)"',part))
        assert all('begins_with' not in line or 'portrait:kaz04' in line for line in part.splitlines())
        return subset,part
    mark,mark_src=section('mark')
    floor,floor_src=section('cheek_floor')
    sockets,body=section('socket')
    ink=set(s.opened(face))&targets
    assert sockets==keys('min01e')
    assert 'elif key in ["portrait:min01","portrait:min01e","portrait:min01i","portrait:min01n"]:\n\t\tsocket = 4.0' in body
    assert mark==HAD_LEFT and floor==keys('extra_pre_hiy03 min01e') and ink==NATIVE
    def extracts(name,block,ks):
        rows={k:(d,list(map(float,v.split(','))))for k,d,v in re.findall(r'elif key == "([^"]+)" and _closed == "([^"]+)":\n\t\t'+name+r' = Vector4\(([^)]+)\)',block) if k in ks}
        assert rows.keys()==ks
        return rows
    return extracts('mark',mark_src,mark),extracts('cheek_floor',floor_src,floor),sockets,ink

def calc(current):
    actors,face,roots,people,views,sites,active=current
    assert p.encode(g.existing(*current))==content(g.OUT/'baseline.json',BASE)
    evidence=json.loads(content(p.VERT/'full-78-receipt.json',RECEIPT))
    assert evidence['proof_files']['full-78-proof.jsonl']==PROOF
    records=list(map(json.loads,content(p.VERT/'full-78-proof.jsonl',PROOF).splitlines()))
    assert len(records)==88 and len({(v['id'],v['side']) for v in records})==88
    all_keys={x['id']for x in records}
    ids=all_keys&roots
    assert len(all_keys)==86 and all_keys-ids==EXCLUDE and len(ids)==74 and ids<=active
    assert g.EXCLUDED<EXCLUDE and EXCLUDE&people.keys()==keys('hiy04b')
    lids=json.loads(actors['motion/faces/lids.json'])
    joins=json.loads(actors[GUIDES])
    speech=json.loads(actors['motion/faces/speech.json'])
    index=json.loads((F/'identity/project/motion/identity/index.json').read_bytes())
    assert not all_keys&(index['aliases'].keys()|set(index['aliases'].values()))
    assert not EXCLUDE&(sites.keys()|set(index['art'].values()))
    assert not {view[0] for path in (F/'identity/project/motion/identity').glob('source-*.json')
               for view in json.loads(path.read_bytes())['views']}&EXCLUDE
    windows=json.loads(content(I/'resources/r02/windows.json',MAP))
    assert len(windows)==242 and sum(map(len,windows.values()))==1731
    assert Counter(w[1]for w in windows['portrait:hiy04b'])=={'mouth':11}
    uris=defaultdict(list)
    for uri,key in index['art'].items():
        uris[key].append(uri)
    mark,floor,sockets,ink=prior(face,ids)
    counts=Counter()
    grouped=defaultdict(list)
    for cell in records:
        if cell['id'] in ids:grouped[cell['id']].append(cell)
    assert {k for k in ids if len(grouped[k])>1}==keys('kob03b')
    assert {k for k in ids if not sites.get(k)}==LEGACY
    assert {k for k in ids if len(people[k]['facial']['eyes'])==1}==ONE_EYE
    assert {k for k in ids if isinstance(joins[k],dict)}==keys('cit001 cit01n kin02n kin03n')
    assert {k for k in ids if any(cell['autofit']=='guard' for cell in grouped[k])}==SPECIAL
    output={}
    for k in sorted(ids):
        row=people[k]
        d,zoom,dx,dy=lids[k][:4]
        other=people[d]
        assert row['eligible'] and other['eligible'] and row['actor_id']==other['actor_id']
        assert len(uris[k])<=1
        if k in LEGACY:
            assert uris[k][0].endswith('/'+row['sha256']+'.png')
        for old in [mark,floor]:
            if k in old:assert old[k][0]==d
        eye_list=[e for e in row['facial']['eyes']if e.get('visible')]
        assert len(eye_list)==(1 if k in ONE_EYE else 2) and all(e['blink']and not e['closed']for e in eye_list)
        assert 'tears'not in joins[k]
        cover=joins[k].get('cover') if isinstance(joins[k],dict)else None
        registered=eye_rect(row,lids[k],False,d,people)
        pack,=(m[2]for m in windows[d]if m[:2]==[k,'lid'])
        assert pack[0]<=registered[0]<registered[2]<=pack[2]and pack[1]<=registered[1]<registered[3]<=pack[3]
        state={'donor':d,'legacy_uri':next(iter(uris[k]),None),'pair':lids[k][:4],
               'window':registered,'reserved':pack,'cover':cover,'old_socket':4 if k in sockets else 0,
               'old_mark':mark.get(k,[None,None])[1],'old_floor':floor.get(k,[None,None])[1],
               'old_pen':k in ink,'registration':{},'sites':sites.get(k,[])}
        for cell in grouped[k]:
            side=cell['side']
            assert side in (0,1)and cell['level']=='confirmed'and cell['donor']==d and cell['placement']==lids[k][:4]
            assert cell['single_sources']['open_assets']==asset(row)and cell['single_sources']['closed_assets']==asset(other)
            assert k not in HAD_LEFT or side==1
            assert k not in floor or not any(floor[k][1][2*side:2*(side+1)])
            ordinal=0 if k in ONE_EYE else side
            assert k not in ONE_EYE or side==1
            x,y,w,h=eye_list[ordinal]['rect']
            measured=cell['projected_source']
            points=[cell['original_xy'],cell['additional_xy'],measured['original'],measured['additional']]
            closed_x,closed_y=measured['additional'][0]*zoom+dx,measured['additional'][1]*zoom+dy
            for name,center in [('open',measured['original']),('closed',(closed_x,closed_y))]:
                component=cell['raw_geometry'][name]['component']
                assert max(abs(center[i]-component[i]-.5)for i in range(2))<.001
            assert registered[0]+.5<closed_x<registered[2]-.5 and registered[1]+.5<closed_y<registered[3]-.5
            assert all(-.365<(tx-x)/w<1.365 and -.38<(ty-y)/h<1.91 for tx,ty in points)
            projection=max((coordinate(v,row,pt) for v in views.get(k,{}).values()for pt in points),default=None)
            entry={n:cell[n] for n in ['autofit','projected_source','original_xy','additional_xy','cluster','decision','handoff','lower_guard']}
            entry.update(row=.25 if ordinal==0 else .75,eye=[x,y,w,h],max_projection_error=projection)
            state['registration'][str(side)]=entry
            counts['right'if side else'left']+=1
        output[k]=state
    assert counts=={'left':5,'right':70}
    source_calls=json.loads(content(s.OUTPUT/'uses.json',PRIOR))
    assert all(sites.get(k,[])==record for k,record in source_calls.items())
    assert source_calls.keys()&ids==keys('kin02 kin02i kin02n kin03 kin03i kin03n')
    def stats(keys):
        calls=[a for k in sorted(keys)for a in sites.get(k,[])]
        return {'roots':len(keys),'uris':sum(len(uris[k])for k in keys),'sites':len(calls),
          'scenes':len({tuple(a[:2])for a in calls}),'by_source':dict(Counter(a[0]for a in calls))}
    summary=stats(ids)
    summary.update(counts)
    summary.update(donors=len({rec['donor']for rec in output.values()}),clusters=len({tuple(v['cluster'])for v in records if v['id']in ids}))
    assert [summary[k]for k in ('roots','sites','scenes','uris','donors','clusters')]==[74,1680,228,62,29,30]
    combined=stats(ids|source_calls.keys())
    assert [combined[k]for k in ('roots','sites','scenes','uris')]==[114,2696,271,98]
    return {'pins':{'proof':PROOF,'receipt':RECEIPT,'actors':p.A07,'identity':p.I03,'resources':p.R02,
          'windows':MAP,'shader':digest(actors[SHADER]),'overlay':digest(face),'prior':PRIOR},
          'prior':{'left_mark':sorted(HAD_LEFT),'both_after':sorted(BOTH),'socket':sorted(sockets),
                   'opposite_floor':sorted(floor),'preexisting_pen':sorted(ink),'single_visible':sorted(ONE_EYE)},
          'excluded':sorted(EXCLUDE),'rows':output,'counts':summary,'combined':combined,
          'status':'Formal mapping of trial observations only. Source positions are observations, not final anchors.'}

def verify(write):
    raw=p.encode(calc(g.base()))
    path=g.OUT/'domain.json'
    if write:preserve(path,raw)
    assert path.read_bytes()==raw
    print(path.name,len(raw),digest(raw),json.loads(raw)['counts'])

if __name__=='__main__':
    assert sys.argv[1:] in ([],['--write'])
    verify(bool(sys.argv[1:]))
