"""Read the packaged revision and prove dispatch membership by exact key."""
import re,sys,json
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build as b

def audit(emit):
    b.build(False)
    dest=b.HERE/'r01'
    release=b.OUT.parent/'release/rev01'
    packed=(release/'Wingless.pck').read_bytes()
    receipt=b.load(release/'delta.json')
    assert receipt['manifest']==b.sha((dest/'manifest.json').read_bytes())
    assert receipt['integration_delta']==b.sha((dest/'delta.json').read_bytes())
    assert receipt['base']==b.PIN and receipt['pck']==b.sha(packed)
    actual=b.parse(packed)
    assert actual.keys()==b.F.keys()
    assert {p:v for p,v in actual.items()if v!=b.F[p]}==b.candidate()
    links=json.loads(actual[b.L])
    code=actual[b.C]
    assert re.search(rb'(?m)^const LINKS := "([a-f0-9]+)"$',code)[1].decode()==b.sha(actual[b.L])
    uses=set(x.decode()for x in re.findall(rb'([0-9]+):true',code))
    cues=json.loads(re.search(rb'(?m)^const PRELUDE := (.*)$',code)[1])
    assert uses==links['story'].keys() and cues=={k:v['request']['asset_key'] for k,v in links['prelude'].items()}
    for section in ('gallery','gallery_scope','story','prelude'):
        withdrawn=set(str(k)for k in b.removals['gallery' if section=='gallery_scope' else section])
        assert b.links[section].keys()-links[section].keys()==withdrawn
        assert all(v==b.links[section][k]for k,v in links[section].items())
    cards={e['id'] for k in b.fields for e in links[k].values()}
    assert not cards&b.cards
    assert len(b.slots)==len({b.pics[s]['image']['sha256']for s in b.slots})==19
    assert all(b.allages[s]==b.titles[s] for s in b.slots)
    assert {s for s,r in b.pics.items() if s not in b.slots and r['label'] in {b.pics[j]['label'] for j in b.slots}}=={728}
    assets={req['asset_key']for s,req in b.calls.values()}
    assert not assets&{r['request']['asset_key'] for k in ('story','prelude')for r in links[k].values()}
    def image(entry):
        return entry['image']['sha256'] if 'image'in entry else entry['sha']
    target={image(b.links[k][str(v)])for k in b.fields for v in b.removals[k]}
    assert not target&{image(e)for k in b.fields for e in links[k].values()}
    assert not target&{r['image']['sha256']for i,r in b.pics.items()if i not in b.slots}
    script=actual['formal/gallery_recall.gd'].decode()
    refs=re.findall(r'(?m)^\s*"[^"]+": \["([^"]+)", (\d+), (\d+), "([0-9a-f]{64})"\]',script)
    assert len(refs)==136
    assert not {v[0].upper() for v in refs}&{b.pics[s]['label'] for s in b.slots}
    assert not {int(v[2]) for v in refs}&set(b.removals['story'])
    assert not {v[3] for v in refs}&target
    assert all(r['image']['sha256']not in target for r in b.catalog['recalls'])
    rows=[['标题','图号','标签','入口','调用','原状态','现状态','来源','场景','原图文件或调用标识','动作卡','原图或演出图 SHA-256']]
    for group in b.names:
        for s in b.slots:
            if b.titles[s]!=group:continue
            r=b.pics[s]
            label=[group,s,r['label']]
            old=b.links['gallery'][r['id']]
            rows.append(label+['鉴赏',r['id'],old['mode'],'静态',','.join(r['sources']),'',r['image']['file'],old['id'],image(old)])
            for (k,key),(j,req)in sorted(b.calls.items()):
                if j!=s:continue
                assert str(key) not in links[k]
                prior=b.links[k].get(str(key),{})
                rows.append(label+['剧情' if k=='story' else '前奏诗',key,prior.get('mode','原已静态'),'静态',req['source'],req['scene'],req['asset_key'],prior.get('id',''),prior.get('sha','')])
    assert len(rows)==60
    report=b.tsv(rows)
    summary=dict(pck=receipt['pck'],base=b.PIN,manifest=receipt['manifest'],delta=receipt['integration_delta'],
        members=len(actual),same=sum(actual[n]==b.F[n]for n in b.F),changed=sorted(b.candidate()),
        gallery_all=len(b.pics),ordinary=len(b.allages),recalls=len(b.catalog['recalls']),recall_projections=len(refs),
        gallery_before=225,gallery_after=206,groups_after=117,story_after=356,prelude_after=cues,
        removed={k:Counter(r['mode']for r in v)for k,v in b.drop.items()},
        calls=len(b.calls),already_static=len(b.inactive),distinct_assets=len(assets),
        kept_same_name=dict(slot=728,title=b.titles[728],picture=b.pics[728]['id'],card=links['gallery'][b.pics[728]['id']]['id']),
        table=b.sha(report))
    b.save(dest/'十组差分与同源调用.tsv',report,emit)
    b.save(dest/'实包回读.json',b.pack(summary),emit)
    print(summary)
if __name__=='__main__':audit('--emit' in sys.argv)
