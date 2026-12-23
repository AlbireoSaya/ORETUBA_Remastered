"""Check profile identities, original-size eye strip geometry, exact reopen hashes and independent blinks."""
from pathlib import Path
from collections import Counter
import json,sys,struct
if not (__debug__ and sys.flags.isolated and sys.dont_write_bytecode):
    raise SystemExit('use -B -I -X utf8')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from receipts import run,T,read,decode,sha,check
def audit(label):
    summary=run(label)
    root=T/'qa'/label/summary['case']
    info=decode(root/'result.json')
    measures=Counter()
    exceptions=[]
    for tag,x in info['samples'].items():
        channels=x['phases']
        expected=x['phases_expected']
        steps=[f[1] for f in expected]
        check(len(channels)==len(expected)==13 and len(x['eyes'])>0)
        check(steps[0]==steps[-1]==0 and steps[9]==1 and steps[10] in steps[1:9] and steps[11] in steps[1:9])
        measure=x.get('owners',[0])
        owners=set(measure)
        check(bool(owners))
        for i,(_,target) in enumerate(expected):
            check(all(abs(channels[i][k]['closure']-target)<.002 for k in owners))
        for n,eye in enumerate(x['eyes']):
            strip=read(root/(tag+f'-eye{n+1:02d}.png'))
            x0,y0,w,h=eye['box']
            check(0<=x0<x0+w<=1920 and 0<=y0<y0+h<=1080)
            check(strip[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack_from('>II',strip,16)==(4*w,3*h))
            digests=eye['sha']
            check(len(digests)==12 and digests[0]!=digests[9])
            for i in [10,11]:
                if digests[i]!=digests[steps.index(steps[i])]:exceptions.append([tag,n+1,'reopening',steps[i]])
                else:measures['return_hashes']+=1
        if x.get('incomplete_solo'):exceptions.append([tag,'not isolated'])
        if 'owners' in x and len(owners)>1:
            measures['multi']+=1
            check(len(x['owners'])==len(x['eyes']) and len(x['solo'])==len(owners))
            check({v['actor'] for v in x['solo']}==owners)
            for test in x['solo']:
                check(all(abs(closed-int(actor==test['actor']))<.002 for actor,closed in test['phases']))
                for j,actor in enumerate(x['owners']):
                    if x['eyes'][j]['sha'][9 if test['actor']==actor else 0]!=test['sha'][j]:
                        exceptions.append([tag,j+1,'solo-overlap',test['actor']])
                    else:measures['independent_hashes']+=1
    return {'label':label,'pack':summary['pck'],'complete':summary['complete'],'cards':summary['cards'],'eyes':summary['eyes'],
            'measures':dict(measures),'review':exceptions}
if __name__=='__main__':
    for label in sys.argv[1:]:print(json.dumps(audit(label),separators=(',',':')))
