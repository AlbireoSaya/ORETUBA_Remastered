"""Freeze an isolated, actually exercised eye combination for continuous QA."""
import re,sys,contextlib
from eye_revision import verify_kur, EXTENDED, INDEX_KEY, KUR3, COMBO, ROOT_EYE, replace, dispatch
from lid_series import ROSTER, emit, labels, lock, confirm
from overlay import U, SD, project_source, sha, read, physical
SOURCE=ROSTER/'all-eyes.trial.json'
def get_trial(label,receipt):
    directory=U/label
    assert re.fullmatch(r'blinkwide[0-9]{2,3}',label)
    assert sha(directory/'result.json')==receipt
    result=read(directory/'result.json')
    assert result['terminal']['returncode']==0 and result['terminal']['cleanup_ok']
    assert result['source_unchanged'] and not result['errors']
    args=read(directory/'actual.json')
    assert args['helpers']['tests/landmarks.gd']==sha(SD/'tests/landmarks.gd')
    assert args['helpers']['inspection/eyes/inspector.gd']==sha(SD/'inspection/eyes/inspector.gd')
    source=result['after']
    assert len(source)==345 and source[INDEX_KEY]==KUR3
    trial=args['overlay']['trial']
    permitted={INDEX_KEY}|{'motion/faces/'+name for name in EXTENDED}
    assert set(trial)==permitted
    assert all(source[k]==v['after'] for k,v in trial.items())
    return source,trial
@contextlib.contextmanager
def combination(label,pin):
    folder,targets=verify_kur()
    assert set(targets)==set(read(ROSTER/'blinkkur.json'))
    expected,trial=get_trial(label,pin)
    actual=project_source(COMBO)
    assert set(expected)==set(actual)
    changes={}
    for k in expected:
        if actual[k]==expected[k]:continue
        assert k in trial,k
        assert trial[k]['before']==actual[k]
        file=U/'history'/(expected[k]+(COMBO/k).suffix)
        assert file.resolve()==file and physical(file) and sha(file)==expected[k]
        changes[k]=(file.name,expected[k])
    guard=replace(folder,changes) if changes else contextlib.nullcontext()
    try:
        with guard:
            assert project_source(COMBO)==expected
            yield
    finally:
        assert project_source(COMBO)==actual
def freeze(label,pin):
    with combination(label,pin):
        details=labels(True)
        assert len(details)==10 and details['blinkfinal']['count']==16 and details['blinkextra']['count']==169
        assert sum(x['count'] for x in details.values())==983
        digest=lock(True)
        ref=emit(SOURCE,dict(label=label,pin=pin,inputs=digest,count=983))
        print(digest,ref)
def capture(label,pin):
    assert sha(SOURCE)==pin
    ref=read(SOURCE)
    assert sha(ROSTER/'all-eyes.inputs.json')==ref['inputs']
    jobs=read(ROSTER/'all-eyes.inputs.json')['courses']
    assert label in jobs
    assert sha(ROSTER/(label+'.inputs.json'))==jobs[label]['inputs']
    with combination(ref['label'],ref['pin']):
        assert lock(True)==ref['inputs']
        dispatch(label,'landmarks,naturaleyes,target')
        confirm(label)
if __name__=='__main__':
    {'freeze':freeze,'capture':capture}[sys.argv[1]](*sys.argv[2:])

