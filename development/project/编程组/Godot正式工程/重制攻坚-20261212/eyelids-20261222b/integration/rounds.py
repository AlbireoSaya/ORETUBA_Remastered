"""Check each round against the preceding usable fixed-pose capture of the very same view."""
import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import assemble as a
import checkpoints as c
import inventory as inv


def new_work(kind,delta,version,prior):
    shots,_=c.candidate_shots(kind,version)
    groups=defaultdict(list)
    for row in delta['incremental'][kind]:
        key=c.key_of(kind,row)
        groups[c.equiv(kind,key)].append((row,key))
    eyes=affected=0
    same=[]
    slots=set()
    for k,rows in groups.items():
        row,key=rows[0]
        sample=c.compare(kind,key,prior[k],shots[k])
        assert sample['version']==version and sample['same_boxes']
        assert bool(sample['changed_eyes'])==bool(sample['changed'])
        slots.add(row['slot'])
        if not sample['changed']:
            same.append(str(row['slot'])+('/'+sample['actual'] if kind=='story' else ''))
        eyes+=row['eyes']
        affected+=len(sample['changed_eyes'])
    prior.update(shots)
    return [len(groups),eyes,len(groups)-len(same),affected,inv.text(same)],slots


def run(version,emit=False):
    prior={}
    for kind in ('gallery','story'):
        required={c.equiv(kind,key) for key in c.PREV.RECORDS[kind]}
        prior[kind]=c.base_shots(kind,required)[0].copy()
    table=[['合版','上一版','肤色','发丝','增量槽位','增量剧情调用',
            '鉴赏取样','鉴赏眼框','相对上一版有变图','相对上一版有变眼框','鉴赏相同槽位',
            '剧情取样','剧情眼框','相对上一版有变配置','相对上一版有变剧情眼框','剧情相同槽位和样本',
            '累计槽位','相对基线图谱变动像素','合版清单SHA256','合版差量SHA256','封包回执SHA256','主包SHA256',
            '定相核对SHA256','包内核对SHA256']]
    for rev,delta,receipt,pack in reversed(c.chain(version)):
        manifest,readback=a.read(rev,validate_payload=False)
        assert readback==delta
        inputs={src.split('/')[0]:src.split('/')[1] for src in manifest['sources'] if src.endswith('edits.json')}
        mh=c.digest(b.HERE/rev/'manifest.json')
        fs=c.QROOT/(rev+'-定相变化.json')
        ps=c.QROOT/(rev+'-包内核对.json')
        frames,contents=b.load(fs),b.load(ps)
        for proof in (frames,contents):
            assert proof['version']==rev and proof['manifest']==mh and proof['pack']==pack
        assert frames['release_delta']==contents['receipt']==receipt
        assert frames['table_sha256']==c.digest(fs.with_suffix('.tsv'))
        g,gs=new_work('gallery',delta,rev,prior['gallery'])
        s,ss=new_work('story',delta,rev,prior['story'])
        assert gs|ss==set(delta['incremental']['slots'])
        table.append([rev,delta['previous'],inputs.get('skin',''),inputs.get('detail',''),len(gs|ss),
                      len(delta['incremental']['story']),*g,*s,len(delta['slots']),contents['changed_pixels'],
                      mh,manifest['delta_sha256'],receipt,pack,c.digest(fs),c.digest(ps)])
        assert len(table[-1])==len(table[0])
    blob=b.tsv(table)
    b.save(c.QROOT/(version+'-逐批核对.tsv'),blob,emit)
    print(version,len(table)-1,'packages, same views in adjacent cuts',[(r[0],r[10],r[15]) for r in table[1:] if r[10] or r[15]],b.sha(blob))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('version',type=a.release)
    parser.add_argument('--emit',action='store_true')
    run(**vars(parser.parse_args()))
