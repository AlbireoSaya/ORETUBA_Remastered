"""Pin a cumulative merge without editing public files or launching the player."""
import sys,re,struct,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reference import *

def verify(integration,details,eyes):
    assert all(re.fullmatch('r[0-9]{2}',v) for v in (integration,details,eyes))
    f=P/'integration'/integration/'manifest.json'
    m=load(f)
    assert m['base']==pin and m['base_manifest']==base['manifest']
    for name in ('checks.json','edits.json','patch.json','project/motion/events/iris.bin'):
        file=(T if name.startswith('project/') else HERE)/details/name
        assert sha(file.read_bytes())==m['sources'][f'details/{details}/{name}']
    assert sha((P/'eyes'/eyes/'guides.json').read_bytes())==m['sources'][f'eyes/{eyes}/guides.json']
    root=T.parent/'integration'/integration/'project/motion/events'
    def take(name):
        a=(root/name).read_bytes()
        assert sha(a)==m['files']['motion/events/'+name]
        return a
    merged=json.loads(take('index.json'))['items']|json.loads(take('lids.json'))
    iris=take('iris.bin')
    guides=take('folds.bin')
    old=atlas()
    cards_reviewed=[]
    chart=load(HERE/details/'patch.json')
    folds=load(P/'eyes'/eyes/'guides.json')
    assert len(chart)==len(selected)
    for n in selected:
        c=Card(n)
        before=cards[c.key]
        after=merged[c.key]
        assert set(after)==set(before)|{'lf_guide'}
        assert {x for x in before if before[x]!=after[x]}=={'iris_patch'}
        proof=after['iris_patch']
        assert proof==dict(c.patch,digest=chart[c.key]['digest'])
        q=iris[proof['offset']:proof['offset']+proof['bytes']]
        assert sha(q)==proof['digest']
        pose=after['lf_guide']
        b=guides[pose['offset']:pose['offset']+pose['bytes']]
        assert len(b)==4*4*65*4*len(c.chart) and sha(b)==pose['digest']
        assert b==struct.pack(f'<{len(folds[c.key])}f',*folds[c.key])
        data=np.frombuffer(b,dtype='<f4').reshape(-1,4,65,4)
        if details>='r02':
            assert not np.any(data[:,0,:,2])
        assert np.all(np.max(data[:,3,:,3],axis=1)>0)
        cards_reviewed.append(dict(slot=n,programs=sorted(set(c.gallery['programs']+c.plot['programs'])),
                                   card=c.key,iris=proof['digest'],curve=pose['digest'],
                                   plots=c.plot['positions'],eyes=len(c.eyes)))
    for program in ('basic','paper','custom','soft_lids'):
        name=program+'.gdshader'
        text=take(name).decode()
        standalone=payload(name).decode()
        for item in load(HERE/details/'edits.json'):
            if name in item['files']:
                assert standalone.count(item['before'])==1
                standalone=standalone.replace(item['before'],item['after'])
        for anchor in ('void vertex() {','void fragment() {'):
            prior=payload(name).decode()
            if anchor not in prior:continue
            # Another owner may wire additional eyes into fragment() at
            # integration. Check our substitutions on the unmodified base.
            assert prior.split(anchor)[-1].split('}',1)[0]==standalone.split(anchor)[-1].split('}',1)[0]
            if anchor.startswith('void vertex'):
                assert prior.split(anchor)[-1].split('}',1)[0]==text.split(anchor)[-1].split('}',1)[0]
        assert text.count('{')==text.count('}') and text.count('(')==text.count(')')
        if details>='r02':
            suffix=',beyond' if details>='r03' else ''
            assert text.count('vec4 bank=crease_bank(plate,p,i,shut'+suffix+');')==1
    recorded=dict(integration=integration,manifest=sha(f.read_bytes()),details=details,source=m['sources'][f'details/{details}/checks.json'],
                  eyes=eyes,guide=m['sources'][f'eyes/{eyes}/guides.json'],cards=cards_reviewed)
    print(recorded['manifest'],len(chart),sum(r['eyes'] for r in cards_reviewed),sum(len(r['plots']) for r in cards_reviewed))
    return recorded

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    for arg in ('integration','details','eyes'):cli.add_argument(arg)
    cli.add_argument('--emit',action='store_true')
    a=cli.parse_args()
    r=verify(a.integration,a.details,a.eyes)
    if a.emit:
        f=T/'checks'/('pin-'+a.integration+'.json')
        buf=(json.dumps(r,indent=2)+'\n').encode()
        f.parent.mkdir(parents=True,exist_ok=True)
        if not f.exists():
            with f.open('xb') as out:out.write(buf)
        assert f.read_bytes()==buf
