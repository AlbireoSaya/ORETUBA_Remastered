"""Bind first-draw custom vs warmed-up paper shots to the matching main samples."""
import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import assemble as a
import checkpoints as c
import inventory as inv


def identity(kind,key):
    if kind=='story':
        return inv.config(key)
    item=b.gallery[key]
    return item['id'],item['image']['sha256'],tuple(item['rect']),tuple(item['image']['size'])


def collect(version):
    versions=c.chain(version)
    delta=versions[0][1]
    by_pack={pack:(rev,digest) for rev,_,digest,pack in versions}
    seen={}
    for kind in ['gallery','story']:
        records,_=c.candidate_shots(kind,version)
        for row in delta[kind]:
            if len(row['programs'])!=2:
                continue
            key=c.key_of(kind,row)
            token=identity(kind,key)
            entry=seen.setdefault(token,dict(slot=row['slot'],kinds=set(),keys=set(),shots={}))
            entry['kinds'].add(kind)
            entry['keys'].add(key)
            for shot in records[c.equiv(kind,key)]:
                entry['shots'][shot[:4]]=shot[4]
    for prefix in ('cold','warm'):
        for path in sorted(c.QA.glob(prefix+'*/audit.json')):
            pack=b.load(path)['pack']
            if pack not in by_pack:
                continue
            rev,receipt=by_pack[pack]
            kind=b.load(path.parent/'run.json')['kind']
            assert kind in ('gallery','story')
            label=path.parent.name
            shots,_=c.new_session(label,kind,pack,receipt)
            for key,tag,shot in shots:
                token=identity(kind,key)
                if token not in seen:
                    continue
                entry=seen[token]
                # Never carry a supplemental shot across a later edit of its
                # shader path, tile, source hash, crop or registered size.
                if rev>=max(rec[0] for rec in entry['shots']):
                    entry['shots'][rev,label,key,tag]=shot
    return seen


def run(version,emit=False):
    targets=collect(version)
    matrix=[['槽位','卡','原图摘要','裁幅','尺寸','入口','相关鉴赏图或调用','实际取样批次','13整帧一致','各眼12格一致']]
    miss=[]
    for identity_,item in sorted(targets.items(),key=lambda v:v[1]['slot']):
        key,sha,rect,size=identity_
        records=item['shots']
        paths={c.PROGRAM(x) for x in records.values()}
        if paths!={'custom','paper'}:
            miss.append((item['slot'],key,sorted(paths)))
            continue
        first=next(iter(records.values()))
        for other in records.values():
            c.compatible(first,other)
            assert all(first[s]==other[s] for s in c.STEPS), (item['slot'], 'full frame')
            assert first['eyes']==other['eyes'],(item['slot'],'eye grids')
        labels=[f'{job}/{tag} ({c.PROGRAM(rec)})' for (rev,job,key_,tag),rec in sorted(records.items())]
        matrix.append([item['slot'],key,sha,inv.text(rect),inv.text(size),inv.text(sorted(item['kinds'])),
                       inv.text(sorted(item['keys'])),' / '.join(labels),'一致','一致'])
    print(version,'dual-material configurations',len(targets),'paired matches',len(matrix)-1,'pending',miss)
    if emit:
        assert not miss
        content=b.tsv(matrix)
        b.save(c.QROOT/(version+'-冷热材质.tsv'),content,True)
        print(b.sha(content))
    return targets,miss


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',type=a.release)
    parser.add_argument('--emit',action='store_true')
    run(**vars(parser.parse_args()))
