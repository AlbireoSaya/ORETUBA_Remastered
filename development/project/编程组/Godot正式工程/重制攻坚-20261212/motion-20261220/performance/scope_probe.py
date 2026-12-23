"""Additional probes for candidate-only scope and batching, never in shipping sources."""
import json, re, sys
from diagnose import HERE, BASE, I, sha, HELPERS, wrap, POINTS, EXTRA
from validator_chains import audit, overlay


def instrument(relative: str, data: bytes) -> tuple[bytes, list[str]]:
    value = data.decode('utf8')
    names = list(POINTS.get(relative, ()))
    if relative == 'formal/session.gd' and 'func _project_for_slot(' in value:
        EXTRA['_slot_copy'] = 'ret.get("steps", []).size()'
        names += ['_slot_copy', '_project_for_slot', 'with_slot_projection']
    if relative == 'formal/presentation_catalog.gd' and 'func _batch_order(' in value:
        # Keep a single meter source on the picture store. The outer probe
        # obtains it through its usual reference on the main thread.
        swaps = [
            ('scope.queue = _batch_order(scope)', '''var begin_order := Time.get_ticks_usec()
		scope.queue = _batch_order(scope)
		_pictures._qa_note("hint_order", Time.get_ticks_usec() - begin_order, scope.queue.size())'''),
            ('if not UnifiedPictures.join_preflight_jobs(scope.ready):',
             '''var joined := UnifiedPictures.join_preflight_jobs(scope.ready)
	_pictures._qa_note("group_join" if joined else "group_failed", Time.get_ticks_usec() - begin, scope.ready.size())
	_pictures._qa_note("raster_reservation", 0, reserved)
	if not joined:''')]
        for before, after in swaps:
            assert value.count(before)==1
            value=value.replace(before,after)
        names += ['pictures.hint_order','pictures.group_join','pictures.group_failed','pictures.raster_reservation']
        return value.encode('utf8'), names
    if relative == 'formal/unified_picture_store.gd' and 'func preflight_job(' in value:
        before = 'hold = _single(located, job.image)'
        assert value.count(before)==1
        value = value.replace(before, '''var publish_begin := Time.get_ticks_usec()
			hold = _single(located, job.image)
			_qa_note("worker_upload", Time.get_ticks_usec() - publish_begin, job.bytes)''')
    for name in names:
        value = wrap(value, name)
    if names:
        value += '\n' + HELPERS
    if '"worker_upload"' in value:
        names.append('worker_upload')
    return value.encode('utf8'), names


def build(label: str, experiments: list[str]):
    assert re.fullmatch('profile-test[0-9]+',label)
    assert experiments
    inputs = {}
    for trial in experiments:
        for path, pin in overlay(trial).items():
            assert path not in inputs
            data = (HERE/trial/'project'/path).read_bytes()
            assert sha(data)==pin
            inputs[path] = data
    pins={r['path']:r['sha256'] for r in map(json.loads,(I/'base/members.jsonl').read_text('utf8').splitlines())}
    report = {}
    files = {}
    for path in dict.fromkeys([*POINTS,*inputs]):
        raw=(BASE/path).read_bytes()
        assert sha(raw)==pins[path]
        candidate = inputs.get(path,raw)
        data, probes=instrument(path,candidate)
        files[path]=data
        report[path]={'original':pins[path],'before_trace':sha(candidate),'diagnostic':sha(data),'functions':probes}
    witness=audit({label:{key:sha(data) for key,data in files.items()}})
    assert all(v['experiments'][label]['match'] for v in witness.values())
    folder=HERE/label
    folder.mkdir()
    for path,data in files.items():
        dest=folder/'project'/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(data)
    doc=(json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    (folder/'diagnostic.json').write_bytes(doc)
    print(label,sha(doc),len(report))

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with checks enabled')
    build(sys.argv[1],sys.argv[2:])
