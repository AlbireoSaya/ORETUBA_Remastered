"""Combine fixed-size per-card RGBA edits without touching unrelated iris panels."""
import json
from collections import defaultdict

import baseline as b


def merge_pixel_edits(original, edits):
    touched = {}
    assert len(original) % 4 == 0
    for owner, panel in edits:
        assert len(panel) == len(original)
        for p in range(0, len(original), 4):
            rgba = panel[p:p + 4]
            if rgba == original[p:p + 4]:
                continue
            previous = touched.setdefault(p, (owner, rgba))
            assert previous[1] == rgba, ('Conflicting pixel', p // 4, previous[0], owner)
    merged = bytearray(original)
    for p, (_, rgba) in touched.items():
        merged[p:p + 4] = rgba
    return bytes(merged), sorted(touched)


def changes(original, current, positions, metadata):
    x0, y0, width, _ = metadata['region']
    xs = [x0 + (p // 4) % width for p in positions]
    ys = [y0 + (p // 4) // width for p in positions]
    channels = [sum(original[p + i] != current[p + i] for p in positions) for i in range(4)]
    return dict(pixels=len(positions), channels_rgba=channels, bytes=sum(channels),
                bounds_xyxy_exclusive=[min(xs), min(ys), max(xs) + 1, max(ys) + 1])


def apply(data, revisions, owners, sources):
    groups = defaultdict(list)
    for owner, rev in revisions.items():
        folder = b.HERE.parent / owner / rev
        path = folder / 'patch.json'
        binary = folder / 'project' / b.PREFIX / 'iris.bin'
        if not path.exists():
            assert not binary.exists(), 'Panel file lacks a description'
            continue
        patches = b.load(path)
        buf = binary.read_bytes()
        for item in (path, binary):
            sources[item.relative_to(b.HERE.parent).as_posix()] = b.sha(item.read_bytes())
        assert patches
        b.verify_atlas(buf, {key: {'iris_patch': p} for key, p in patches.items()})
        for key, proof in patches.items():
            assert key in b.active
            card = b.cards[key]
            original = card['iris_patch']
            comparable = lambda v: {k: a for k, a in v.items() if k not in ('digest', 'offset')}
            assert comparable(original) == comparable(proof), ('unexpected crop change', key)
            assert original['digest'] != proof['digest']
            groups[key].append((owner, b.atlas_slice(buf, proof)))
            owners[card['iris_slot']].add(owner)
    if not groups:
        return {}
    atlas = bytearray(b.files['iris.bin'])
    index = json.loads(data['index.json'])
    lids = json.loads(data['lids.json'])
    all_cards = index['items'] | lids
    report = {}
    for key, edits in sorted(groups.items()):
        card = all_cards[key]
        proof = card['iris_patch']
        old = b.atlas_slice(b.files['iris.bin'], proof)
        merged, touched = merge_pixel_edits(old, edits)
        assert touched
        start = proof['offset']
        # A shared region can only change when all references request the
        # same panel. The audit below rejects any unrequested alias change.
        atlas[start:start + len(merged)] = merged
        before = proof['digest']
        proof['digest'] = b.sha(merged)
        report[key] = dict(slot=card['iris_slot'], owners=sorted(o for o, _ in edits),
                           old_digest=before, digest=proof['digest'], offset=start,
                           **changes(old, merged, touched, proof))
    assert b.verify_atlas(atlas, all_cards) == 184
    data['iris.bin'] = bytes(atlas)
    for name, obj in [('index.json', index), ('lids.json', lids)]:
        data[name] = b.pack(obj)
        assert len(data[name]) <= 1048576
        if data[name] != b.files[name]:
            old_hash = b.sha(b.files[name]).encode()
            assert data['contract.gd'].count(old_hash) == 1
            data['contract.gd'] = data['contract.gd'].replace(old_hash, b.sha(data[name]).encode())
    return report


def verify(data, report):
    assert data['links.json'] == b.files['links.json']
    if not report:
        for n in ('index.json', 'lids.json', 'iris.bin'):
            assert data[n] == b.files[n]
        return
    assert len(data['iris.bin']) == len(b.files['iris.bin'])
    index, lids = (json.loads(data[f]) for f in ('index.json', 'lids.json'))
    combined = index['items'] | lids
    assert b.verify_atlas(data['iris.bin'], combined) == 184
    for key, stats in report.items():
        proof = combined[key]['iris_patch']
        assert proof['digest'] == stats['digest']
        proof['digest'] = stats['old_digest']
    assert b.pack(index) == b.files['index.json'] and b.pack(lids) == b.files['lids.json']
    # Every byte is covered by a panel. Exact equality of the untouched
    # digests and positions protects both unique and shared regions.


def reuse_binary(out, previous, payload, emit):
    if not previous or not emit or not payload:
        return
    old = b.HERE / previous / 'project' / b.PREFIX / 'iris.bin'
    dest = out / 'project' / b.PREFIX / 'iris.bin'
    if not dest.exists() and old.exists() and old.read_bytes() == payload:
        # Both are immutable outputs of this writer in this round. Never
        # link to an installed or historical pack, or to an input tile.
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.hardlink_to(old)
