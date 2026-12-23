"""Recheck the detail subset of the signed phase receipts after integration.

Run from the workspace root, e.g. python -B verify.py r04 r05.
No project execution or image generation. Empty outputs are never accepted.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path
from PIL import Image

HERE=Path(__file__).resolve().parent
OLD=HERE.parents[1]/'eyelids-20261221'
TMP=Path('临时/Wingless-Eyelids-20261222')
ART=Path('临时/Wingless-Eyelids-20261221/qa')
TABLE=OLD/'reviews/eyelids07-逐图.tsv'
H0={int(r['槽位']):r for r in csv.DictReader(TABLE.read_text('utf-8-sig').splitlines(),delimiter='\t')}


def js(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def art_ref(slot):
    r=H0[slot]
    return js(ART/r['图库采集']/'lids/result.json')['samples'][r['图库前缀']]


def signatures(d,row,program):
    sig=d['signatures']
    if 'atlas' not in sig:
        assert d['version']=='r01' and 'panels' not in d
    return sig[program][str(row['slot'])],sig.get('atlas',{}).get(row['card'])


def receipts(index):
    base=HERE.parent/f'integration/r{index:02}'
    receipt=TMP/f'release/blink{index:02}/delta.json'
    pack=js(receipt)
    assert pack['integration_delta']==digest(base/'delta.json')
    assert pack['manifest']==digest(base/'manifest.json')
    delta=js(base/'delta.json')
    for group in ('gallery','story','cold','cold188v','cold652v','cold653v','cold1079v'):
        tag=f'{group}{index:02}'
        folder=TMP/'qa'/tag
        if group.startswith('cold') and not (folder/'complete.json').exists():
            continue
        run=js(folder/'run.json')
        checks=js(folder/'complete.json')
        assert checks['exit']==0 and checks['run']==digest(folder/'run.json')
        assert run['pack']==pack['pck'] and run['delta']==digest(receipt)
        lids=folder/'lids'
        assert checks['receipt']['result.json']==digest(lids/'result.json')
        result=js(lids/'result.json')
        assert result['pin']==pack['pck'] and result['ok'] and result['all_ages']
        for key,o in result['samples'].items():
            yield tag,key,o,lids,checks['receipt'],delta,pack['pck']


def validate(sample,key,lids,proof):
    assert sample['open']==sample['return'] and sample['p17']==sample['r17'] and sample['p68']==sample['r68']
    assert sample['eyes'] and sample['motion_changes']
    for i,e in enumerate(sample['eyes'],1):
        sig=e['sha']
        assert e['changed'] and len(sig)==12 and sig[2]==sig[11] and sig[5]==sig[10]
        name=f'{key}-eye{i:02}.png'
        assert proof[name]==digest(lids/name)
        with Image.open(lids/name) as im:
            assert im.size==(4*e['box'][2],3*e['box'][3])


def points(lids,key,eye,x,y):
    with Image.open(lids/f'{key}-eye{eye:02}.png') as image:
        w,h=image.width//4,image.height//3
        return [image.getpixel((x+i%4*w,y+i//4*h))[:3] for i in range(12)]


def run(version,detail):
    base=HERE.parent/'integration'/version
    final=js(base/'delta.json')
    manifest=js(base/'manifest.json')
    file=HERE/detail/'edits.json'
    assert manifest['sources'][f'detail/{detail}/edits.json']==digest(file)
    assert manifest['delta_sha256']==digest(base/'delta.json')
    slots={n for row in js(file) for n in row['slots']}
    gallery={r['picture_id']:r for r in final['gallery'] if r['slot'] in slots}
    story={r['use_id']:r for r in final['story'] if r['slot'] in slots}
    required={(r['card'],program) for r in story.values() for program in r['programs']}
    assert {r['slot'] for r in gallery.values()}==slots-{652}
    assert all(r['slot']!=652 for r in final['gallery'])
    b=art_ref(652)
    assert b['mode']=='breath' and b['changed'] and all(p['closure']==0. for frame in b['frames'] for p in frame['channels'])
    selected={}
    for n in range(int(version[1:]),0,-1):
        for tag,key,o,lids,checks,d,sha in receipts(n):
            gal=tag.startswith('gallery')
            row=gallery.get(o['id']) if gal else story.get(int(o['uid']))
            if row is None:
                continue
            program=Path(o['shader']).stem
            assert o['name']==row['card'] and program in row['programs']
            if not gal:
                assert row['sha']==o['source'],(row['use_id'],o['source'])
            token=('gallery',row['slot']) if gal else ('story',row['card'],program)
            if token in selected or signatures(d,row,program)!=signatures(final,row,program):
                continue
            validate(o,key,lids,checks)
            slot=row['slot']
            record=dict(slot=slot,tag=tag,name=key,program=program,eyes=len(o['eyes']),pack=sha)
            if gal:
                old=art_ref(slot)
                assert old['id']==o['id'] and old['open']==o['open']
                assert row['eyes']==len(o['eyes'])==len(old['eyes'])
                assert all(a['sha'][0]==c['sha'][0] for a,c in zip(o['eyes'],old['eyes']))
                for x,y in {653:[(201,110),(196,130)],1077:[(85,136)],184:[(169,73)]}.get(slot,[]):
                    pix=points(lids,key,2,x,y)
                    assert len(set(pix))==1,(slot,pix)
                    record.setdefault('locks',{})[f'{x},{y}']=pix[0]
                if slot==911:
                    now=points(lids,key,1,33,84)[9]
                    earlier=points(TMP/'qa/gallery02/lids',key,1,33,84)[9]
                    assert now[0]-earlier[0]>75
                    record['repaired_point']=[earlier,now]
                if slot in (188,1015):
                    # A sharp detour in the closed side lock creates a
                    # large difference in x between neighbouring rows.
                    jumps=[]
                    for folder in (TMP/'qa/gallery02/lids',lids):
                        with Image.open(folder/f'{key}-eye01.png') as frame:
                            x0,y0=frame.width//4,2*(frame.height//3)
                            edge=[next(x for x in range(20,75) if frame.getpixel((x+x0,y+y0))[0]>150)
                                  for y in range(112,136)]
                            jumps.append(max(abs(a-b) for a,b in zip(edge,edge[1:])))
                    assert jumps[1]<jumps[0]
                    record['max_step_112_135']=jumps
            else:
                record['use_id']=int(o['uid'])
                if slot in (184,652):
                    for x,y in ([(191,100),(186,120)] if slot==652 else [(161,64)]):
                        pix=points(lids,key,2,x,y)
                        old=points(TMP/'qa/story02/lids',key,2,x,y)
                        assert len(set(pix))==1 and old[0]==pix[0] and old[0]!=old[3]
                        record.setdefault('locks',{})[f'{x},{y}']=pix[0]
            selected[token]=record
    assert {token[1] for token in selected if token[0]=='gallery'}==slots-{652}
    actual={token[1:] for token in selected if token[0]=='story'}
    assert actual==required,(required-actual,actual-required)
    result=dict(integration=version,detail=detail,edits=digest(file),manifest=digest(base/'manifest.json'),
                slots=sorted(slots),gallery=len(gallery),story_uses=len(story),story_cards=len({r['card'] for r in story.values()}),
                story_rendered=len(actual),evidence=[selected[k] for k in sorted(selected)])
    path=HERE/'evidence'/f'{version}-{detail}.json'
    path.parent.mkdir(exist_ok=True)
    raw=(json.dumps(result,indent=2,ensure_ascii=False)+'\n').encode()
    if path.exists():
        assert path.read_bytes()==raw
    else:
        with path.open('xb') as fp:
            fp.write(raw)
    print(path.name,digest(path),{k:v for k,v in result.items() if isinstance(v,int)})


if __name__=='__main__':
    run(*sys.argv[1:])
