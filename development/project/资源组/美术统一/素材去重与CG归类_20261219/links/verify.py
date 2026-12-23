"""Secondary checks for the physical edition, selected source and legacy HD inputs."""
from build import (ROOT, HERE, PHYSICAL, Q, R, A, F, TABLE, SCALES, ART, JOBS, GALLERY,
                   RATING, READBACK, PRIOR, SOURCE, krfile, lines, read, table, sha,
                   check, save, encode, compact)
from collections import defaultdict, Counter
from pathlib import Path
import hashlib
import argparse

LINKS=Q/'links/links.jsonl'
CALLS=Q/'links/calls.jsonl'


def selected(rows,uses):
    byaddr=defaultdict(list)
    for g in rows:
        if g['key'].startswith('g:'):
            for m in g['origins']:
                byaddr[m['source'],m['asset_key']].append(g)
    for x in rows:
        if x['key'].startswith('g:'):
            continue
        source=x['selected_source']
        k=x['selected_source_key']
        direct=byaddr[source,k]
        check(all(q['key'] in x['related_keys'] for q in direct),('edition',k))
        safe={v for q in direct if q['gallery_gate']=='all_ages' for v in q['visits']
              if v.startswith(source+':') and v not in q['rating_scene_hits']}
        check(not safe or safe<=uses[k]['calls'].keys(),('scene link',k))
        gate='unknown'
        if x['age_gate']=='restricted':
            gate='restricted'
        elif x['age_gate']=='all_ages' and any(q['age_gate']=='all_ages' for q in direct):
            gate='all_ages'
        yield dict(key=x['key'],path=x['path'],sha256=x['sha256'],selected_source=source,
                   selected_source_key=k,selected_gate=gate,
                   selected_gallery_keys=[p['key'] for p in direct],
                   selected_unrated_visits=sorted(safe),link_gate=x['age_gate'])


def stamps(path):
    a=hashlib.sha256()
    b=hashlib.md5(usedforsecurity=False)
    with (ROOT/path).open('rb') as f:
        while part:=f.read(1024*1024):
            a.update(part)
            b.update(part)
    return a.hexdigest(),b.hexdigest()


def provenance(rows):
    masters={x['origin_path']:x for x in lines(ART) if '美术统一_超分/CG背景/' in x['origin_path']}
    check(len(masters)==1361,'legacy HD count')
    manifest={}
    for src in SOURCE:
        k=read(krfile(src))
        manifest[src]=k['entries'] if isinstance(k,dict) else k
    for row in rows:
        if not row['key'].startswith('h:'):
            continue
        a=masters[row['path']]
        r=row['legacy_record']
        code=r['entry_source']
        key=row['key']
        extracted=manifest[code][r['entry']]
        check(a['origin_sha256']==a['sha256']==row['sha256'] and
              a['geometry']['legacy_spec']['判读类别']==row['old_kind_raw'] and
              (a['source']==row['selected_source'] or (a['source'],row['selected_source'])==('OTP','Prelude')),
              ('HD inventory',key))
        if a['asset_key']:
            check(a['asset_key']==row['selected_source_key'] and a['job_id'] in row['job_ids'],('HD job',key))
        else:
            check(a['source_identities'][0]['name']==row['selected_name'],('HD selected',key))
        path=Path(r['input_path'])
        input_sha,input_md5=stamps(path)
        check(input_md5==r['input_md5'],('pre-scale md5',key))
        anchor=R/'krkr素材库'/code/extracted['out_relpath']
        if not (ROOT/anchor).is_file() and code=='otr':
            anchor=R.parent.parent/'我们没有翅膀R/亜衣线资源/图像/PIC'/extracted['orig_name']
        source_sha=sha(anchor)
        check((ROOT/anchor).stat().st_size==extracted['out_bytes'],('extraction size',key))
        changed=source_sha!=input_sha
        check(not changed or (code=='ota' and row['selected_name'].startswith('ota_cit')),('source difference',key))
        yield dict(key=key,sha256=row['sha256'],path=row['path'],legacy_index=a['path'],
                   legacy_category=a['category'],asset_key=a['asset_key'],
                   recovered_source_key=row['selected_source_key'],original_locator=row['legacy_key'],
                   input_path=r['input_path'],input_sha256=input_sha,
                   extracted_path=anchor.as_posix(),extracted_sha256=source_sha,
                   bytes_equal=not changed,scale_canvas_changed=row['scale_canvas_record']!=f"{row['width']}x{row['height']}")


def execute(write):
    rows=list(lines(LINKS))
    editions=list(selected(rows,{x['asset_key']:x for x in lines(CALLS)}))
    check(len(editions)==2383,'selected rows')
    hd=list(provenance(rows))
    check(len(hd)==1361,'hd rows')
    for name,items in [('selected.jsonl',editions),('hd-provenance.jsonl',hd)]:
        data=encode(items)
        if write:
            save(Q/'links'/name,data)
        check((HERE/name).read_bytes()==data,('stale verification file',name))
    print(compact(dict(selected={p:Counter(x['selected_gate'] for x in editions if x['key'].startswith(p)) for p in ('a:','h:')},
                       legacy_art_keys=sum(bool(x['asset_key']) for x in hd),
                       recovered=sum(bool(x['recovered_source_key']) and not x['asset_key'] for x in hd),
                       differs=sum(not x['bytes_equal'] for x in hd),new_canvas=sum(x['scale_canvas_changed'] for x in hd))))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--write',action='store_true')
    execute(ap.parse_args().write)
