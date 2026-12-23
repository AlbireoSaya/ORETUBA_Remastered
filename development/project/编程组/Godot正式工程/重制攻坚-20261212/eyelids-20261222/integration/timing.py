"""Build the optional r05 clock overlay from the exact r04 payload. No engine launch."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as b
import tiles
from assemble import changed

PREVIOUS = 'r04'
CURRENT = 'r05'
MANIFEST = '2c9909797468738bd8b4fbdc8566a10bf628b80786f6f6a103ff027633215610'
PACK = 'eeb2a5356b210dd34303a928f03ec21389eb4bd2d78bf4d4d1a8b8ac9988b87d'
RELEASE = '31535fa467a39ccbd9ccec3246509474558c0f9e96a81bed8c77756b5455ab79'
PARENT = b.ROOT / '临时/Wingless-Eyelids-20261222/release/blink04'
SERVICE = 'motion/events.gd'
SURFACE = b.PREFIX + 'surface.gd'
CONTRACT = b.PREFIX + 'contract.gd'
INPUT = {
    SERVICE: '2b30b49c5d1a7d6150873039a0b936d295df019d6b1ef97f76c0df5ab2c64d48',
    SURFACE: '72d9783ca4c863d27eee0465965c6c001f6d53748cc4043c9861ee7f9277eddf',
    CONTRACT: '0c3dce62cd73c913d8b158a26209875487eabd26c62c3495d40f268efc45693e',
}
# Each edit is an insertion. The service keeps advancing the actor's one clock
# exactly as before, including its 0.1 s clamp, ambient accumulator and pauses.
SERVICE_INSERTS = [
    (b'var _period := 1.0 / 24.0\n', b'var _sample_lids := false\n'),
    (b'\t_period = 1.0 / clampi(int(policy.get("ambient_hz",24)),12,30)\n',
     b'\t_sample_lids = _enabled and policy.get("mode") in ["standard","high"]\n'),
    (b'\t\t\trecord.time += step\n\t\t\tif not tick:\n',
     b'\t\t\t\tif _sample_lids and record.entry.mode=="motion" and not record.state.has("closure") and not record.state.get("original",false):\n'
     b'\t\t\t\t\tlayer.sample_lids(record.time)\n'),
]


def pinned(path, digest):
    raw = path.read_bytes()
    assert b.sha(raw) == digest, path
    return raw


def predecessor():
    b.verify_installed()
    from pck40 import parse
    folder = b.HERE / PREVIOUS
    meta = json.loads(pinned(folder/'manifest.json', MANIFEST))
    info = json.loads(pinned(folder/'delta.json', meta['delta_sha256']))
    receipt = json.loads(pinned(PARENT/'delta.json', RELEASE))
    assert receipt['pck'] == PACK and receipt['manifest'] == MANIFEST
    assert meta['base'] == info['base'] == receipt['base'] == b.PIN
    assert meta['version'] == info['version'] == PREVIOUS
    members = parse(pinned(PARENT/'Wingless.pck', PACK))
    assert len(members) == 887 and meta['files'].keys() == receipt['overlay'].keys()
    data = {}
    for name, signature in meta['files'].items():
        data[name] = pinned(folder/'project'/name, signature)
        assert data[name] == members[name]
    assert len(data) == 8 and SERVICE not in data
    for name, digest in INPUT.items():
        assert b.sha(members[name]) == digest, name
    assert b.sha(members[SERVICE]).encode() not in b''.join(v for k, v in members.items() if k.endswith('.gd'))
    return meta, info, data | {SERVICE: members[SERVICE]}


def subscripts(before):
    for name, digest in INPUT.items():
        assert b.sha(before[name]) == digest, name
    service = before[SERVICE]
    for marker, piece in SERVICE_INSERTS:
        assert service.count(marker) == 1 and piece not in service
        service = service.replace(marker, marker + piece)
    original = before[SURFACE]
    block = (b.HERE / 'lids.gdpart').read_bytes().replace(b'\r\n', b'\n').rstrip() + b'\n\n'
    # Pin the float arithmetic and reuse the same smoothstep function on both paths.
    for line in (b'var phase := float(p.phase)', b'var interval := 4.83+phase*.91+.33*float(i%3)',
                 b'var age := fposmod(t-1.02-1.16*i-phase*.37,interval*2.)'):
        assert original.count(line) == 1 and block.count(line) == 1
    assert b'maxf(_lid(t-manual),maxf(_lid(age),_lid(age-interval+.42)))' in original
    assert b'var second := age-interval+.42' in block and b'pose.w = maxf(_lid(age),_lid(second))' in block
    marker = b'func details() -> Dictionary:\n'
    assert original.count(marker) == 1 and b'func sample_lids' not in original
    surface = original.replace(marker, block + marker)
    contract = before[CONTRACT]
    old = b.sha(original).encode()
    new = b.sha(surface).encode()
    assert contract.count(old) == 1 and b'const SURFACE := "' + old + b'"' in contract
    after = before | {SERVICE: service, SURFACE: surface, CONTRACT: contract.replace(old, new)}
    # Undo only the specific additions. Every original byte, including the complete
    # apply_frame, gallery/story authorization and fallback branches, must remain.
    restored = service
    for head, piece in reversed(SERVICE_INSERTS):
        assert restored.count(head + piece) == 1
        restored = restored.replace(head + piece, head)
    assert restored == before[SERVICE] and surface.replace(block, b'') == original
    assert after[CONTRACT].replace(new, old) == contract
    assert {n for n in after if after[n] != before[n]} == INPUT.keys()
    return after


def scope(before, after):
    cards = [b.cards[k] for k in b.active]
    counts = Counter(sum(bool(p.get('eyes')) for p in c['people']) for c in cards)
    assert counts == {1:169, 2:39, 3:1, 4:2}
    assert all(isinstance(p.get('eyes', []), list) for c in cards for p in c['people'])
    materials = sorted({path for r in b.grows + b.srows for path in r['programs']})
    assert materials == ['basic', 'custom', 'paired', 'paper', 'soft_lids']
    return dict(base_pck=PACK, base_release_delta=RELEASE, files={
        key: dict(before=b.sha(before[key]), after=b.sha(after[key])) for key in INPUT},
        mode=['standard', 'high'], entry='motion', only_between_ambient_ticks=True,
        clock='record.time', body_clock='record.state.t', eye_owners_by_card_count=counts,
        materials=materials, gallery_slots=sorted(r['slot'] for r in b.grows),
        story_uses=sorted(r['use_id'] for r in b.srows), cards=sorted(b.active))


def build(emit=False):
    meta, info, before = predecessor()
    after = subscripts(before)
    timing = scope(before, after)
    incremental = changed(info['signatures'], info['signatures'])
    assert not any(incremental.values())
    delta = info | dict(version=CURRENT, previous=PREVIOUS, previous_manifest=MANIFEST,
                        incremental=incremental, timing=timing)
    sources = meta['sources'] | {'integration/' + k: b.sha((b.HERE / k).read_bytes())
                                 for k in ['timing.py', 'lids.gdpart']}
    for key, signature in sources.items():
        pinned(b.HERE.parent / key, signature)
    manifest = meta | dict(version=CURRENT, delta_sha256=b.sha(b.pack(delta)), sources=sources,
                           files={n:b.sha(blob) for n, blob in after.items()})
    out = b.HERE / CURRENT
    tiles.reuse_binary(out, PREVIOUS, after[b.PREFIX+'iris.bin'], emit)
    expected = {out / 'project' / n: blob for n, blob in after.items()}
    expected[out / 'delta.json'] = b.pack(delta)
    expected[out / 'manifest.json'] = b.pack(manifest)
    for path, blob in expected.items():
        b.save(path, blob, emit)
    assert set(p for p in out.rglob('*') if p.is_file()) == expected.keys()
    print(CURRENT, 'manifest', b.sha(b.pack(manifest)), 'delta', manifest['delta_sha256'])
    print(timing['files'])
    print('No geometry change. Eligible gallery, story, cards:',
          len(timing['gallery_slots']), len(timing['story_uses']), len(timing['cards']))
    return manifest


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--emit', action='store_true')
    build(**vars(ap.parse_args()))
