"""Bind UI-05, face r1k and the voice-only r1l change to the actual tools and recordings."""
from compose import *
from regression import INDEX,VOICE,R1K,R1L

def inputs():
    current=read(T/'export02/candidate.json')['source']
    base=read(P/'gateway/freeze-ui05.json')
    assert all(current[k]==v for k,v in base['overlay'].items())
    assert all(sha(P/k)==v for k,v in base['inputs'].items())
    assert all(sha(P/'gateway'/k)==v for k,v in base['checks'].items())
    assert all(sha(E/'更新前文本/project/main.tscn.txt' if k=='project/main.tscn' else S/k)==v for k,v in base['originals'].items())
    snapshots={}
    for key in ['gateway/freeze-ui05.json','gateway/freeze-ui05-search.json','faces/history/r1k/bindings.json',
                'faces/faces-r1k.sha256','faces/faces-r1l.sha256','faces/faces-r1l-clock.json',
                'catalog/phase03-r6.json','catalog/phase03-search/delta.json','catalog/freeze.json']:
        snapshots[key]=(P/key).read_bytes()
    snapshots['faces/history/r1k/voice.gd.txt']=(P/'faces/history/r1k/voice.gd').read_bytes()
    for release in ('r1k','r1l'):
        lines=snapshots['faces/faces-'+release+'.sha256'].decode('utf8').splitlines()
        for line in lines:
            h,k=line.split('  ',1)
            path=P/'faces/history/r1k/voice.gd' if release=='r1k' and k=='project/'+VOICE else P/k
            assert sha(path)==h,k
    prior=read(T/'export01/candidate.json')
    assert current[VOICE]==R1L and prior['source']==current|{VOICE:R1K}
    archive=T/'superseded/export01/AsukaMotion.pck.bin'
    assert physical(archive) and sha(archive)==prior['pack']
    a,b=[read(T/k/'inventory.json') for k in ('export01','export02')]
    delta={k:[a[k],b[k]] for k in a if a[k]!=b[k]}
    assert len(a)==317 and a.keys()==b.keys() and set(delta)=={'motion/faces/voice.gdc'}
    snapshots['export01-versus-export02.json']=obj(dict(first=prior['pack'],last=sha(T/'Windows/AsukaMotion.pck'),
        altered=delta,unchanged=len(a)-len(delta)))+b'\n'
    # Previous probes only lack independent optional cases. Reconstruct, then check the original launch digest.
    program=(P/'tests/probe.gd').read_text('utf8')
    runner=(P/'delivery/seat.py').read_text('utf8')
    earlier=re.sub(r'(?m)^    if .*?movie.*?split.*?:\n(?:        .*\n)+','',runner)
    earlier=re.sub(r"(?m)^        if cases=='archive,packed,movie':\n(?:            .*\n)+",'',earlier)
    for tag,removed in [('packed07',''),('packed04','pending'),('clock01','clock_controls'),
                        ('packed02','clock_test'),('verify02','mix_check'),('verify01','alias05')]:
        if removed:
            program=re.sub(r'(?m)^\tif cases.has\("'+removed+r'"\):\n(?:\t\t.*\n)+','',program)
            program=program.replace(' or cases.has("'+removed+'")','')
        actual=read(T/tag/'actual.json')
        for k,ext,text in [('launcher','py',runner if tag in ('packed07','packed04') else earlier),('probe','gd',program)]:
            h=hashlib.sha256(text.encode()).hexdigest()
            assert h==actual[k],(tag,k,h)
            snapshots['tests/'+h+'.'+ext+'.txt']=text.encode()
    for key in ('verify01','verify02','verify03'):
        baseline=read(T/key/'result.json')['after']
        assert baseline==current|({INDEX:sha(P/'catalog/phase03/index.json')} if key=='verify01' else {})|({VOICE:R1K} if key!='verify03' else {})
        snapshots[key+'.sha256']=''.join(f'{v}  {k}\n' for k,v in sorted(baseline.items())).encode()
    return snapshots

