"""Check isolated gallery policy transitions against the original per-actor phases."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as b
import clock_checks as clocks
from timing import pinned

JOB = clocks.QA / 'quality05'
PROOF = '77ddef91a349f87417f0334849c7b812d798ca0f9d9f07484cf703c82ce90f34'
EXPECTED = [('low','natural'), ('standard','natural'), ('high','natural'),
            ('high','pause'), ('high','lock'), ('static','original'), ('standard','restored')]


def audit():
    receipt = json.loads(pinned(JOB/'complete.json',PROOF))
    run = json.loads(pinned(JOB/'run.json',receipt['run']))
    assert run['pack']==clocks.R05 and run['delta']==clocks.RECEIPT and run['kind']=='policy-test'
    pinned(JOB/'probe.gd',run['probe'])
    pinned(b.HERE.parent/'qa/quality05.json',run['witness'])
    for file,digest in receipt['receipt'].items():
        pinned(JOB/run['case']/file,digest)
    seat = b.load(JOB/run['case']/'seat.json')
    assert not seat['faults'] and seat['terminal']['desktop_mode']=='private' and seat['terminal']['cleanup_ok']
    data = b.load(JOB/run['case']/'result.json')
    assert data['pin']==clocks.R05 and data['ok'] and not data['errors'] and all(data['checks'].values())
    assert data['all_ages'] and data['profile']=='cleared' and data['samples'].keys()=={'NAR01A'}
    entry = data['samples']['NAR01A']
    assert entry['restored'] and entry['original_setting']=='auto'
    gallery = b.gallery[entry['id']]
    assert gallery['image']['sha256']==entry['source'] and gallery['mode']=='motion'
    card = b.cards[gallery['id']]
    assert card['iris_slot']==653 and [bool(p.get('eyes')) for p in card['people']]==[True,False]
    assert [(item['actual'],item['action']) for item in entry['trials']]==EXPECTED
    reports = []
    for item in entry['trials']:
        mode, action = item['actual'], item['action']
        frames, pause = item['frames'], item['pause']
        assert item['setting']=={'standard':'auto','static':'off'}.get(mode,mode)
        if mode=='static':
            assert item['unbound'] and item['view']=='disabled' and not frames
            continue
        enabled = mode in ('standard','high')
        hz = {'low':12,'standard':24,'high':30}[mode]
        assert item['view']=='playing' and item['sample_lids']==enabled and item['period']==1/hz
        assert item['policy']['events'] and item['policy']['mode']==mode and item['policy']['ambient_hz']==hz
        if action=='restored':
            assert not frames
            continue
        assert item['peak']==max(f[5] for f in frames)==(0. if action=='lock' else 1.)
        assert item['returned'] and frames[-1][5:]==[0.,0.]
        off = changes = suspended = 0
        error = 0.
        for n,f in enumerate(frames):
            for i,p in enumerate(card['people']):
                at = f[2] if enabled and p.get('eyes') else f[3]
                expected = 0. if action=='lock' else clocks.reference(at,i,p['phase'])
                error = max(error,abs(f[5+i]-expected))
            if not n:
                continue
            x=frames[n-1]
            if f[1] != x[1]+1:
                # First draw after resume: guard re-shows the hidden layer, so
                # actor time cannot advance until its next visible process pass.
                assert action=='pause' and len(pause)==6 and f[1]==x[1]+7
                assert f[2:4]==x[2:4] and f[5:]==x[5:]
                assert all(row==[x[1]+j,*x[2:4],x[5],False,False] for j,row in enumerate(pause,1))
                suspended+=1
                continue
            dt = f[2]-x[2]
            accumulator = x[4]+dt
            assert 0.<dt<=.10000001 and abs(accumulator%item['period']-f[4])<1e-9
            tick = accumulator>=item['period']
            assert f[3]==(f[2] if tick else x[3])
            if not tick:
                off += 1
                changes += int(x[5]!=f[5])
                assert x[6]==f[6]
        assert suspended==int(action=='pause') and error<4e-8
        assert bool(changes)==(enabled and action!='lock')
        reports.append(dict(mode=mode,action=action,frames=len(frames),non_tick=off,
                            extra_eye_changes=changes,paused=len(pause),max_error=error))
    return reports


if __name__=='__main__':
    for result in audit():
        print(result)
