"""Reuse the verified merge logic. Binary inputs and project files live on E:."""
import json
from collections import defaultdict

import baseline as b

original = b.reuse('tiles','6a40ab3bf76d6616e67c7f4696fa30ddea720392377f602db54c4189b1e13548')
assert original.b is b
merge_pixel_edits = original.merge_pixel_edits
verify = original.verify


def apply(data, revisions, owners, sources):
    groups = defaultdict(list)
    for owner, version in revisions.items():
        rel = f'{owner}/{version}/'
        manifest = b.HERE.parent / rel / 'patch.json'
        binary = b.T / rel / 'project' / b.PREFIX / 'iris.bin'
        if not manifest.exists():
            assert not binary.exists()
            continue
        assert manifest.resolve()==manifest and binary.resolve()==binary
        entries = b.load(manifest)
        raw = binary.read_bytes()
        assert entries and raw
        sources[rel+'patch.json'] = b.sha(manifest.read_bytes())
        sources[rel+'project/'+b.PREFIX+'iris.bin'] = b.sha(raw)
        b.verify_atlas(raw, {k:{'iris_patch':p} for k,p in entries.items()})
        for key, meta in entries.items():
            assert key in b.active
            card = b.cards[key]
            old = card['iris_patch']
            assert old | {'digest':meta['digest'], 'offset':meta['offset']} == meta
            assert old['digest'] != meta['digest']
            groups[key].append((owner, b.atlas_slice(raw,meta)))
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
        old = b.atlas_slice(b.files['iris.bin'],proof)
        merged, touched = merge_pixel_edits(old,edits)
        assert touched
        start = proof['offset']
        atlas[start:start+len(merged)] = merged
        before,proof['digest'] = proof['digest'],b.sha(merged)
        report[key]=dict(slot=card['iris_slot'],owners=sorted(o for o,_ in edits),
                         old_digest=before,digest=proof['digest'],offset=start,
                         **original.changes(old,merged,touched,proof))
    # In particular, all named aliases of a shared region must agree.
    assert b.verify_atlas(atlas,all_cards)==184
    data['iris.bin']=bytes(atlas)
    for name, obj in [('index.json',index), ('lids.json',lids)]:
        data[name]=b.pack(obj)
        assert len(data[name])<=1048576
        if data[name]!=b.files[name]:
            old_hash=b.sha(b.files[name]).encode()
            assert data['contract.gd'].count(old_hash)==1
            data['contract.gd']=data['contract.gd'].replace(old_hash,b.sha(data[name]).encode())
    return report
