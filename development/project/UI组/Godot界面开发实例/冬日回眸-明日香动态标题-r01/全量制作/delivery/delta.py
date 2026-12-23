"""Prove exactly which previously rendered rows read any modified lookup key."""
from compose import *
from seat import guard

OLD=['scan01','scan02','scan03','scan04']
SLOT='motion/actors/slot.gd'
CONFIG='motion/portraits/index.json'
EYES='motion/faces/lids.json'
FIVE={'BACK':{'portrait:extra_asu_035_v334'},'CHIN':{'portrait:extra_asu_006_v499',
      'portrait:extra_asu_037_v319','portrait:extra_asu_037_v332','portrait:extra_asu_037'}}

def saved(pin,key):
    path=T/'segments'/(pin+Path(key).suffix)
    assert physical(path) and sha(path)==pin
    return path
def constants(path):
    text=path.read_text('utf8')
    found={}
    for name in FIVE:
        reg=r'(?m)^const '+name+r' := (\[[^\n]+\])$'
        hits=re.findall(reg,text)
        assert len(hits)==1
        values=json.loads(hits[0])
        assert len(values)==len(set(values))
        found[name]=set(values)
        text=re.sub(reg,'const '+name+' := []',text)
    return text,found
def changes(prior,now):
    different={k for k in prior.keys()|now.keys() if prior.get(k)!=now.get(k)}
    controls={}
    for key in sorted(different):
        if key.startswith('motion/cg/') or key in ('motion/asset_map.json','motion/catalog/index.json'):continue
        assert key in [SLOT,EYES,CONFIG],key
        before=saved(prior[key],key)
        current=PROJ/key
        if key==SLOT:
            text,a=constants(before)
            other,b=constants(current)
            assert text==other and all(a[k]|FIVE[k]==b[k] and not a[k]&FIVE[k] for k in a)
            delta=set().union(*FIVE.values())
        else:
            a,b=read(before),read(current)
            if key==CONFIG:
                aa={q['id']:q for q in a.pop('portraits')}
                bb={q['id']:q for q in b.pop('portraits')}
                assert a==b and aa.keys()==bb.keys()
                a,b=aa,bb
            delta={k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}
            assert len(delta)<=64,(key,len(delta))
            if key==CONFIG:
                assert all(k in ['portrait:men01a','portrait:men02a'] or 'hiy' in k for k in delta),delta
                assert all({n:v for n,v in a[k].items() if n!='facial'}=={n:v for n,v in b[k].items() if n!='facial'} for k in delta)
            else:assert all('hiy' in k for k in delta),delta
        controls[key]={'before':prior[key],'after':now[key],'ids':sorted(delta)}
    return controls
def needed(tags=OLD):
    now=guard.source()
    rows=read(PROJ/'motion/catalog/index.json')['portraits']
    profile=hashlib.sha256(obj(rows)).hexdigest()
    report={}
    overwrite=set()
    covered=set()
    for tag in tags:
        src=read(T/tag/'result.json')['after']
        index=read(T/tag/'portrait-lock.json')
        assert index['rows']==profile
        changeset=changes(src,now)
        stubs={q['id'] for q in lines(T/tag/'screen.jsonl')}
        affected={k for rec in changeset.values() for k in rec['ids']}&stubs
        assert not covered&stubs
        covered.update(stubs)
        overwrite.update(affected)
        report[tag]=dict(changes=changeset,recheck=sorted(affected),unchanged=len(stubs-affected))
    assert covered=={q['id'] for q in rows}
    return dict(changes=report,ids=sorted(overwrite),retained=len(covered-overwrite),count=len(covered),rows=profile)

if __name__=='__main__':
    plan=needed()
    if len(sys.argv)>1:
        label=sys.argv[1]
        assert re.fullmatch('[a-z0-9_-]{2,24}',label)
        already=read(T/label/'recheck.json')['ids']
        assert set(already)==set().union(*FIVE.values()) and set(already)<=set(plan['ids'])
        assert not read(T/label/'probe.json')['errors']
        plan.update(ids=sorted(set(plan['ids'])-set(already)),earlier=label)
    print(dict(ids=plan['ids'],retained=plan['retained'],count=plan['count']))
    dump(T/'recheck.json',plan)

