"""Generate gallery and story-card witnesses for changed branches (one slot per original)."""
import sys, re, hashlib, math, json, argparse
from pathlib import Path
Q=Path(__file__).resolve().parent
D=Q.parents[1]
E=D/'eyelids-20261221'
N=Q.parent
ROOT=next(p for p in N.parents if (p/'Galgame.md').is_file())
T=ROOT/'临时/Wingless-Eyelids-20261222'
PIN='6cc77f14c59fbd5c115b66819298451e3e47af8699d70d7cee89e8d11b76d93f'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p,expected=None):
    assert p.resolve(strict=True)==p and p.is_relative_to(ROOT)
    if expected:assert sha(p)==expected,p
    return json.loads(p.read_bytes())
def eye_box(r,eye):
    x,y,w,h=r['rect'];tw,th=r['size'];vx,vy=eye.get('metric',[1,1]);u,v=eye['origin'];c=math.cos(eye['angle']);s=math.sin(eye['angle']);f=eye['factor']
    knots=eye.get('knots') or [eye['lo']+i*(eye['hi']-eye['lo'])/(len(eye['line'])-1)for i in range(len(eye['line']))]
    coord=[((u+(a*c-b*s)*f/vx-x)*tw/w,(v+(a*s+b*c)*f/vy-y)*th/h)for a,z in zip(knots,eye['line'])for b in z]
    xs,ys=zip(*coord);j=max(0,int(min(xs)-6));k=max(0,int(min(ys)-6))
    return [j,k,math.ceil(max(xs)+6)-j,math.ceil(max(ys)+6)-k]
def build(label,kind,version,slots=None,full=False,first=None):
    assert re.fullmatch('[a-z][a-z0-9_-]{0,37}',label) and re.fullmatch('[0-9]{2}',version)
    rel=T/'release'/('blink'+version)
    root=N/'integration'/('r'+version)
    delivery=read(rel/'delta.json')
    manifest=read(root/'manifest.json',delivery['manifest'])
    assert delivery['base']==PIN==manifest['base'] and delivery['pck']==sha(rel/'Wingless.pck')
    diff=read(root/'delta.json',manifest['delta_sha256'])
    scope=diff if full else diff['incremental']
    selected=set(map(int,slots.split(','))) if slots else set(scope['slots'])
    assert selected and selected<=set(scope['slots'])
    all07=read(E/'qa/all07.json','4988f3470b3a4fb0c996e6266a2cef2299141f9b80a720b9ec1f479f28897e6b')
    assert all07['pck']==PIN and all07['cg_count']==278
    items=read(E/'integration/map.json','d56b620a297fdb25980a957f66ebe9ca20d092efcc745c9e1123550e1975d7c2')
    lookup={v['slot']:v['row']['id'] for v in items}
    old=E/'integration/r07'
    old_spec=read(old/'manifest.json',manifest['base_manifest'])
    def data(name):
        path='motion/events/'+name
        if path in manifest['files']:
            assert name in ('index.json','lids.json')
            return read(root/'project'/path,manifest['files'][path])
        return read(old/'project'/path,old_spec['files'][path])
    links=data('links.json')
    profiles=data('index.json')['items']|data('lids.json')
    order=sorted(selected,key=lambda x:(x!=first,x))
    spec=dict(pck=delivery['pck'],cg_count=278,cards={},eyes={},tags={},targets={},full=[])
    def admit(k):
        assert k in all07['tags']
        spec['cards'][k]=[links['gallery_scope'][k]['label'],links['gallery'][k]['image']['sha256']]
        if k in all07['cards']:assert spec['cards'][k]==all07['cards'][k]
        else:assert kind=='story' and links['gallery'][k]['mode']=='breath'
    if kind in ('gallery','natural'):
        for r in sorted((r for r in scope['gallery'] if r['slot'] in selected),key=lambda x:order.index(x['slot'])):
            k=lookup[r['slot']]
            assert k==r['picture_id'] and r['eyes']==len(all07['eyes'][k]) and r['card']==links['gallery'][k]['id']
            admit(k)
            spec['eyes'][k]=all07['eyes'][k]
            spec['tags'][k]=all07['tags'][k]
    else:
        census=D/'cg-breath-20261220/census/events.jsonl'
        assert sha(census)=='8d23200cbdbf8bad36d00faff559414408de6c357a3e6875b8b5c29c541bea97'
        allowed={r['id']:r for r in map(json.loads,census.read_bytes().splitlines()) if r['grade']=='general' and r['gate']=='all_ages' and not r['positive_h_label']}
        records={};seen={};requested=set()
        queue=sorted((r for r in scope['story'] if r['slot'] in selected),key=lambda x:(x['use_id']==84598,order.index(x['slot']),x['use_id']))
        for r in queue:
            uid=str(r['use_id'])
            requested.add(uid)
            entry=links['story'][uid]
            k=lookup[r['slot']]
            assert entry['id']==r['card'] and entry['sha']==r['sha'] and entry['size']==r['size'] and entry['mode']=='motion'
            assert entry['request']['use_id']==int(uid)
            calls=[c for c in allowed[k]['calls'] if c['request']==entry['request']]
            assert len(calls)==1 and not calls[0]['rated_script'],uid
            digest=entry['sha']
            if uid=='82595':
                assert digest=='083e9d73a18c29a571b5670836c407d33221ac4a6d1955dc9038067b31886261' and entry['size']==[1934,1450]
                dest='media'
            else:
                assert calls[0]['part']==digest and calls[0]['raster']==entry['size'],uid
                dest='image-library/objects'
            image=ROOT/'成品/我们没有翅膀 重制版/formal_data'/dest/digest[:2]/(digest+'.png')
            assert image.resolve(strict=True)==image and sha(image)==digest
            identity=json.dumps({a:b for a,b in entry.items() if a!='request'},sort_keys=True)
            # 84591 and 84598 use the same art. Capture both for the cold custom / warm paper paths.
            if identity in seen and uid!='84598':
                records[seen[identity]]['aliases'].append(uid)
                continue
            seen[identity]=uid
            admit(k)
            profile=profiles[entry['id']]
            boxes=[eye_box(entry,eye) for p in profile['people'] for eye in p.get('eyes',[])]
            assert boxes and len(boxes)==r['eyes'],uid
            tag=all07['tags'][k]+'_'+uid
            spec['tags'][uid]=tag
            spec['eyes'][uid]=boxes
            records[uid]=dict(picture=k,entry=entry,boxes=boxes,aliases=[],tag=tag)
        assert requested==set(records)|{a for rec in records.values() for a in rec['aliases']}
        spec['story']=records
    assert spec['cards'] and len(spec['tags'])==len(set(spec['tags'].values()))
    dest=Q/(label+'.json')
    if dest.exists():assert read(dest)==spec and list(read(dest)['cards'])==list(spec['cards'])
    else:
        with dest.open('x',encoding='utf8') as f:json.dump(spec,f,ensure_ascii=False,indent=1)
    print(label,sha(dest),'pictures',len(spec['cards']),'renders',len(spec['tags']),'eyes',sum(map(len,spec['eyes'].values())))
if __name__=='__main__':
    if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode and ROOT.drive.upper()=='X:'):raise SystemExit('use python -B -I -X utf8 on X')
    p=argparse.ArgumentParser()
    p.add_argument('label')
    p.add_argument('kind',choices=['gallery','story','natural'])
    p.add_argument('version')
    p.add_argument('--full',action='store_true')
    p.add_argument('--slots')
    p.add_argument('--first',type=int)
    build(**vars(p.parse_args()))

