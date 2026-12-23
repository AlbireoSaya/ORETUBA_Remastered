"""Read the actual candidate PCK and compare it with installed rev12 in full."""
import sys,json,struct,re,math,argparse
from copy import deepcopy
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
import inventory as b
M=b.M
def blob_table(src,field,keys,cards,guides=None):
    ptr=0
    for k in sorted(keys,key=lambda k:cards[k][field]['offset']):
        q=cards[k][field]
        assert q['offset']==ptr and q['bytes']>0
        d=src[ptr:ptr+q['bytes']]
        assert len(d)==q['bytes'] and q['digest']==b.sha(d)
        if field=='lf_guide':
            assert set(q)=={'offset','bytes','digest'}
            assert len(d)==65*4*16*b.eyes(cards[k])
            nums=guides[k]
            assert len(nums)*4==len(d) and all(math.isfinite(x) for x in nums)
            assert d==struct.pack('<%df'%len(nums),*nums)
        else:
            ww,hh=q['region'][2:]
            assert ww*hh*4==len(d)
        ptr+=q['bytes']
    assert len(src)==ptr
def verify(version,emit):
    assert re.fullmatch(r'r\d\d',version)
    f=b.HERE/version
    signed=b.load(f/'manifest.json')
    delta=b.load(f/'delta.json')
    assert b.sha((f/'delta.json').read_bytes())==signed['delta_sha256']
    assert signed['base']==b.PIN==delta['base']
    assert signed['base_manifest']==b.MANIFEST
    assert signed['version']==version==delta['version']
    for k,digest in signed['sources'].items():
        path=(b.T if '/project/' in k else b.P)/k
        assert b.sha(path.read_bytes())==digest,(path,digest)
    root=b.OUT/version/'project'
    overlay={p.relative_to(root).as_posix():p.read_bytes() for p in root.rglob('*') if p.is_file()}
    assert {k:b.sha(v) for k,v in overlay.items()}==signed['files']
    allowed={'basic','paper','custom','live','aloft','soft_lids','paired'}
    accept={M+n for n in ('contract.gd','surface.gd','links.json','index.json','iris.bin','lids.json','lids.bin','folds.bin')}
    assert set(overlay)==accept|{M+k+'.gdshader' for k in allowed}
    path=b.T/'release'/('rev'+version[1:])/'Wingless.pck'
    raw=path.read_bytes()
    packet=b.parse(raw)
    assert packet==b.F|overlay
    changed={k for k,v in packet.items() if b.F.get(k)!=v}
    assert changed==set(overlay) and len(packet)==897 and packet.keys()-b.F.keys()=={M+'folds.bin'}
    for k,d in overlay.items():
        if not k.endswith('.bin'):
            assert not re.search(rb'(?i)(?:[ECX]:[\\/]|Wingless-(?:LidFollow|Gallery)|\buser://)',d),k
            if k.endswith('.json'):assert len(d)<1048576
    for name in allowed:
        k=M+name+'.gdshader'
        # The displaced silhouette and the 15 percent breathing path
        # are immutable. New work belongs to the eye layer only.
        for code in (b.F[k],packet[k]):
            assert code.count(b'void fragment() {')==1 and code.count(b'{')==code.count(b'}')
        shape=lambda data:re.findall(rb'(?s)void vertex\(\) \{.*?\n\}',data)
        assert shape(b.F[k])==shape(packet[k])
    for parent,kids in [('surface.gd',[(k+'.gdshader') for k in allowed-{'paper'}]+['plain.gdshader','rise.gdshader','stance.gdshader','live.bin','aloft.bin','rise.bin','stance.bin']),('contract.gd',['paper.gdshader','surface.gd','links.json','index.json','lids.json'])]:
        for kid in kids:assert b.sha(packet[M+kid]).encode() in packet[M+parent],(parent,kid)
    links=deepcopy(b.links)
    del links['gallery'][b.picture[981]]
    del links['gallery_scope'][b.picture[981]]
    for use in ('81463','81508'):del links['story'][use]
    assert json.loads(packet[M+'links.json'])==links and links['prelude']==b.links['prelude']
    assert set(re.findall(rb'(\d+):true',packet[M+'contract.gd']))=={k.encode() for k in links['story']}
    assert delta['static_slots']==[981] and delta['removed_uses']==[81463,81508]
    for kind in b.groups:assert delta[kind]==[x for x in b.records[kind] if x['slot']!=981]
    assert [len(links[k]) for k in b.groups]==[225,381,10]
    assert len({b.titles[r['slot']] for r in delta['gallery']})==127
    assert [sum(r['eyes']>0 for r in delta[k]) for k in b.groups]==[168,297,10]
    idx=json.loads(packet[M+'index.json'])
    lids=json.loads(packet[M+'lids.json'])
    assert idx.keys()==b.index.keys() and idx['schema']==b.index['schema']
    assert idx['items'].keys()==b.index['items'].keys() and lids.keys()==b.lids.keys()
    cards=idx['items']|lids
    assert b.verify_atlas(packet[M+'iris.bin'],cards)==192
    guides={}
    for group,v in delta['revisions'].items():
        path=(b.HERE if group=='paired' else b.P)/group/v/'guides.json'
        if path.exists():
            d=b.load(path)
            assert not guides.keys()&d.keys()
            guides.update(d)
    assert set(guides)==set(b.active)=={k for k,c in cards.items() if 'lf_guide' in c}
    blob_table(packet[M+'folds.bin'],'lf_guide',b.active,cards,guides)
    pairkeys={k for k,c in cards.items() if 'paired' in c}
    blob_table(packet[M+'lids.bin'],'paired',pairkeys,cards)
    rows=[['槽位','标题','标签','路径','眼数','卡标识','引导偏移','引导长度','引导摘要','眼区摘要','配对摘要']]
    changed_iris=[];changed_pair=[]
    for k,c in cards.items():
        restored=deepcopy(c)
        if k in b.active:
            s=b.active[k]
            q=restored.pop('lf_guide')
            rows.append([s,b.titles[s],b.labels[s],b.join(sorted({a['source'] for a in b.by_card[k] if a['eyes']})),b.eyes(c),k,q['offset'],q['bytes'],q['digest'],c.get('iris_patch',{}).get('digest',''),c.get('paired',{}).get('digest','')])
            for field,hit in [('iris_patch',changed_iris),('paired',changed_pair)]:
                if field not in restored:continue
                if restored[field]['digest']!=b.cards[k][field]['digest']:
                    hit.append(s)
                    restored[field]['digest']=b.cards[k][field]['digest']
        assert restored==b.cards[k],k
    assert set(changed_pair)<={b.active[k] for k in pairkeys} and set(changed_iris)<=b.g3|b.g2
    assert len(pairkeys)==24 and sum(b.eyes(cards[k]) for k in pairkeys)==47
    assert len(rows)-1==178 and sum(e[4] for e in rows[1:])==392
    meta=b.tsv(rows[:1]+sorted(rows[1:]))
    report=dict(version=version,base=b.PIN,pck=b.sha(raw),manifest=b.sha((f/'manifest.json').read_bytes()),members=len(packet),
                changed=len(overlay),added=[M+'folds.bin'],groups=127,gallery=225,story=381,prelude=10,eyes=392,
                active_slots=len(set(b.active.values())),active_cards=len(b.active),paired_cards=len(pairkeys),changed_iris=sorted(set(changed_iris)),
                changed_pair=sorted(set(changed_pair)),per_card=b.sha(meta),folds=b.sha(packet[M+'folds.bin']),bytes=len(packet[M+'folds.bin']))
    if emit:
        b.save(f/'核包逐卡.tsv',meta,True)
        b.save(f/'核包.json',b.pack(report),True)
    print(report)
if __name__=='__main__':
    verify(sys.argv[1],'--emit' in sys.argv)
