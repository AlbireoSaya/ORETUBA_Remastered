"""Trace every native eye crop back to the matching measurement and client-area pixels."""
from measure import *
from collections import Counter
from PIL import Image
import hashlib
def panel(tag):
    root=U/tag
    meta=read(root/'probe.json')
    assert meta['window']==[1080,810]
    item=meta['details']['panelblink']
    assert item['ok'] and not item['failures']
    assert item['marks']==sha(root/'panel.jsonl') and item['rgb']==sha(root/'eyes.rgb')
    counts=Counter()
    retained={}
    grouped={}
    with (root/'eyes.rgb').open('rb') as f:
        for i,r in enumerate(lines(root/'panel.jsonl')):
            v=r['eyes']; k=r['id']; b=r['branch']
            assert r['line']==i+1 and r['ready'] and r['ok'] and v['ok'] and v['offset']==f.tell()
            x,y,w,h=v['roi']
            assert (w,h)==(v['w'],v['h']) and v['bytes']==w*h*3
            pixels=f.read(v['bytes'])
            assert len(pixels)==v['bytes'] and hashlib.sha256(pixels).hexdigest()==r['eye_sha256']
            counts[b]+=1
            grouped.setdefault(k,{}).setdefault(b,[]).append(r['tick120'])
            if (b=='natural' and r['tick120']==104) or b=='paused_b':
                png=root/f"panel-{k.split(':')[1]}-{b}.png"
                with Image.open(png)as im:
                    assert im.size==(1080,810)
                    assert im.crop((x,y,x+w,y+h)).convert('RGB').tobytes()==pixels
                retained[png.name]=sha(png)
        assert not f.read(1)
    assert len(retained)==16 and len(grouped)==8 and sum(counts.values())==1248
    assert all(vals['natural']==list(range(92,151)) for vals in grouped.values())
    assert counts==item['branches']
    return dict(tag=tag,ticks=1248,actors=list(grouped),marks=item['marks'],rgb=item['rgb'],branches=dict(counts),screens=retained)
def stage(tag):
    root=U/tag
    meta=read(root/'probe.json')
    assert meta['window']==[1440,1080]
    item=meta['details']['stageblink']
    assert item['ok'] and not item['failures']
    assert item['sha256']==sha(root/'stageblink.jsonl')
    frames={}
    counts=Counter()
    for r in lines(root/'stageblink.jsonl'):
        name=r['file']
        assert name not in frames and Path(name).name==name and name.endswith('.png')
        assert sha(root/name)==r['sha256'],name
        frames[name]=r['sha256']
        counts[r['mode']]+=1
    assert len(frames)==item['total']==1501 and set(frames)=={p.name for p in root.glob('*.png')}
    return dict(tag=tag,ticks=1501,marks=item['sha256'],modes=dict(counts),images=frames)
if __name__=='__main__':
    for tag in sys.argv[1:]:
        func=panel if tag.startswith('panelblink') else stage
        persist(tag+'-views',func(tag))

