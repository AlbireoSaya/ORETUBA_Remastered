"""Build or verify a cumulative overlay on the exact eyelids07 base."""
import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as b
import scope
import tiles

PROGRAMS = {f[:-9] for f in b.files if f.endswith('.gdshader')}
SLOTS = {v['slot'] for v in b.grows + b.srows} | {0}


def release(s):
    if not re.fullmatch('r[0-9]{2}', s):
        raise ValueError(s)
    return s


def assembly(srcs):
    data = b.files.copy()
    edits = defaultdict(list)
    claimed = defaultdict(set)
    sources = {}
    owners = defaultdict(set)
    for owner, revision in srcs.items():
        folder = b.HERE.parent / owner / revision
        source = folder / 'edits.json'
        if not source.exists():
            assert (folder / 'patch.json').exists()
            continue
        sources[source.relative_to(b.HERE.parent).as_posix()] = b.sha(source.read_bytes())
        for change in b.load(source):
            slots = set(change['slots'])
            assert slots and slots <= SLOTS - {0}
            for slot in slots:
                owners[slot].add(owner)
            for name in change['files']:
                program = name.removesuffix('.gdshader')
                assert program in PROGRAMS and name == program + '.gdshader'
                blob = data[name]
                old, new = (change[z].encode() for z in ['before', 'after'])
                assert old and old != new and blob.count(old) == 1, (owner, name, old[:120])
                at = blob.index(old)
                edits[name].append((at, at + len(old), new, owner))
                claimed[program].update(slots)
    report = tiles.apply(data, srcs, owners, sources)
    assert edits or report
    proofs = {}
    for name, pieces in sorted(edits.items()):
        program = name.removesuffix('.gdshader')
        chunks = []
        cursor = 0
        for start, end, body, owner in sorted(pieces):
            assert cursor <= start, (name, 'overlap', owner)
            chunks.extend((data[name][cursor:start], body))
            cursor = end
        chunks.append(data[name][cursor:])
        data[name] = b''.join(chunks)
        assert len(data[name]) < 1048576
        effective = scope.signatures(program, b.files[name], data[name], SLOTS)
        assert effective.keys() == claimed[program], (program, sorted(effective.keys() ^ claimed[program]))
        proofs[program] = {str(slot): digest for slot, digest in effective.items()}
        before, after = b.sha(b.files[name]).encode(), b.sha(data[name]).encode()
        target = 'contract.gd' if program == 'paper' else 'surface.gd'
        assert data[target].count(before) == 1 and after not in data[target]
        data[target] = data[target].replace(before, after)
    if data['surface.gd'] != b.files['surface.gd']:
        old_hash = b.sha(b.files['surface.gd']).encode()
        assert data['contract.gd'].count(old_hash) == 1
        data['contract.gd'] = data['contract.gd'].replace(old_hash, b.sha(data['surface.gd']).encode())
    for row in b.grows + b.srows:
        if any(row['slot'] in claimed[pg] for pg in row['programs']):
            for pg in row['programs']:
                assert row['slot'] in claimed[pg], (row['slot'], row['card'], pg, 'missing reachable path')
    if report:
        proofs['atlas'] = {k: v['digest'] for k, v in report.items()}
    verify(data, report)
    return data, sources, {str(k): sorted(v) for k, v in owners.items()}, proofs, report


def verify(data, report):
    # The only binding changes are literal checksums. Restore them and require
    # byte identity, including body motion, iris coordinates, and the uses list.
    assert data.keys() == b.files.keys()
    tiles.verify(data, report)
    controller = data['surface.gd']
    contract = data['contract.gd']
    for name in ('surface.gd', 'links.json', 'index.json', 'lids.json', 'paper.gdshader'):
        current = b.sha(data[name]).encode()
        assert contract.count(current) == 1
        contract = contract.replace(current, b.sha(b.files[name]).encode())
    for pg in PROGRAMS - {'paper'}:
        name = pg + '.gdshader'
        current = b.sha(data[name]).encode()
        assert controller.count(current) == 1
        controller = controller.replace(current, b.sha(b.files[name]).encode())
    assert controller == b.files['surface.gd']
    assert contract == b.files['contract.gd']


def changed(proofs, earlier):
    def differs(row):
        slot = str(row['slot'])
        key = row['card']
        if proofs.get('atlas', {}).get(key) != earlier.get('atlas', {}).get(key):
            return True
        return any(proofs.get(pg, {}).get(slot) != earlier.get(pg, {}).get(slot) for pg in row['programs'])
    g = sorted((r for r in b.grows if differs(r)), key=lambda x: x['slot'])
    s = sorted((r for r in b.srows if differs(r)), key=lambda x: x['use_id'])
    return dict(slots=sorted({r['slot'] for r in g + s}), gallery=g, story=s,
                cards=sorted({r['card'] for r in g + s}), story_cards=sorted({r['card'] for r in s}),
                uses=[r['use_id'] for r in s])


def run(version, skin, detail, previous, emit):
    revisions = dict(skin=skin, detail=detail)
    b.verify_installed()
    data, sources, owners, proofs, report = assembly(revisions)
    baseline = changed(proofs, {})
    assert baseline['slots'] == sorted(map(int, owners))
    assert set(baseline['slots']) <= b.flagged | b.plot_flags
    old = {}
    old_pin = b.OLD_MANIFEST
    if previous:
        assert previous < version
        last = b.HERE / previous
        old_pin = b.sha((last / 'manifest.json').read_bytes())
        old_manifest = b.load(last / 'manifest.json')
        assert old_manifest['base'] == b.PIN and old_manifest['version'] == previous
        assert b.sha((last / 'delta.json').read_bytes()) == old_manifest['delta_sha256']
        old = b.load(last / 'delta.json')['signatures']
    if version == 'r01':
        assert not previous and set(baseline['slots']) == b.PILOT
        assert baseline['uses'] == [29837, 63538, 84591, 84598, 703577]
    incremental = changed(proofs, old)
    delta = dict(version=version, base=b.PIN, previous=previous or 'eyelids07', previous_manifest=old_pin,
                 owners=owners, signatures=proofs, incremental=incremental, **baseline)
    if report:
        delta['panels'] = report
    payload = {b.PREFIX + n: blob for n, blob in data.items() if blob != b.files[n]}
    manifest = {k: b.meta[k] for k in ('gallery', 'story', 'motion_cards', 'patched', 'remaining')}
    manifest.update(version=version, base=b.PIN, base_manifest=b.OLD_MANIFEST, sources=sources,
                    delta_sha256=b.sha(b.pack(delta)), files={n: b.sha(x) for n, x in payload.items()})
    out = b.HERE / version
    tiles.reuse_binary(out, previous, payload.get(b.PREFIX + 'iris.bin'), emit)
    expected = {out / 'project' / n: blob for n, blob in payload.items()}
    expected[out / 'delta.json'] = b.pack(delta)
    expected[out / 'manifest.json'] = b.pack(manifest)
    for path, blob in expected.items():
        b.save(path, blob, emit)
    assert set(p for p in out.rglob('*') if p.is_file()) == expected.keys()
    print(version, b.sha(b.pack(manifest)), 'base', b.PIN)
    print('Changed payload', [p.split('/')[-1] for p in payload], sum(map(len, payload.values())), 'bytes')
    print('Cumulative:', len(baseline['gallery']), 'gallery,', len(baseline['story']), 'story uses,', len(baseline['cards']), 'cards')
    print('Increment:', incremental['slots'], incremental['uses'])
    print('Changes by program and atlas', {pg: len(program) for pg, program in proofs.items()})
    return manifest


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for arg in ('version', 'skin', 'detail'):
        ap.add_argument(arg, type=release)
    ap.add_argument('--previous', type=release)
    ap.add_argument('--emit', action='store_true')
    run(**vars(ap.parse_args()))
