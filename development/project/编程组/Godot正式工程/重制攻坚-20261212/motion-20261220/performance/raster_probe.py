"""Matched baseline and worker diagnostics. Separate file and texture costs.

No timing branch changes a preflight, a returned image, a worker, or the LRU.
All additional state is local to the QA store. The host reads only totals,
never paths, pixels, slots, the live document or call-site identifiers.
"""
from __future__ import annotations
import json, re, sys
from diagnose import BASE, HERE, I, POINTS, sha, wrap
from scope_probe import instrument
from validator_chains import audit, overlay

PIC = 'formal/unified_picture_store.gd'
CAT = 'formal/presentation_catalog.gd'
TOOLS = '''
var _qa_loads := {}
var _qa_uploads := {}


func _qa_hash(path: String, byte_count: int, category: String) -> String:
	var begin := Time.get_ticks_usec()
	var actual := FileAccess.get_sha256(path)
	_qa_note(category, Time.get_ticks_usec() - begin, byte_count)
	return actual


func _qa_send(source: Image, key: String, category: String) -> ImageTexture:
	var begin := Time.get_ticks_usec()
	var uploaded := ImageTexture.create_from_image(source)
	var duration := Time.get_ticks_usec() - begin
	var size := source.get_width() * source.get_height() * 4
	_qa_note(category, duration, size)
	if _qa_uploads.has(key):
		_qa_note("texture_recreate", duration, size)
	elif _qa_uploads.size() < 1024:
		_qa_uploads[key] = true
	return uploaded


func _qa_evict() -> void:
	var key: String = _order.pop_front()
	var bytes := 0
	if _recent.has(key):
		bytes = _recent[key].get_width() * _recent[key].get_height() * 4
	var begin := Time.get_ticks_usec()
	_recent.erase(key)
	_qa_note("strong_erase", Time.get_ticks_usec() - begin, bytes)
'''
MORE = ('_single', '_composition_source', '_existing', '_remember', '_decoded_part', '_locate_object', '_scene_rows')


def swap(data, src, dest):
    assert data.count(src) == 1, (src, data.count(src))
    return data.replace(src, dest)


def picture(raw):
    s = raw.decode('utf8')
    s = swap(s, 'if FileAccess.get_sha256(path) != located.sha256:',
             'if _qa_hash(path, int(located.bytes), "preflight_hash") != located.sha256:')
    s = swap(s, 'if FileAccess.get_sha256(path) != sha:',
             'if _qa_hash(path, actual_length, "first_open_hash") != sha:')
    s = swap(s, 'if _preflight_decoded.has(key):\n\t\treturn true',
             'if _preflight_decoded.has(key):\n\t\t_qa_note("recipe_seen", 0, 0)\n\t\treturn true')
    s = swap(s, '_preflight_decoded[key] = true',
             '_qa_note("recipe_file" if parts.size() == 1 else "recipe_pair", 0, 0)\n\t_preflight_decoded[key] = true')
    s = swap(s, 'var texture := ImageTexture.create_from_image(image)',
             'var texture := _qa_send(image, key, "texture_single")')
    s = swap(s, 'var texture := ImageTexture.create_from_image(target)',
             'var texture := _qa_send(target, key, "texture_composed")')
    s = swap(s, 'var target := source_image.duplicate() as Image if source_image == _composition_base else source_image',
             'var qa_blit := Time.get_ticks_usec()\n\tvar target := source_image.duplicate() as Image if source_image == _composition_base else source_image')
    s = swap(s, 'var texture := _qa_send(target, key, "texture_composed")',
             '_qa_note("compose_pixels", Time.get_ticks_usec() - qa_blit, size.x * size.y)\n\tvar texture := _qa_send(target, key, "texture_composed")')
    s = swap(s, 'var image := published.get_image() if published != null else _decoded_part(part)',
             '''var qa_fetch := Time.get_ticks_usec()
	var image := published.get_image() if published != null else _decoded_part(part)
	_qa_note("base_readback" if published != null else "base_decode", Time.get_ticks_usec() - qa_fetch, int(part.get("bytes", 0)))''')
    s = swap(s, 'var image := _image(part["path"])',
             '''var qa_decode := Time.get_ticks_usec()
	var image := _image(part["path"])
	var qa_elapsed := Time.get_ticks_usec() - qa_decode
	var qa_bytes := int(part.get("bytes", 0))
	_qa_note("source_repeat" if _qa_loads.has(part["path"]) else "source_first", qa_elapsed, qa_bytes)
	if _qa_loads.size() < 1024:
		_qa_loads[part["path"]] = true''')
    s = swap(s, '_recent.erase(_order.pop_front())', '_qa_evict()')
    s = swap(s, 'return _remember(key, texture)\n\n\nfunc _remember(',
             '_qa_note("texture_hit", 0, 0)\n\treturn _remember(key, texture)\n\n\nfunc _remember(')
    s = swap(s, 'var image := decoded\n\tif image == null:',
             'var image := decoded\n\tif image != null:\n\t\t_qa_note("hint_used", 0, 0)\n\tif image == null:')
    for name in MORE:
        s = wrap(s, name)
    s += '\n' + TOOLS
    return s.encode('utf8')


def batching(data):
    s = data.decode('utf8')
    s = swap(s, 'scope.workers = _pictures.preflight_workers()',
             'scope.workers = _pictures.preflight_workers()\n\t_pictures._qa_note("worker_scope", 0, scope.workers)')
    s = swap(s, 'var hint := _pictures.preflight_job(selected)',
             'var qa_hint := Time.get_ticks_usec()\n\tvar hint := _pictures.preflight_job(selected)\n\t_pictures._qa_note("hint_check", Time.get_ticks_usec() - qa_hint, 0 if hint == null else 1)')
    s = swap(s, 'if scope.at >= scope.queue.size() or scope.queue[scope.at].sha != sha:\n\t\tscope.workers = 0',
             'if scope.at >= scope.queue.size() or scope.queue[scope.at].sha != sha:\n\t\t_pictures._qa_note("out_of_order", 0, scope.at)\n\t\tscope.workers = 0')
    s = swap(s, 'if scope.ready.size() < 2:\n\t\tscope.ready.clear()',
             'if scope.ready.size() < 2:\n\t\t_pictures._qa_note("small_batch", 0, scope.ready.size())\n\t\tscope.ready.clear()')
    s = swap(s, 'elif Time.get_ticks_usec() - begin > 450000:\n\t\tscope.workers = 0',
             'elif Time.get_ticks_usec() - begin > 450000:\n\t\t_pictures._qa_note("slow_batch", 0, scope.at)\n\t\tscope.workers = 0')
    return s.encode('utf8')


def build(label, trial):
    assert __debug__ and sys.dont_write_bytecode and HERE.drive.upper() == 'X:'
    assert re.fullmatch('profile-(base|test)[0-9]+',label)
    assert bool(trial) == label.startswith('profile-test')
    inputs = overlay(trial) if trial else {}
    pins = {r['path']:r['sha256'] for r in map(json.loads,(I/'base/members.jsonl').read_text('utf8').splitlines())}
    report = {}
    files = {}
    for path in dict.fromkeys([*POINTS,*inputs]):
        original = (BASE/path).read_bytes()
        assert sha(original) == pins[path]
        candidate = (HERE/trial/'project'/path).read_bytes() if path in inputs else original
        assert sha(candidate) == inputs.get(path, pins[path])
        raw, probes = instrument(path,candidate)
        if path == PIC:
            raw = picture(raw)
            probes += [*MORE, 'preflight_hash', 'first_open_hash', 'texture_single', 'texture_composed',
                       'texture_recreate', 'recipe_seen', 'recipe_file', 'recipe_pair', 'compose_pixels',
                       'base_readback', 'base_decode', 'texture_hit', 'source_first', 'source_repeat', 'strong_erase', 'hint_used']
        if path == CAT and 'func _batch_order(' in raw.decode('utf8'):
            raw = batching(raw)
            probes += ['worker_scope', 'hint_check', 'out_of_order', 'small_batch', 'slow_batch']
        files[path] = raw
        report[path] = {'original':pins[path], 'before_trace':sha(candidate), 'diagnostic':sha(raw), 'functions':probes}
    chains = audit({label:{key:sha(data) for key,data in files.items()}})
    assert all(v['experiments'][label]['match'] for v in chains.values())
    folder = HERE/label
    folder.mkdir()
    for path, data in files.items():
        dest = folder/'project'/path
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as f:
            f.write(data)
    doc = (json.dumps(report,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    with (folder/'diagnostic.json').open('xb') as f:
        f.write(doc)
    print(label, sha(doc), len(report))


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2] if len(sys.argv)>2 else '')
