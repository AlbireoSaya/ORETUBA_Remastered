"""Validate the named body candidate from local receipts. Never launches Godot."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

from measure import HERE, ROOT, PROOF, BASE, T, read, sha
from symbol_bounds import table

E = T / 'speech/inspection/body'
U = HERE.parents[1]
ACTORS = U / 'project/motion/actors'
OUT = E / 'final-receipt.json'
SLOT = '62adbc74d57320bb551a6cf71952897ac8f1ea67e926c3f61fa1cbf128417b14'
SHADER = '2be3041b6c8a5bf43cc955335c827a7d0376dc4172e9ed17afb25f6445a2d678'
STAGE = '892d6cb52dc2badc1461ce3832d9798db031d98685aff609197b83a19c03a2ef'
RUNS = [
    ('parts02 peaks01 edges01 fitbase01', 'base-a92e9993.gd.txt', 'base-e323caf6.gdshader.txt'),
    ('fit02 retire01', 'base-07a75c33.gd.txt', 'base-e323caf6.gdshader.txt'),
    ('retire02 change02 change03 expression01', 'base-4fd365ca.gd.txt', 'base-e323caf6.gdshader.txt'),
    ('expression02', 'base-4fd365ca.gd.txt', 'face01/display.gdshader'),
    ('expression03 parts03 symbols01', 'face02/slot.gd', 'face02/display.gdshader'),
    ('symbols02 archbase01', 'face03/slot.gd', 'face03/display.gdshader'),
    ('arch01', 'arch01/slot.gd', 'face03/display.gdshader'),
    ('symbols03', 'face04/slot.gd', 'face03/display.gdshader'),
]
RECHECK = {
    'compare_body': 'body-compare',
    'audit_sight notes': 'sight-notes',
    'check_switches change02 change03 --peaks peaks01': 'switch-audit',
    'audit_marks': 'mark-audit',
    'audit_observed': 'observed-audit-r2',
    'audit_families retire02': 'families-audit',
    'audit_frame': 'frames-audit',
    'audit_expression': 'expression-audit',
    'audit_arch': 'arch-audit',
    'audit_symbols': 'symbol-audit',
    'audit_symbol_delta': 'symbols04-audit',
}


def archive(name):
    return (HERE if name.startswith('base-') else E) / name


def continuity():
    # Compare the actual function text without neighbouring declarations.
    sources = [archive(s).read_text('utf8') for _,s,_ in RUNS[2:]]
    base, final = sources[0], sources[-1]
    keys = re.compile(r'^(?:static )?func (\w+)\(.*?(?=^\S|\Z)', re.M | re.S)
    methods = [{m[1]:m[0].rstrip() for m in keys.finditer(text)} for text in sources]
    diffs = [sorted(k for k in set(a)|set(b) if a.get(k)!=b.get(k))
             for a,b in zip(methods,methods[1:])]
    assert diffs == [[], ['_commit','_register_face'], ['_register_face'],
                     ['_align_crowns','_attach_crown','_frame'], []], diffs
    for token in ('const WAIT := 0.150', 'const CHANGE := 0.230'):
        assert all(s.count(token)==1 for s in sources)
    def names(s):
        return s[s.index('const ARM_POSE'):s.index('const WAIT')].rstrip()
    assert all(names(s)==names(base) for s in sources)
    # Check the final patched boxes from source, not the earlier authoring list.
    block = final[final.index('const DETAIL_BOUNDS'):final.index('const DETAIL_KEYS')]
    entries = re.findall(r'"(portrait:[^"]+)": \[([^\]]+)\]',block)
    boxes = {k:re.findall(r'Rect2\([^)]+\)',v) for k,v in entries}
    _,initial,_,pairs,_ = table()
    assert len(entries)==len(boxes)==109 and boxes.keys()==initial.keys()
    for bounds in boxes.values():
        assert 1<=len(bounds)<=4
        for box in bounds:
            x,y,w,h = map(int,box[6:-1].split(','))
            assert 0<x<x+w<1440 and 0<y<y+h<1080
    count = max(len(set(boxes.get(a,[])+boxes.get(b,[]))) for a,b,_ in pairs)
    assert count==4 and len(pairs)==694
    return dict(method_diffs=diffs, arm_and_kur=sha(names(base).encode()),
                ids=len(boxes), affected_pairs=len(pairs), max_boxes=count)


def runs():
    result = {}
    for labels,actor,shader in RUNS:
        for label in labels.split():
            root = ROOT / label
            live = read(root/'result.json')
            term = live['terminal']
            loaded = live['after']
            assert term['returncode']==0 and not term['timed_out'] and term['cleanup_ok']
            assert term['desktop_mode']=='private' and term['desktop_closed']
            assert not live['errors'] and live['source_unchanged']
            assert not read(root/'probe.json')['errors']
            assert loaded==read(root/'launch.json')['before']
            assert loaded['motion/actors/stage.gd']==STAGE
            assert loaded['motion/actors/slot.gd']==sha(archive(actor))
            assert loaded['motion/actors/display.gdshader']==sha(archive(shader))
            for key,digest in read(root/'actual.json')['helpers'].items():
                if key.startswith('inspection/body/'):
                    assert sha(U/key)==digest, (label,key)
            keep = ['actual.json','launch.json','result.json','probe.json']
            if label.startswith('parts'):
                keep += ['body.mesh','landmarks.jsonl']
            file_hashes = {f:sha(root/f) for f in keep}
            files = sorted(root.glob('*.png'))
            # Commit to the ordered list of filename + digest. The original
            # evidence remains in the runner folders, never copied here.
            picture_list = ''.join(f'{sha(f)}  {f.name}\n' for f in files)
            result[label] = dict(files=file_hashes, png=len(files),
                                 png_list=sha(picture_list.encode()),
                                 slot=sha(archive(actor)), shader=sha(archive(shader)))
    return result


def freeze():
    assert sha(PROOF/'运行清单.sha256')==BASE
    assert sha(ACTORS/'slot.gd')==sha(E/'face04/slot.gd')==SLOT
    assert sha(ACTORS/'display.gdshader')==sha(E/'face03/display.gdshader')==SHADER
    assert sha(ACTORS/'stage.gd')==STAGE
    menu = HERE.parent/'menu/receipt.json'
    assert sha(menu)=='3bf93ba252617efc0a0c06afb8662a2de9e074237665c09a57f82b0e594607f1'
    old = read(menu)['sources']
    assert old['slot']==sha(HERE/'base-4fd365ca.gd.txt')
    assert old['added']['motion/gateway/catalogue.gd']==read(ROOT/'retire02/result.json')['after']['motion/gateway/catalogue.gd']
    receipts = {f'sight/{i:02}':sha(E.parent/f'body_sight/{i:02}/observations.jsonl')
                for i in range(1,6)}
    receipts.update({f'mark/{i:02}':sha(E.parent/f'mark_sight/{i:02}.jsonl') for i in range(1,6)})
    reports = {name:sha(ROOT/f'reports/{name}.json') for name in (
        'parts03-matrix','retire02-cohort','switches','symbols02-cross','arch01-cross','symbols03-cross')}
    def tree(root):
        return {p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*'))
                if p.is_file() and p!=OUT and '__pycache__' not in p.parts}
    return dict(version='WINGS-SPEECH-03/body-01', base=BASE, slot=SLOT, shader=SHADER,
                stage=STAGE, historical_menu=sha(menu), code=tree(HERE), work=tree(E),
                peers=receipts, reports=reports, reuse=continuity(), runs=runs())


def replay():
    env = dict(os.environ,OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',OMP_NUM_THREADS='1')
    for spec,name in RECHECK.items():
        tool,*args = spec.split()
        output = subprocess.check_output([sys.executable,'-B','-X','utf8',str(HERE/(tool+'.py')),*args],env=env)
        assert json.loads(output)==read(E/(name+'.json')), spec
        print('verified', spec,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise ValueError('Assertions required')
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--record-new',action='store_true',help='Create an initial immutable receipt once')
    mode.add_argument('--verify',action='store_true',help='Read and verify the receipt (default)')
    p.add_argument('--replay',action='store_true',help='Recompute eleven independent local audit outputs')
    args=p.parse_args()
    entry=freeze()
    if args.record_new:
        with OUT.open('xb') as stream:
            stream.write((json.dumps(entry,sort_keys=True,indent=2,ensure_ascii=False)+'\n').encode())
    assert read(OUT)==entry, 'Body receipt changed'
    if args.replay:
        replay()
    print(json.dumps(dict(ok=True, sha256=sha(OUT), runs=len(entry['runs']),
              pictures=sum(x['png'] for x in entry['runs'].values()),
              code=len(entry['code']),work=len(entry['work']),slot=SLOT,shader=SHADER)))
