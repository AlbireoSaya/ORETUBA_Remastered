"""Build the fixed pre-treatment register. No live rendering or authored images."""
import argparse
import csv
import hashlib
import struct
import sys
from collections import Counter,defaultdict
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b

PRIOR={
    b.PRE/'coverage/r04-逐项范围.tsv':'7a8af406992a37f03a75e90ff454a99e65ca9104a85f1db564b22dd1cbe05e8d',
    b.OLD/'reviews/r02-逐图独审.tsv':'4a2ac0f6f42231ac444f531afa105373880369006ece9204bf6e6b690d0ecfc4',
    b.OLD/'reviews/r03-逐图独审.tsv':'4a057026432ab6aa4db975c009f5bdefab3ef2e46dd0bb7fbf791185d57d8b5a',
    b.OLD/'reviews/r04-逐图独审.tsv':'026e49c2ff684287b0a3f79587487799b155b351c25e55a18e264cdbff122e92'}
GUIDES={'发尖形状','刘海与睫毛交界','软睑的发丝轮廓'}
G={r['slot']:r for r in b.grows}
S={r['use_id']:r for r in b.srows}
USES=defaultdict(list)
for use,row in sorted(S.items()):
    USES[row['slot']].append(use)
ALL=G.keys() | USES.keys()
EXTRA=b.plot_flags-b.flagged
BEFORE={r['slot'] for r in b.prior['gallery']}
DETAIL=set()
SKIN=set()


def text(rows):
    return ' '.join(map(str,rows))


def tsv(path):
    with path.open(encoding='utf-8-sig') as fp:
        return list(csv.DictReader(fp,delimiter='\t'))


def config(uid):
    s=b.story[str(uid)]
    return (s['id'],s['sha'],tuple(s['rect']),tuple(s['size']))


def profile(uid):
    entry = b.story[str(uid)]
    return entry['id']+' @ '+text(entry['rect'])+' / '+'x'.join(map(str,entry['size']))


def group(slot):
    if slot in DETAIL:
        return '108 发尖与刘海 64'
    if slot in SKIN:
        return '108 其余 44'
    if slot in BEFORE:
        return '上轮已修 56'
    if slot in EXTRA:
        return '剧情另 8'
    return '鉴赏另核 25' if slot in G else '剧情另核 4'


INITIAL={}
REMARKS={}
for path,digest in PRIOR.items():
    assert b.sha(path.read_bytes())==digest
    for row in tsv(path):
        slot=int(row['槽位'])
        assert (row['鉴赏标题'],row['原标签'])==(b.mapping[slot]['title'],b.mapping[slot]['row']['label'])
        if '旧表范围' in row:
            assert row['鉴赏ID']==b.mapping[slot]['row']['id']
            INITIAL[slot]=row
            if slot in b.flagged - BEFORE:
                (DETAIL if row['07主要检查项'] in GUIDES else SKIN).add(slot)
        else:
            REMARKS[slot]=(path.stem.split('-')[0],row)
assert INITIAL.keys()==b.flagged|EXTRA|b.named and len(INITIAL)==181
assert REMARKS.keys()==set(map(int,b.prior['owners']))
assert all(row['本次改动结论']=='通过' for _,row in REMARKS.values())
assert len(ALL)==199 and len(DETAIL)==64 and len(SKIN)==44 and len(BEFORE)==56
assert DETAIL|SKIN|BEFORE==b.flagged and len(G.keys()-b.flagged)==25
assert (ALL-G.keys())-EXTRA=={674,729,735,984}
assert G.keys()&EXTRA=={998,1000}
assert len(set(map(config,S)))==197 and len(USES)==194


def media_check(path, digest, size, cache):
    if path in cache:
        assert cache[path]==(digest,size)
        return
    with path.open('rb') as source:
        header=source.read(24)
        assert header[:8]==b'\x89PNG\r\n\x1a\n' and list(struct.unpack('>II',header[16:24]))==size
        source.seek(0)
        assert hashlib.file_digest(source,'sha256').hexdigest()==digest, path
    cache[path]=(digest,size)


def run(emit):
    b.inventory(False)
    media={}
    gtab=[['槽位','鉴赏标题','原标签','点名','模式','眨眼眼数','卡','裁幅','材质路径','原图摘要','尺寸','鉴赏ID']]
    stab=[['调用','槽位','鉴赏标题','原标签','模式','眨眼眼数','卡','裁幅','材质路径','原图摘要','尺寸','与鉴赏同卡',
           '与鉴赏同裁幅','与鉴赏同原图','来源','场次','位置','同配置调用']]
    summary=[['槽位','鉴赏标题','原标签','范围','点名','另25鉴赏复核','剧情另8','鉴赏模式','07主项',
              '07鉴赏观察','07剧情代表观察','上轮画面核对版','上轮鉴赏观察','上轮剧情观察','鉴赏材质路径',
              '剧情眨眼调用','剧情卡及裁幅数','鉴赏ID']]
    by_slot={use:slot for slot,links in b.uses_by_slot.items() for use,_ in links}
    assert len(by_slot)==len(b.story)==511
    for slot,m in sorted(b.mapping.items()):
        item=m['row']
        id=item['id']
        image=item['image']
        g=b.gallery.get(id,{})
        media_check(b.DATA/image['file'],image['sha256'],image['size'],media)
        n=G.get(slot,{})
        gtab.append([slot,m['title'],item['label'],int(slot in b.named),b.modes[slot],n.get('eyes',0),
                     g.get('id',''),text(g.get('rect',[])),text(n.get('programs',[])),image['sha256'],text(image['size']),id])
        if slot in ALL:
            review=b.review[slot]
            rev,latest=REMARKS.get(slot,('',{}))
            summary.append([slot,m['title'],item['label'],group(slot),int(slot in b.named),
                            int(slot in G.keys()-b.flagged),int(slot in EXTRA),b.modes[slot],
                            INITIAL.get(slot,{}).get('07主要检查项',''),review['07图库实拍观察'],
                            review['07剧情实拍观察'],rev,latest.get('鉴赏观察',''),latest.get('剧情观察',''),
                            text(n.get('programs',[])),text(USES.get(slot,[])),len(set(map(config,USES.get(slot,[])))),id])
    combined=defaultdict(list)
    for uid in sorted(map(int,b.story)):
        entry=b.story[str(uid)]
        combined[entry['mode'],config(uid)].append(uid)
    for uid,slot in sorted(by_slot.items()):
        entry=b.story[str(uid)]
        request=entry['request']
        m=b.mapping[slot]
        g=b.gallery[m['row']['id']]
        h=entry['sha']
        root='media' if uid==82595 else 'image-library/objects'
        media_check(b.DATA/root/h[:2]/(h+'.png'),h,entry['size'],media)
        row=S.get(uid,{})
        stab.append([uid,slot,m['title'],m['row']['label'],entry['mode'],row.get('eyes',0),entry['id'],
                     text(entry['rect']),text(row.get('programs',[])),h,text(entry['size']),
                     int(g['id']==entry['id']),int(g['rect']==entry['rect']),int(g['image']['sha256']==h),
                     request['source'],request['scene'],request['site'],text(combined[entry['mode'],config(uid)])])
    assert (len(gtab),len(stab),len(summary))==(434,512,200)
    tables={'基线-鉴赏433.tsv':b.tsv(gtab),'基线-剧情511.tsv':b.tsv(stab),'基线-眼动199.tsv':b.tsv(summary)}
    results=dict(pack=b.PIN,input=b.sha((b.HERE/'baseline.json').read_bytes()),
                 tables={key:b.sha(blob) for key,blob in tables.items()},media_paths=len(media),
                 media_images=len({v[0] for v in media.values()}),gallery_slots=len(G),story_uses=len(S),
                 gallery_eyes=sum(r['eyes'] for r in b.grows),
                 story_distinct_eyes=sum({config(uid):r['eyes'] for uid,r in S.items()}.values()),
                 story_groups=len(set(map(config,S))),
                 groups={'detail':sorted(DETAIL),'skin':sorted(SKIN),'previous':sorted(BEFORE),
                         'extra_plot':sorted(EXTRA),'extra_gallery':sorted(G.keys()-b.flagged),
                         'extra_plot_only':sorted(ALL-G.keys()-EXTRA),'named':sorted(b.named)})
    for name,blob in tables.items():
        b.save(b.HERE/'coverage'/name,blob,emit)
    b.save(b.HERE/'coverage/基线.json',b.pack(results),emit)
    print('baselines',b.sha(b.pack(results)),'media paths',len(media),'distinct images',results['media_images'])
    print('partitions',Counter(group(s) for s in ALL))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--emit',action='store_true')
    run(**vars(ap.parse_args()))
