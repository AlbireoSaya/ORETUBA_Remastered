"""Read paired Godot receipts and compare the actual, unscaled eye crops."""
import csv
from collections import defaultdict
from functools import lru_cache
from io import BytesIO, StringIO
from pathlib import Path
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from atlas import ROOT, TEMP, PACK, CARDS, digest, read, write, frozen

QA = TEMP.parent / 'qa'
INT = ROOT.parent / 'integration'
COVER = INT / 'coverage'
REVIEW = ROOT.parent / 'reviews'
PHASES = ('open','p08','p17','p32','half','p68','p80','p89','p95','closed','r68','r17','return')


def tab(path):
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f, delimiter='\t'))


def save_table(path, rows):
    buf = StringIO(newline='')
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), delimiter='\t', lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    frozen(path, buf.getvalue().encode('utf-8-sig'))


@lru_cache(None)
def receipt(folder):
    complete = read(folder.parent/'complete.json')
    assert complete['exit'] == 0
    cert = digest((folder.parent/'complete.json').read_bytes())
    sha = complete['receipt']
    doc = read(folder/'result.json', sha['result.json'])
    return doc['samples'], sha, cert


def sheet(folder, tag, eye):
    samples, sha, cert = receipt(folder)
    entry = samples[tag]
    file = f'{tag}-eye{eye:02d}.png'
    raw = (folder/file).read_bytes()
    assert digest(raw) == sha[file], file
    x, y, w, h = entry['eyes'][eye-1]['box']
    with Image.open(BytesIO(raw)) as photo:
        assert photo.size == (w*4, h*3), file
        values = np.asarray(photo.convert('RGB'))
    frames = values.reshape(3,h,4,w,3).transpose(0,2,1,3,4).reshape(12,h,w,3)
    assert np.array_equal(frames[5], frames[10]) and np.array_equal(frames[2], frames[11]), file
    return frames, sha[file]


def paired_tip(entry, frames, delta):
    """Verify the tiny exposed eyelash against the actual closed-pose plate."""
    sys.path.insert(0,str(INT))
    import baseline
    d = CARDS[entry['name']]['paired']
    sys.path.insert(0,str(baseline.D/'ui-r40/release'))
    from pck40 import parse
    archive=(baseline.ARCHIVE/'Wingless.pck').read_bytes()
    assert digest(archive)==PACK
    raw=parse(archive)[baseline.PREFIX+'lids.bin'][d['offset']:d['offset']+d['bytes']]
    assert digest(raw)==d['digest']=='c0e2a1e85068ae73a87f0abad2c735cd11287b8db20a899d05c07fb277b18dce'
    dx,dy,w,h = d['region']
    donor = np.frombuffer(raw,np.uint8).reshape(h,w,4)
    x,y,ww,hh=entry['eyes'][1]['box']
    x0,y0,cw,ch,rw,rh=entry['geometry']
    j,i=np.where(np.max(delta,axis=0)>0)
    sx=(i+x+.5-x0)*rw/cw
    sy=(j+y+.5-y0)*rh/ch
    assert len(j)>0 and np.max(np.hypot((sx-646.)/2.45,(sy-265.03)/3.87))<1.29
    assert (ww,hh)==(191,150)
    for i,j in ((160,82),(159,84)):
        a=int((i+x+.5-x0)*rw/cw-.5)-dx
        b=int((j+y+.5-y0)*rh/ch-.5)-dy
        patch=donor[b:b+2,a:a+2]
        visible=patch[patch[:,:,3]>0,:3]
        assert np.all(visible==[96,82,89]) and len(visible)
        assert np.array_equal(frames[9,j,i], visible[0])


@lru_cache(None)
def measure(first, left, current, right):
    old, before, src = receipt(first)
    new, after, dst = receipt(current)
    a, b = old[left], new[right]
    assert a['open'] == a['return'] == b['open'] == b['return'], (left, right)
    assert a['name'] == b['name'] and a['source'] == b['source']
    assert len(a['eyes']) == len(b['eyes'])
    assert all(b[k] == b[v] for k,v in [('p17','r17'), ('p68','r68')])
    assert [s[0] for s in b['phases_expected']] == list(PHASES)
    eyes = []
    for i,(earlier,latest) in enumerate(zip(a['eyes'], b['eyes']), 1):
        assert earlier['box'] == latest['box']
        x, sha_a = sheet(first, left, i)
        y, sha_b = sheet(current, right, i)
        delta = np.max(np.abs(x.astype(np.int16)-y.astype(np.int16)), axis=3)
        peak = delta.max(axis=(1,2)).tolist()
        changes = (delta>0).sum(axis=(1,2)).tolist()
        assert not peak[0]
        assert [p!=q for p,q in zip(earlier['sha'],latest['sha'])] == [n>0 for n in changes]
        if b['shader'].endswith('/paired.gdshader'):
            if CARDS[b['name']]['iris_slot']==967 and i==2 and peak[9]:
                paired_tip(b,y,delta)
            else:
                assert peak[9] == 0, (right, i, peak)
        eyes.append(dict(eye=i, source_sha=sha_a, candidate_sha=sha_b, box=latest['box'],
                         peak=peak, pixels=changes))
    return dict(old=src, new=dst, before=before['result.json'], after=after['result.json'],
                open_and_return=a['open'], source=a['source'], card=a['name'], eyes=eyes)


def layers(ver):
    path = INT/ver
    mf = read(path/'manifest.json')
    assert mf['base'] == PACK
    delta = read(path/'delta.json', mf['delta_sha256'])
    edits, = [r for r in mf['sources'] if r.startswith('skin/') and r.endswith('/edits.json')]
    rel = edits.split('/')[1]
    assert digest((ROOT/rel/'edits.json').read_bytes()) == mf['sources'][edits]
    ours = {int(k) for k,v in delta['owners'].items() if 'skin' in v}
    meta = read(ROOT/rel/'measure.json')
    assert ours == ({v['slot'] for v in meta['changes'].values()} |
                    {n for blk in read(ROOT/rel/'edits.json') for n in blk['slots']})
    assert digest((TEMP/rel/'project/motion/events/iris.bin').read_bytes()) == meta['atlas']
    return rel, ours, delta


def assess(ver, emit=False):
    rel, ours, delta = layers(ver)
    targets = {int(v['槽位']):v for v in tab(COVER/'基线-眼动199.tsv')}
    main = {n for n,v in targets.items() if v['范围']=='108 其余 44'}
    extra = {int(v['槽位']):v for v in tab(REVIEW/'正式05-补查91.tsv')}
    baseline = {(int(v['slot']),v['uid']):v for v in tab(QA/'baseline.tsv')}
    assert len(main)==44 and len(extra)==91 and main <= ours
    current = {(int(v['槽位']),v['剧情调用']):v for v in tab(COVER/(ver+'-定相变化.tsv'))}
    total = main | extra.keys() | ours
    shots, index = {}, {}
    actual = defaultdict(list)
    for (n,uid), row in baseline.items():
        if n not in total:
            continue
        name = row['job']+'/'+row['tag']
        old = Path(row['folder'])
        switch = current.get((n,uid))
        if switch:
            job, tag = switch['本轮批次'],switch['本轮标签']
            assert row['card'] == switch['卡'] and row['source'] == switch['原图摘要']
            key = job+'/'+tag
            if n in ours:
                item = measure(old, row['tag'], QA/job/'lids', tag)
                assert item['before'] == row['result'] and item['old']==row['receipt']
                assert item['open_and_return']==switch['睁眼与完全回睁摘要']
                assert item['source']==row['source']
                assert key not in shots or shots[key]==item
                shots[key]=item
        else:
            key = row['family']+'/'+name
        index[str(n)+'/'+(uid or 'gallery')] = dict(before=row['family']+'/'+name, current=key)
        actual[n].append((uid,key))
    print('integrated',ver,'skin',rel,'slots',len(ours),'evidence',len(shots),
          'eye crops',sum(len(q['eyes']) for q in shots.values()))
    for n in sorted(ours):
        clip={key for uid,key in actual[n] if key in shots}
        if not any(any(max(e['peak']) for e in shots[k]['eyes']) for k in clip):
            print('No RGB change',n,sorted(clip))
    if emit:
        notes = {int(v['槽位']):v['定点依据与边界'] for v in tab(ROOT/'逐项依据.tsv')}
        assert set(notes)==total, (total-notes.keys(),notes.keys()-total)
        rows=[]
        for n in sorted(total):
            slot=targets[n]
            kind = ('主项44' if n in main else '补查91' if n in extra else '同因扩查')
            branches=delta['owners'].get(str(n),[])
            gallery=' '.join(key for uid,key in actual[n] if not uid)
            story=' '.join(sorted({key for uid,key in actual[n] if uid}))
            changed=[]
            for key in sorted({key for uid,key in actual[n] if key in shots}):
                indices=','.join(str(e['eye']) for e in shots[key]['eyes'] if max(e['peak']))
                changed.append(key+':'+(indices or '0'))
            rows.append({'槽位':n,'范围':kind,'鉴赏标题':slot['鉴赏标题'],'原标签':slot['原标签'],
                         '涉及执行目录':' '.join(branches) or '沿用','肤色单':rel if n in ours else '保留',
                         '定点依据与边界':notes[n],'鉴赏定相':gallery,'剧情定相':story,
                         '合版相对基线实变眼序':' '.join(changed)})
        dest=TEMP/rel/(ver+'-实拍量化.json')
        write(dest,dict(installed=PACK, integrated=ver, skin=rel, phases=PHASES[:12],
                        versions=read(INT/ver/'manifest.json')['sources'], shots=shots, index=index))
        save_table(ROOT/rel/(ver+'-逐项复核.tsv'),rows)
        print('table',len(rows),'evidence',digest(dest.read_bytes()))
    return shots,index


if __name__=='__main__':
    assert __debug__ and sys.dont_write_bytecode
    assess(sys.argv[1], '--emit' in sys.argv)
