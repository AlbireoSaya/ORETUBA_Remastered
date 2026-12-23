"""Compare the candidate clock to attacks on original, hash-checked streams.
This measures the waveform, not mixer output, perceived timing or frame pacing.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tempo
T=Path("E:/Wingless-Gallery-20261222/performance")


def error(raw,timing,energy,beats,harmonic):
    # Use the same fixed set of samples in each eight-beat comparison.
    # For 49 the strongest regular pattern is the double pulse (eighth note).
    offsets=[]
    for k in range(0,beats,8):
        subset=(raw>=k)&(raw<k+8)
        unit=np.exp(2j*np.pi*harmonic*timing[subset])
        onset=(unit*energy[:,subset]).sum()
        offsets.append(np.angle(onset)/(2*np.pi*harmonic))
    return dict(phrases=len(offsets),median_abs_beats=round(float(np.median(np.abs(offsets))),6),
                peak_abs_beats=round(float(np.max(np.abs(offsets))),6),
                measured_offsets=[round(float(v),6) for v in offsets])


def inspect(version):
    data=(T/version/'project/motion/events/beat.gd').read_bytes()
    script=data.decode()
    digest=hashlib.sha256(data).hexdigest()
    manifest=Path(__file__).resolve().parents[1]/version/'manifest.json'
    assert digest == json.loads(manifest.read_bytes())['files']['motion/events/beat.gd']
    points=np.array([float(x) for x in script.split('DRIFT_49 := [')[1].split(']')[0].strip(' \n,').split(',')])
    assert len(points)==32 and np.array_equal(points[:2],points[-2:])
    assert 'at * (140./60.) + .040' in script and '10./5.7266875' in script
    assert '240./137.7451875' in script and '10. + beat - drift' in script
    result={}
    for name,total,hz in [('bgm52',144,1),('bgm49a',10,2),('bgm49b',240,2)]:
        x=tempo.load(name)
        seconds=len(x)/16000
        onset=tempo.attacks(x)
        # FFT centre of the later frame, since attack = max(0, level[i+1]-level[i]).
        clock=np.arange(onset.shape[1])*.005+.021
        base=clock/seconds*total
        if name=='bgm52':
            calibrated=clock*140./60.+.040
            assert abs(seconds*140./60.-144.)<.0001
        elif name=='bgm49a':
            calibrated=clock*10./5.7266875
            assert seconds==5.7266875
        else:
            assert seconds==137.7451875
            calibrated=base-np.interp(base,np.arange(-4,245,8),points)
        before=error(base,base,onset,total,hz)
        after=error(base,calibrated,onset,total,hz)
        result[name]=dict(seconds=seconds,pulses_per_beat=hz,beats=total,
                          fft=tempo.candidates(onset),uniform=before,calibrated=after)
        print(name,seconds,hz,before['median_abs_beats'],after['median_abs_beats'])
    return dict(source_sha256=digest,version=version,tracks=result)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('version')
    cli.add_argument('--emit',action='store_true')
    args=cli.parse_args()
    assert re.fullmatch('r[0-9]{2}',args.version)
    payload=inspect(args.version)
    if args.emit:
        out=T/'checks'/('pulse-'+args.version+'.json')
        body=(json.dumps(payload,sort_keys=True,indent=2)+'\n').encode()
        out.parent.mkdir(parents=True,exist_ok=True)
        if not out.exists():
            with out.open('xb') as file:file.write(body)
        assert out.read_bytes()==body
