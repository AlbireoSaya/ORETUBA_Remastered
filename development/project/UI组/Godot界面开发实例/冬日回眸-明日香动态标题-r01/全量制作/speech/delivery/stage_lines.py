"""Isolated paired lid tests for the title and classroom, with no in-place changes."""
from trial import *
ORIGINAL={
 'routes/eyes/lid.gdshader':'16e0cfdad0e805006df6caa5d356ce45914fcdbd52a1bc0e1073597c76aa479f',
 'actor/face/portrait.gdshader':'f54c9f9f25a89e895413ceb959b78b149bff4472408e5ddee7a43c381ff49845',
}
def run(label,version,title,classroom,probe):
    assert re.fullmatch('stageblink[0-9]+',label) and re.fullmatch('r[0-9]+',version)
    directory=U.parent/'inspection/stage/blink-lines'/version
    assert directory.resolve()==directory
    short=label=='stageblink11' and version=='r11'
    assert sha(directory/'continuous.gd' if short else SD/'inspection/stage/blink-lines/continuous.gd')==probe
    assert all(sha(COMBO/k)==v for k,v in ORIGINAL.items())
    changes={}
    for k,signed in zip(ORIGINAL,(title,classroom),strict=True):
        src=(directory.parent/'r10' if short and k=='actor/face/portrait.gdshader' else directory)/k
        if short and k=='actor/face/portrait.gdshader':
            assert signed=='60f8dd83ccdb4bfda25d153cb881d6999eeafc45a8f67954de63aa746c2b9952'
        assert physical(src) and src.resolve()==src and sha(src)==signed
        local=U/'history'/(signed+src.suffix)
        assert local.resolve()==local
        if not local.exists():put(local,src.read_bytes())
        assert physical(local) and sha(local)==signed
        changes[k]=(local.name,signed)
    with replace(directory,changes):dispatch(label,'stageblink,stagemiy' if short else 'stageblink')
    assert all(sha(COMBO/k)==v for k,v in ORIGINAL.items())
if __name__=='__main__':run(*sys.argv[1:])

