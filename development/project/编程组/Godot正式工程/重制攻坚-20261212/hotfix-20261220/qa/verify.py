"""Readback for two unchanged probes run against approved isolated A/B binaries."""
from pathlib import Path
import hashlib, json, sys
HERE=Path(__file__).resolve().parent
ROOT=next(p for p in HERE.parents if (p/'Galgame.md').is_file())
QA=ROOT/'临时/Wingless-Hotfix-20261220/qa'
A='95bf49de2aab279d98bfa649040407098a46a64bc289067433157b4239b7c53b'
B='8d7a44ba82367cedacd5f68d5e8ee611d1518475e98e8428c7f588206611a891'
R='b21f8625de125dbf285a6955d6a7fbde7bbaf7825381b25a74c50acc41893463'
P={'ordinary':'17bf426e31acfd24bf7975093e452ea8fc7f7f31360af4e8565534df74bd4711',
   'recall':'d23753c5d6e4cc9dc5b42dd0c14fc4de43f3e4706b66861052eca1c21b40d823'}
def sha(p):
    assert p.resolve(strict=True)==p and p.drive.upper()=='X:'
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(p):
    return json.loads(p.read_bytes())
def bind(label,entry,pack):
    path=QA/label
    h=path/'host'
    job=path/entry
    c=read(path/'complete.json')
    r=read(path/'run.json')
    assert c['exit']==0 and c['run']==sha(path/'run.json') and r['label']==label
    assert r['runner']==R==sha(HERE/'run.py') and r['probe']==P[entry]==sha(path/'probe.gd')==sha(h/'story_regression.gd')
    assert r['pack']==pack==sha(h/'Wingless.pck') and r['side']=='be9773230dd7cf4c7793a2a893de18d3e3d90daccc5f090e9bb1c73673c24e57'==sha(h/'WinglessMotion.assets')
    assert all(sha(h/k)==v for k,v in r['files'].items())
    assert all(sha(job/k)==c['receipt'][k] for k in ['seat.json','game.log','result.json','seed.json'])
    assert r['seed']==sha(job/'seed.json')
    seat=read(job/'seat.json')
    t=seat['terminal']
    assert not seat['faults'] and t['returncode']==0 and t['desktop_mode']=='private' and t['desktop_closed'] and t['cleanup_ok']
    d=read(job/'result.json')
    assert d['pin']==pack and d['ok'] and all(d['checks'].values()) and not d['errors'] and d['profile']=='cleared' and d['all_ages']==(entry=='ordinary')
    return d,r,sha(path/'complete.json')
def pair(entry,left,right):
    proof={}
    old,base,key=bind(left,entry,A)
    new,nxt,next_key=bind(right,entry,B)
    assert base['seed']==nxt['seed'] and base['guard']==nxt['guard'] and base['ctrl']==nxt['ctrl']
    assert {k for k,v in base['files'].items() if v!=nxt['files'][k]}=={'Wingless.pck'}
    for name,d,revision in [(left,old,'A'),(right,new,'B')]:
        cases=('fresh','flow','jump') if entry=='ordinary' else ('coda','coda-mid')
        ctrl={}
        for keyname in cases:
            item=d['inputs'][keyname]
            b=item['before']
            assert b['read_only'] and not b['seen'] and not b['can_skip'] and not b['mode'] and b['keys']==0
            pressed=item['down']['keys']
            assert pressed==1 and not item['released']['keys'] and not item['after']['keys'] and not item['after']['mode']
            assert item['released']['at']==item['after']['at'] and item['after']['playing']
            assert item['held'] and len(item['lines'])==(0 if revision=='A' else 2)
            assert item['after']['at']==(b['at'] if revision=='A' else item['lines'][-1])
            assert item['held'][-1]['keys']==(0 if revision=='A' else 1)
            assert b['at']==old['inputs'][keyname]['before']['at']
            ctrl[keyname]=[b['at'][-1],*[v[-1] for v in item['lines']]]
        pixels={}
        for k,v in d['frames'].items():
            bands=v['bands']
            assert v['size']=='(1920, 1080)' and len(bands)==3 and all(x['n'] for x in bands)
            pixels[k]=dict(colors=[z['colors'] for z in bands],white=sum(z['white'] for z in bands),
                           black=sum(z['black'] for z in bands),total=sum(z['n'] for z in bands))
        if entry=='ordinary':
            for domain in ('personal','cleared'):
                rows=d['pages'][domain]
                assert [x['page'] for x in rows]==['common','asuka','kyo','hiyoko','naru','ai','kobato','misaki']
                expect=domain=='cleared' and revision=='B'
                for row in rows:
                    assert row['domain']==domain and row['section']=='main' and not row['phase'] and not row['frames'] and not row['visited']
                    assert row['render']==row['store']==('folded' if expect else 'none')
                    assert row['bundle']==row['fold']==expect
            if revision=='B':
                f=d['folds']
                assert f['middle_pressed'] and f['bundle_pressed'] and f['locate']
                for k,mode in zip(['middle','middle_return','open','closed','found','restored'],['middle','middle','expanded','folded','expanded','expanded']):
                    assert f[k]['render']==f[k]['store']==mode
            for k in ('kur','kur-later'):
                assert d['frames'][k]['visible']>0 and d['frames'][k]['mesh']>0
            assert d['frames']['kur']['hash']!=d['frames']['kur-later']['hash']
            assert d['gallery']['recall_unlocked']==0 and len(d['gallery']['selected'])==2
            assert all(x['mesh'] and x['texture'] and not x['playing'] for x in d['gallery']['selected'])
            visual=('fresh-entry','kur','kur-later','cg:ai_38','cg:mis79')
        else:
            rr=d['recall']
            assert rr['returned'] and rr['lines'][-1]=='line-108' and len(rr['lines'])>15
            assert rr['open']['step']=='line-16' and rr['open']['active'] and rr['open']['dialogue']
            assert [v['step'] for v in rr['transitions']]==['line-72','line-100','line-108']
            assert pixels['coda-line-108']['white']==pixels['coda-line-108']['total']
            visual=('coda-first','coda-line-72','coda-line-100')
        for k in visual:
            assert min(pixels[k]['colors'])>100 and pixels[k]['white']<pixels[k]['total']*.8
        proof[name]={'digest':key if revision=='A' else next_key,'ctrl':ctrl,'pixels':pixels}
    return proof
if __name__=='__main__':
    if not __debug__ or not sys.dont_write_bytecode:raise SystemExit('Use python -B without optimization')
    data=dict(ordinary=pair('ordinary','old01','new01'),recall=pair('recall','coda01','coda02'))
    data.update(note='line108 intentional white. flow-entry observed only, not qualified as a non-black scene. No other recalls visually qualified.',script=sha(Path(__file__).resolve()))
    raw=(json.dumps(data,ensure_ascii=False,indent=2)+'\n').encode()
    p=QA/'hotfix01-ab.json'
    if '--record' in sys.argv:
        with p.open('xb') as f:f.write(raw)
    if p.exists():assert p.read_bytes()==raw
    print('recalculated',hashlib.sha256(raw).hexdigest())
