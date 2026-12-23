"""Check the treatment of each distinct gallery/plot configuration and joined RGBA tiles."""
import argparse
import json
import sys
from collections import Counter,defaultdict
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import assemble as a
import checkpoints as c
import inventory as inv

NAME={
    'gallery':'仅鉴赏眨眼','story':'仅剧情眨眼','card':'不同卡',
    'dual':'同卡且可用材质不同','source':'同卡不同原图','same':'同卡同原图',
}


def check_tiles(version,meta,delta):
    incoming={}
    for rel,sha in meta['sources'].items():
        path=(b.T if '/project/' in rel else b.HERE.parent)/rel
        assert c.digest(path)==sha
        if rel.endswith('/patch.json'):
            owner=rel.split('/')[0]
            bank=rel.removesuffix('patch.json')+'project/'+b.PREFIX+'iris.bin'
            assert bank in meta['sources']
            incoming[owner]=(b.load(path),(b.T/bank).read_bytes())
    target=b.WORK/version/'project'/b.PREFIX
    cards={}
    for index in ('index.json','lids.json'):
        data=json.loads((target/index).read_bytes() if (target/index).exists() else b.files[index])
        cards.update(data['items'] if index=='index.json' else data)
    result=(target/'iris.bin').read_bytes() if (target/'iris.bin').exists() else b.files['iris.bin']
    combined={}
    inputs=set().union(*(keys.keys() for keys,_ in incoming.values()))
    panels=delta.get('panels',{})
    assert inputs==panels.keys()
    for key,proof in panels.items():
        owners=proof['owners']
        if len(owners)<2:
            continue
        assert owners==['detail','skin']
        orig=b.atlas_slice(b.files['iris.bin'],b.cards[key]['iris_patch'])
        end=b.atlas_slice(result,cards[key]['iris_patch'])
        merged=set()
        pixels={}
        overlap=0
        for owner in owners:
            table,atlas=incoming[owner]
            item=b.atlas_slice(atlas,table[key])
            assert len(orig)==len(item)==len(end)
            edits={i-i%4 for i,(x,y) in enumerate(zip(orig,item,strict=True)) if x!=y}
            assert edits and all(item[i:i+4]==end[i:i+4] for i in edits)
            pixels[owner]=len(edits)
            overlap+=len(merged&edits)
            merged.update(edits)
        assert merged=={i-i%4 for i,(x,y) in enumerate(zip(orig,end,strict=True)) if x!=y}
        assert len(merged)==proof['pixels']
        combined[key]=dict(slot=proof['slot'],pixels=pixels,shared_identical=overlap,total=len(merged))
    return combined


def route(slot,uid):
    if uid is None:
        return 'gallery'
    if slot not in inv.G:
        assert b.modes[slot]=='breath'
        return 'story'
    row=inv.G[slot]
    item=b.gallery[row['picture_id']]
    src=b.story[str(uid)]
    if item['id']!=src['id']:
        return 'card'
    assert item['rect']==src['rect']
    if row['programs']!=inv.S[uid]['programs']:
        return 'dual'
    if item['image']['sha256']!=src['sha']:
        return 'source'
    assert item['image']['size']==src['size']
    return 'same'


def lookup(version,delta):
    groups=defaultdict(list)
    for uid in sorted(inv.S):
        group=(inv.S[uid]['slot'],inv.config(uid))
        groups[group].append(uid)
    assert len(groups)==197
    result=[]
    for (slot,config),uses in sorted(groups.items()):
        assert len({route(slot,u)for u in uses})==1
        result.append((slot,route(slot,uses[0]),uses))
    result.extend((s,'gallery',[]) for s in inv.G.keys()-inv.USES.keys())
    result.sort()
    assert len(result)==202 and {s for s,_,_ in result}==inv.ALL
    assert sorted(u for _,_,uses in result for u in uses)==sorted(inv.S)
    assert Counter(k for _,k,_ in result)=={'story':10,'card':12,'dual':9,'source':163,'same':3,'gallery':5}
    signature=delta['signatures']
    ranges=set()
    for row in b.grows+b.srows:
        code=any(str(row['slot']) in signature.get(name,{})for name in row['programs'])
        tile=row['card'] in signature.get('atlas',{})
        if code or tile:
            ranges.add(row.get('picture_id',row.get('use_id')))
    assert ranges=={row.get('picture_id',row.get('use_id'))for row in delta['gallery']+delta['story']}
    return result


def run(version,emit=False):
    meta,delta=a.read(version)
    combined=check_tiles(version,meta,delta)
    cases=lookup(version,delta)
    gallery=c.count('gallery',version,True)[0]
    story=c.count('story',version,True)[0]
    table=[['槽位','鉴赏标题','标签','两入口关系','眼部处理组','鉴赏卡','鉴赏裁幅','鉴赏尺寸','鉴赏可用材质',
            '鉴赏实拍材质','鉴赏依据','鉴赏相对blink05','剧情卡','剧情裁幅','剧情尺寸','剧情可用材质',
            '剧情实拍材质','剧情依据','剧情相对blink05','剧情实采编号','对应全部剧情调用','本轮鉴赏改图谱或材质','本轮剧情改图谱或材质']]
    scoped={k:Counter()for k in NAME}
    changed={k:Counter()for k in NAME}
    dual_slots={int(slot) for slot,owners in delta['owners'].items() if len(owners)>1}
    tested=set()
    for slot,key,uses in cases:
        row=inv.G.get(slot)
        title=b.mapping[slot]
        owners=delta['owners'].get(str(slot),[])
        info=[slot,title['title'],title['row']['label'],NAME[key],inv.text(owners)]
        effects=[]
        for kind,item in [('鉴赏',row),('剧情',inv.S[uses[0]] if uses else None)]:
            if not item:
                info.extend(['','','','','','','保持仅呼吸' if kind=='鉴赏' else '无剧情眨眼调用'])
                effects.append('')
                if kind=='剧情':
                    info.extend(['',''])
                continue
            if kind=='鉴赏':
                sample=gallery[item['picture_id']]
                spec=b.gallery[item['picture_id']]
                size=spec['image']['size']
            else:
                sample=story[str(uses[0])]
                spec=b.story[str(uses[0])]
                size=spec['size']
                assert all(story[str(u)]['scope']==sample['scope'] and c.status(story[str(u)])==c.status(sample) for u in uses)
            signature=delta['signatures']
            paths=[name for name in item['programs'] if str(slot) in signature.get(name,{})]
            if item['card'] in signature.get('atlas',{}):
                paths.append('图谱')
            assert bool(paths)==sample['scope']
            effects.append(inv.text(paths))
            if paths:
                assert 'job' in sample and sample['same_boxes']
                tested.add(slot)
            if kind=='剧情' or key=='gallery':
                scoped[key]['configs']+=int(bool(paths))
                changed[key]['configs']+=int(bool(sample.get('changed')))
            program=sample.get('program',sample['ref_program'])
            assert program in item['programs']
            label=sample.get('job',sample['ref_job'])
            info.extend([item['card'],inv.text(spec['rect']),inv.text(size),inv.text(item['programs']),program,label,c.status(sample)])
            if kind=='剧情':
                direct=sorted({story[str(u)].get('actual') or story[str(u)]['ref_key'] for u in uses})
                assert set(map(int,direct))<=set(uses)
                info.extend([inv.text(direct),inv.text(uses)])
        table.append(info+effects)
        assert len(table[-1])==len(table[0])
    assert tested==set(delta['slots']) and dual_slots<=tested
    data=b.tsv(table)
    output=dict(version=version,base=b.PIN,manifest=c.digest(b.HERE/version/'manifest.json'),
                pack=c.chain(version)[0][3],table=b.sha(data),checked_slots=len(tested),both_editors=sorted(dual_slots),
                shared_tile_content=combined,counts={NAME[k]:dict(configs=sum(group==k for _,group,_ in cases),
                 slots=sorted({s for s,group,_ in cases if group==k}),calls=sum(len(u)for _,group,u in cases if group==k),
                 sampled=scoped[k]['configs'],changed=changed[k]['configs'])for k in NAME})
    b.save(c.QROOT/(version+'-鉴赏剧情对照.tsv'),data,emit)
    b.save(c.QROOT/(version+'-鉴赏剧情对照.json'),b.pack(output),emit)
    print(version,len(cases),'rows',len(tested),'slots',len(dual_slots),'joint',len(combined),'shared tiles',b.sha(b.pack(output)))
    return output


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',type=a.release)
    parser.add_argument('--emit',action='store_true')
    run(**vars(parser.parse_args()))
