"""Read-only check of the r1h -> r1i actor overlay and the private-engine comparison."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1]
T = P.parents[5] / '临时/Wingless-FullMotion-20261219'
# Only these five files may be projected. All paths are relative to res://.
PINS = {
    'motion/actors/drawing.gd': (
        'a01ff306ce3bcb922c5d48818a95c2eba36b3698918d26873a9e32f706faff32',
        '02883eb6e71688ffc08e1731bce22bfc7408b11f49dcfb531f572697fd0193b2'),
    'motion/actors/slot.gd': (
        '8ccdd5e8217d1e977b0479675fdd58fb4d99df5ff983bce29dae8a88c81a26c8',
        '50d2d4668b1f0bced455899249ad126ca13c3fc071db13dbb1a43f384079df2c'),
    'motion/actors/stage.gd': (
        '57c3531724402d694d592a3312ddd93cd80cd7409e73b42482afd3903ebcff9a',
        'ddc9567a345d4e2fcece9bafe85c5f68e478ea01811568147c1ad42e559cc18e'),
    'motion/gateway/gallery.gd': (
        '8170338f3483e3ac92fc64aae9fd4a6e877a4277289d5a871ed8d094bb73fc70',
        '4a5d98d751f81fd61dff580da815338a1028d0aa5537c93f2cc129e91ac1784d'),
    'motion/actors/forecast.gd': (
        None, '9d2e7b15e9b83e8588e6139c19b7a8eef110bb43bea20802a767f3ec2d406f8d')
}


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _one(text: str, token: str, replacement: str = '') -> str:
    if text.count(token) != 1:
        raise ValueError('Expected a unique branch: ' + token)
    return text.replace(token, replacement)


def _omit_function(text: str, start: str, end: str) -> str:
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError('Unexpected method boundaries')
    return text[:text.index(start)] + text[text.index(end, text.index(start)):]


def _without_prediction(name: str, text: str) -> str:
    # The checked projection is only for direct actors.stage.select callers.
    # No prediction => no forecast instance, no prepared image and no bound rig.
    if name == 'stage.gd':
        text = _one(text, 'const Forecast := preload("res://motion/actors/forecast.gd")\n')
        text = _one(text, 'var _forecast: Forecast\n')
        text = _one(text, '\tvar prepared := {}\n\tif slot == 0 and _forecast:\n'
                    '\t\tif not immediate:\n\t\t\tprepared = _forecast.take(row, data.get("body", {}))\n'
                    '\t\t_drop_forecast()\n\tcurrent.request(row, data, immediate, prepared)',
                    '\tcurrent.request(row, data, immediate)')
        text = _omit_function(text, 'func prepare_pose(', 'func clear_slot(')
        text = _one(text, '\tif slot == 0:\n\t\t_drop_forecast()\n')
    elif name == 'slot.gd':
        text = _one(text, ', prepared := {}')
        text = _one(text, ', prepared.get("image")')
        text = _one(text, ', prepared.get("rig")')
        text = _one(text, ', bound: Body')
        text = _one(text, 'return bound if bound else Body.new(item.body)', 'return Body.new(item.body)')
    elif name == 'drawing.gd':
        text = _one(text, ', prepared: Image = null')
        text = _one(text, '_compose(row, prepared)', '_compose(row)')
        text = _one(text, ', prepared: Image')
        text = _one(text, 'ImageTexture.create_from_image(prepared) if flat and prepared else ')
    elif name == 'gallery.gd':
        # Verify the browser edit is confined to offering a prediction. This
        # does not certify the enabled path, which has separate engine tests.
        text = _one(text, 'var _forecast_key := ""\nvar _forecast_id := ""\nvar _settled := 0.0\n')
        text = _one(text, '\t_forecast_key = ""\n\t_forecast_id = ""\n')
        text = _omit_function(text, 'func _predict(', 'func tick(')
        text = _one(text, '\t_predict(delta)\n')
    else:
        raise ValueError(name)
    return text


def check_same() -> dict:
    """Check production bytes first, then the specialized no-forecast branch."""
    before, after, projected = {}, {}, {}
    for name, (old, new) in PINS.items():
        data = (P / 'project' / name).read_bytes()
        if _sha(data) != new:
            raise ValueError('Unverified source ' + name)
        before[name], after[name] = old, new
        if old is None:
            continue
        text = _without_prediction(Path(name).name, data.decode('utf-8'))
        projected[name] = _sha(text.encode('utf-8'))
        if projected[name] != old:
            raise ValueError('Changed ordinary load ' + name)
    return dict(before=before, after=after, projected=projected, dormant='motion/actors/forecast.gd')


def check_frames() -> dict:
    """Recheck the controller's stored whole-frame hashes and release receipts."""
    src = check_same()
    run = T / 'release/predict02'

    def read(filename):
        return json.loads((run / filename).read_text(encoding='utf-8'))

    actual, launch, result, probe = (read(x + '.json') for x in ('actual', 'launch', 'result', 'probe'))
    helper = read('helpers.json')['prefetch/exercise.gd']
    if not (helper == _sha((T / 'actors/prefetch/exercise.gd').read_bytes()) ==
            'd38516c293bb28a1477c23176e549efb0caea3e1acac705dd0c6912052f268d5'):
        raise ValueError('Changed probe')
    term = result['terminal']
    if not (actual['composition'] == _sha((run / 'combined.json').read_bytes())
            and launch['before'] == result['after'] and result['source_unchanged']
            and all(result['after'].get(k) == v for k, v in src['after'].items())
            and not result['errors'] and not term['errors'] and not probe['errors']
            and term['desktop_mode'] == 'private' and term['returncode'] == 0
            and not term['timed_out'] and term['cleanup_ok'] and term['desktop_closed']):
        raise ValueError('Invalid engine receipt')
    test = probe['details']['prefetch']
    if not (test['ok'] and not test['errors'] and test['quit_active'] and test['reused_toggles'] == 3
            and [g['key'] for g in test['gallery'] if g['used']] == ['Tab', 'A']
            and len(test['retire']) == 3 and all(r['outstanding'] and r['freed'] for r in test['retire'])):
        raise ValueError('Lifecycle checks failed')
    expected = [('asu02', 'asu02a'), ('asu02a', 'asu02b'), ('ai_01', 'ai_01a'),
                ('ai_01', 'ai_01d'), ('asu02', 'asu02d')]
    if len(test['pairs']) != len(expected):
        raise ValueError('Missing cases')
    comparisons = []
    for (old, new), row in zip(expected, test['pairs']):
        cold, hit = row['plain'], row['forecast']
        if not (cold['old_id'] == 'portrait:' + old and cold['new_id'] == 'portrait:' + new
                and cold['hold'] != cold['cut'] and cold['vertices'] > 0
                and all(len(bytes.fromhex(cold[k])) == 32 for k in ('hold', 'cut'))
                and all(cold[k] == hit[k] for k in ('hold', 'cut', 'old_id', 'new_id', 'face', 'vertices'))):
            raise ValueError('Frame or pose mismatch ' + new)
        comparisons.append(dict(source=old, target=new, frame8=cold['hold'], frame9=cold['cut'],
                                normal_us=cold['dispatch_us'], hit_us=hit['dispatch_us']))
    return dict(projection=src, comparisons=comparisons, retire=test['retire'], miss_us=test['miss_us'],
                helper=helper, receipt=_sha((run / 'probe.json').read_bytes()))


if __name__ == '__main__':
    print(json.dumps(check_frames(), indent=2))
