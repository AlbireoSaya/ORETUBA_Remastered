"""Eye-region evidence only. The later selection check in eyes06 is a recorded failure."""
from pathlib import Path
import hashlib,sys,json
Q=Path(__file__).resolve().parent
ROOT=next(p for p in Q.parents if (p/'Galgame.md').is_file())
T=ROOT/'临时/Wingless-Polish-20261221/qa'
R=T/'eyes06'
P=R/'lids'
if not sys.flags.isolated or not sys.dont_write_bytecode or not __debug__:raise SystemExit('use python -B -I -X utf8')
def sha(p):
    assert p.resolve(strict=True)==p
    return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def check():
    spec=load(Q/'eyes06.json')
    r,seat,trace=load(P/'result.json'),load(P/'seat.json'),load(R/'run.json')
    t=seat['terminal']
    assert t['returncode']==11 and t['cleanup_ok'] and t['desktop_closed'] and not t['timed_out'] and not t['errors'] and not t['observer_errors'] and not seat['faults']
    assert trace['pack']==spec['pck']==r['pin']=='dd5850305623e43f70964603d59babe5e82aee82fdc44f30dec9ad01994e780d'
    assert trace['witness']==sha(Q/'eyes06.json') and trace['runner']==sha(Q/'eyes_nav.py') and trace['probe']==sha(R/'probe.gd')
    assert r['errors']==['switching'] and not r['ok'] and r['all_ages'] and r['profile']=='cleared'
    assert r['index']['count']==r['index']['display']==283 and len(r['samples'])==57
    files={}
    for tag,info in r['samples'].items():
        assert r['checks'][tag] and spec['cards'][info['id']]==[tag,info['source']]
        assert info['open']==info['return'] and info['motion_changes']
        assert len(info['eyes'])==len(spec['eyes'][info['id']])
        for j,eye in enumerate(info['eyes']):
            f=f'{tag}-eye{j+1:02d}.png'
            assert len(eye['sha'])==4 and eye['sha'][0]!=eye['sha'][-1]
            files[f]=sha(P/f)
    assert len(files)==159 and set(files)=={f.name for f in P.glob('*.png')}
    return {'job':'eyes06','outcome':'failed-switching','controls':False,'observation':'57 cards, 159 strips captured before navigation check','pack':trace['pack'],
            'trace':sha(R/'run.json'),'seat':sha(P/'seat.json'),'result':sha(P/'result.json'),'exit':11,'eye_strips':files}
if __name__=='__main__':
    d=check()
    out=T/'eyes06-observations.json'
    raw=(json.dumps(d,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
    if out.is_file():assert out.read_bytes()==raw
    else:
        with out.open('xb') as f:f.write(raw)
    print(d['outcome'],d['observation'],sha(out))
