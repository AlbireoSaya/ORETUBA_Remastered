"""Trace the original preparation/owner sites missing from the older compiler bridge."""
from selection import *

def collect():
    registered=defaultdict(list)
    pending={}
    active=Counter()
    hits=[]
    materials={}
    for k,ls in refs.items():
        for m in ls:
            q=m['request']
            if q['role']=='synchronized_face_crop':
                active['separate NP face']+=1
            elif q['source']=='Prelude':
                assert m['channel']=='prelude' and m['status']=='stage_plan'
                active['Prelude admission']+=1
            elif m['links']:
                active['parallel dispatch evidence']+=1
            else:
                pending[small(q)]=q
                if q['source']=='OT':
                    registered[(q['scene'],q['site'],q['asset_key'])].append(q)
    def hit(q,p,loc):
        sig=small(q)
        if sig not in pending:return
        del pending[sig]
        relative=p.relative_to(root).as_posix()
        if relative not in materials:materials[relative]=sha(p)
        hits.append([q,relative,loc])
        active['owner/'+p.parent.name+'/'+p.name.split('.tob')[0].split('.json')[0] if q['source']=='OT' else 'OTR exact request']+=1
    for f in sorted(D.glob('presentation-ot-*-owner-program-v1.json')):
        for s in load(f)['scenes']:
            if not any(q['scene']==s['scene'] for q in pending.values()):continue
            for a in s['actions']:
                for num,o in enumerate(a['operations']):
                    if o.get('method')!='actor':continue
                    token=o.get('args',{}).get('key','')
                    bindings=o.get('bindings',{})
                    if not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',token) or set(bindings)!={token}:continue
                    # This is precisely formal/ot_picture_calls.gd bind_operation. It is not a character lookup.
                    key='OT:CHR.LPK/'+token.lower()+'.elg'
                    if bindings[token].get('asset_key',key)!=key:continue
                    possibilities=registered.get((s['scene'],a['origin_site']['offset'],key),[])
                    if len(possibilities)==1:hit(possibilities[0],f,[a['id'],num])
    def walk(ob,loc):
        if type(ob)==dict:
            if set(ob)=={'source','scene','site','use_id','role','asset_key'}:yield ob,loc
            for n,v in ob.items():
                if isinstance(v,(list,dict)):yield from walk(v,loc+[n])
        elif type(ob)==list:
            for n,v in enumerate(ob):
                if isinstance(v,(list,dict)):yield from walk(v,loc+[n])
    scenes={q['scene']for q in pending.values() if q['source']=='OTR'}
    lookup=[]
    for s in scenes:
        for f in D.glob('presentation-otr-*/'+s+'.json'):lookup.append(f)
    for f in D.glob('presentation-otr-*.json'):
        if 'audio' not in f.name:lookup.append(f)
    for p in sorted(set(lookup)):
        for q,loc in walk(load(p),[]):
            if q.get('source')=='OTR' and q.get('scene') in scenes:
                hit(q,p,loc)
    script=B/'formal/ot_picture_calls.gd'
    materials[script.relative_to(root).as_posix()]=sha(script)
    assert sum(active.values())+len(pending)==sum(map(len,refs.values()))
    write(II/'additional-sites.json',dict(pins=materials,links=hits,counts=active,unpaired=list(pending.values())))
    print('unpaired',len(pending),Counter(v['scene'] for v in pending.values()),'links',len(hits),dict(active))
    print(sha(II/'additional-sites.json'))
if __name__=='__main__':collect()
