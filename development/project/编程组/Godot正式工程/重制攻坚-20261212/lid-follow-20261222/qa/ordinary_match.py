"""Qualify the no-eye gallery companion cases against another frozen candidate."""
import sys,argparse,re,json,csv,hashlib
from pathlib import Path
Q=Path(__file__).resolve().parent
sys.path.insert(0,str(Q))
import ordinary_index as audit
from ordinary import o,r,W,T,PACK,checked,digest,read,need,MAPPING,POOL,candidate
checked(Q/'ordinary_index.py','10e313da624fdd64f89d7f1bcebb58af8d0f16c986495a68270e08826542302d')
def load(name):
    meta=candidate(name)
    delta=read(checked(T/'release'/name/'delta.json',meta['delta']))
    signatures=read(checked(Q.parent/'integration'/('r'+name[-2:])/'delta.json',delta['integration_delta']))['signatures']
    archive=r.release.pk.parse(checked(T/'release'/name/PACK,meta['pack']).read_bytes())
    links,cards=r.release.load_card_data(archive)
    return meta,signatures,archive,links,cards
def inspect(target):
    need(re.fullmatch('[0-9]{2}',target) and target>='52','target')
    audit.main(argparse.Namespace(case='ordinary52'))
    tab=checked(W/'ordinary52.tsv','51f601d5e89b40521aeabfb1f84151ed5088ce7ca1a3e2be499a8bec56d33306')
    baseline,sig,a,old,prior=load('rev52')
    meta,new,b,links,cards=load('rev'+target)
    def strip(raw):
        # Only the exact shader hashes in the source gate are allowed to differ.
        pins={hashlib.sha256(v).hexdigest():k for k,v in raw.items() if k.startswith('motion/events/') and k.endswith('.gdshader')}
        return re.sub(rb'"([0-9a-f]{64})"',lambda m:pins[m[1].decode()].encode() if m[1].decode() in pins else m[0],raw['motion/events/surface.gd'])
    need(a['motion/events.gd']==b['motion/events.gd'] and strip(a)==strip(b),'service or surface changed')
    rows=[]
    for row in csv.DictReader(tab.read_text('utf-8-sig').splitlines(),delimiter='\t'):
        slot=int(row['槽位']);m=MAPPING[slot];uid=m['row']['id']
        need(slot!=994 and row['原标签']==m['row']['label'] and row['鉴赏标题']==m['title'],'index')
        proof=dict(slot=slot,case=row['批次'],capture=row['回执摘要'])
        if slot==981:
            need(uid not in links['gallery'] and all(pos not in links['story'] for pos in ('81463','81508')),'still')
            rows.append(proof|dict(scope='same withdrawal'))
            continue
        item=POOL[slot]
        need(item['mode']=='breath' and old['gallery'][uid]==links['gallery'][uid] and links['gallery'][uid]['mode']=='breath','entry')
        card=links['gallery'][uid]['id']
        need(prior[card]==cards[card] and card==item['card'],'card')
        for field,file in [('paired','lids.bin'),('iris_patch','iris.bin'),('lf_guide','folds.bin')]:
            if field not in cards[card]:continue
            z=cards[card][field]
            for archive in (a,b):
                blob=archive['motion/events/'+file][z['offset']:z['offset']+z['bytes']]
                need(hashlib.sha256(blob).hexdigest()==z['digest'],'binary range')
        changed=[]
        for k in item['programs']:
            path='motion/events/'+k+'.gdshader'
            if a[path]!=b[path]:changed.append(k)
        if changed:
            need(slot==729 and changed==['paper'] and new[str(slot)]==sig[str(slot)],'program needs a new comparison '+str(slot))
        rows.append(proof|dict(card=card,programs=item['programs'],scope='same slot signature, other paper code differs' if changed else 'same shader and card'))
    need(len(rows)==58 and len({n['slot'] for n in rows})==58,'inventory')
    result=dict(candidate=meta,reference=baseline,table=digest(tab),review=rows,proof=digest(Q/'ordinary_match.py'))
    dest=W/('ordinary-match'+target+'.json')
    if dest.exists():need(read(dest)==result,'index already exists')
    else:o.emit(dest,result)
    print(dest,digest(dest),'shared-program exceptions',[n['slot'] for n in rows if 'other' in n['scope']])
if __name__=='__main__':
    p=argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument('target')
    inspect(p.parse_args().target)
