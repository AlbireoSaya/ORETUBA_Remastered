"""Verify the MIY05 delta against the preserved r10 title and its r11 trial.
Default reads only the fixed receipts and local overlay. --samples also
compares the 55 MIY05 images with the same phases of stageblink10.
"""
from pathlib import Path
import hashlib
import json
import sys

V = Path(__file__).resolve().parent
U = V.parents[2]
ROOT = next(p for p in V.parents if (p / 'Galgame.md').is_file())
H = ROOT / '临时/Wingless-FullMotion-20261219/speech'
T = H / 'inspection/stage/blink-lines'
R = H / 'release/stageblink11'
D = V / 'history-r11'
TITLE = 'routes/eyes/lid.gdshader'
ROOM = 'actor/face/portrait.gdshader'
PREVIOUS = '701d40cf1c37f144b00a82171b0da621a311f953d2598f7e89bb256e16186672'
CURRENT = '6af127d289dba32d0f8de6bc917a4b338984fe8b088b6fcb900bc10c07d7d12c'
RECEIPT = 'b0842e51f5215deec6a95e6c13fcee0547066b79f9afe29d8241ea141bb5d762'

def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def load(f):
    return json.loads(f.read_text('utf8'))

def verify(compare_samples):
    if not __debug__:
        raise RuntimeError('requires assertions')
    assert sha(D/'receipt.json') == RECEIPT
    r = load(D/'receipt.json')
    assert r['relative_path'] == TITLE
    assert sha(V/r['archive_r10']) == r['before'] == PREVIOUS
    assert sha(D/'lid.gdshader.txt') == sha(U/'project'/TITLE) == r['after'] == CURRENT
    assert sha(U/'project'/ROOM) == r['unchanged_room'] == sha(V/'history-r10/r10'/(ROOM+'.txt'))
    assert sha(V/'history-r10/manifest.json') == 'e38c7082a1d8c1de8dbcbc4d3eaacda11b19d2b441d4e4c61b6b39a87c69267a'
    assert sha(V/'history-r10/verified.json') == '77a984930b80b8fc03f5ed8c4148e2ba878bd7979b24b8fceb24739aa5a4c9f7'
    for f in (TITLE,ROOM):
        assert sha(U.parents[1]/'project'/f) == sha(V/'history-r10/S'/(f+'.txt'))
    for f,digest in r['receipts'].items():
        assert sha(R/f) == digest,f
    assert r['support']['continuous.gd'] == r['receipts']['miy_probe.gd']
    actual = load(R/'actual.json')
    run = load(R/'result.json')
    probe = load(R/'probe.json')
    assert actual['baseline'] == '26618c598742bd5235111f607912e5308b2bb45683e8fe935cf70cb568864f9a'
    assert not run['errors'] and run['source_unchanged'] and run['terminal']['cleanup_ok']
    assert run['terminal']['returncode']==0 and not run['terminal']['timed_out']
    assert not probe['errors'] and probe['window']==[1440,1080]
    assert actual['overlay']['overlay'][TITLE] == run['after'][TITLE] == CURRENT
    assert actual['overlay']['overlay'][ROOM] == run['after'][ROOM] == r['unchanged_room']
    data = probe['details']['stageblink']
    metrics = r['metrics']
    assert data['ok'] and not data['failures'] and data['total']==metrics['scheduled']==55
    assert data['sha256'] == metrics['trial_index'] == r['receipts']['stageblink.jsonl']
    assert data['counts'] == {'miy05-B':27,'miy05-auto':27,'miy05-art':1}
    assert metrics['bounds']==[882,437,907,454] and metrics['changed']==26
    assert metrics['max_original_delta']==0
    for mode,expected in (('auto',421),('B',431)):
        m = metrics['modes'][mode]
        assert m['upper_old_total']==expected and m['upper_new_total']==0
    if compare_samples:
        for f,digest in r['support'].items():
            assert sha(T/'r11'/f) == digest,f
        assert sha(T/'make_r01.py') == r['source']
        assert sha(T/'r11'/TITLE) == CURRENT
        sys.path.insert(0,str(T/'r11'))
        from compare import compare
        assert compare('stageblink11')==metrics
    print('r11 title', CURRENT)
    print('MIY05', '55 pairwise phase checks' if compare_samples else 'receipts', 'OK')
    print('above auto 421 -> 0, B 431 -> 0, original glint max channel delta 0')
    print('revert',r['archive_r10'],PREVIOUS)

if __name__=='__main__':
    if sys.argv[1:] not in ([],['--samples']):
        raise SystemExit('verify_r11.py [--samples]')
    verify('--samples' in sys.argv)
