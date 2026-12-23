"""Read the reviewed, positively approved motion intersection. No image outputs."""
from __future__ import annotations
import hashlib
import io
import json
from pathlib import Path

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'Galgame.md').is_file())
HERE = Path(__file__).resolve().parent
P = HERE.parent
SOURCES = ('catalog/cg.jsonl','cg_review/decisions.jsonl',
           'cg/approved_visual.json','project/motion/cg/index.json')
RESERVED = set('xx_01 xx_01a e_xx_01a asu62 mis63 mis63a ai_36 hiy10 nar13a'.split())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def lines(data):
    return [json.loads(s) for s in data.decode('utf-8-sig').splitlines() if s.strip()]


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def scope():
    raw = [(P / f).read_bytes() for f in SOURCES]
    cat, decisions, allow, index = raw
    all_rows = lines(cat)
    lookup = {r['id']:r for r in all_rows}
    check(len(lookup)==len(all_rows),'ambiguous catalog')
    latest = {r['id']:r for r in lines(decisions)}
    approved = set(json.loads(allow))
    cards = json.loads(index)['items']
    check(approved==set(cards), 'inconsistent visual review')
    lock = dict(line.split('\t') for line in (HERE/'sources.tsv').read_text('utf8').splitlines()[1:])
    check(len(lock)==223,'unexpected input set')
    holds = {r['sha256'] for r in all_rows if r.get('sha256') and latest.get(r['id'],{}).get('decision')=='hold'}
    chosen={}
    for label,c in cards.items():
        if c['origin'].startswith(('fifteen:','ota_delta:')):
            continue
        r = lookup[label]
        k = r['variant']
        if k in RESERVED or c['mode']=='static':
            continue
        check(lock.get(label)==r['sha256'],label)
        check(c['variant']==k and c['group']==r['group'] and label=='cg:'+k, label)
        check(r.get('eligible') is True and r['gallery_ids'] and label in approved, label)
        check(latest[label]['decision']=='ordinary' and latest[label]['evidence'],label)
        check(r['sha256']==c['sha256'] and c['size']==r['size'] and r['sha256'] not in holds,label)
        check(r['source']!='Prelude' and not any(s.startswith('Prelude:p01_01a') for s in r['visits']),label)
        check(not any(s in k or s in r['group'] for s in ('asu51','miy51','miy52','miy53','miy54','miy55','ai_04')),label)
        chosen[k]=(r,c)
    check(set(lock)=={r['id'] for r,c in chosen.values()},'source set changed')
    return chosen,dict(zip(SOURCES,map(digest,raw)))


def art(k):
    r,c=rows[k]
    check(c['mode']=='motion' and c['people'], k)
    path=(ROOT / r['file']).resolve()
    check(path.is_relative_to(ROOT) and path.suffix.lower()=='.png',k)
    data=path.read_bytes()
    check(digest(data)==r['sha256'],k)
    return data


def read(k):
    import numpy as np
    from PIL import Image
    data=art(k)
    with Image.open(io.BytesIO(data)) as im:
        check(list(im.size)==rows[k][0]['size'] and im.mode in ('RGB','RGBA'),k)
        return np.asarray(im)[:,:,:3]


rows, hashes = scope()
