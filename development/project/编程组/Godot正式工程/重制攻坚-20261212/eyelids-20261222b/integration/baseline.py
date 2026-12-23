"""Ordinary CG inventory, anchored to the installed blink05 main pack."""
import argparse
import importlib.util
import json
import sys
from collections import Counter
from pathlib import Path

if not __debug__ or not sys.dont_write_bytecode:
    raise SystemExit('Run python -B -I -X utf8 without -O.')

HERE = Path(__file__).resolve().parent
D = HERE.parents[1]
ROOT = next(p for p in HERE.parents if (p/'Galgame.md').exists())
OLD = D/'eyelids-20261222'
PRE = OLD/'integration'
T = Path('E:/Wingless-Eyelids-20261222b')
WORK = T/'integration'
ARCHIVE = ROOT/'临时/Wingless-Eyelids-20261222/release/blink05'
PIN = 'f61cef88f72b51373cf7bd7b14ffaad3a6be51e232466ce3bcecf31cb30ed06f'
OLD_MANIFEST = 'ea50d6224dd6e93f86c3829d0e64484488ac973095261fee7a067c84e15cff55'
OLD_RECEIPT = '44fdd90a9fc81cdae4a8f0658cc49a04fe3bc7b49eb5a50d5e744fdd65c75150'


def reuse(name, checksum):
    import hashlib
    path = PRE / (name+'.py')
    assert hashlib.sha256(path.read_bytes()).hexdigest()==checksum
    spec = importlib.util.spec_from_file_location('previous_'+name,path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The previous registration asserts age, authorization, mode, requests, source
# and shader selection. Check that the only card edits since then were digests.
previous = reuse('baseline','9366f3c7dd4cf688777a4edb2e8ee7ce95f32db2bfc86681d132c89c5fede8ba')
sha, pack, load, save, tsv = previous.sha, previous.pack, previous.load, previous.save, previous.tsv
GAME, DATA, PREFIX = previous.GAME, previous.DATA, previous.PREFIX
atlas_slice, verify_atlas = previous.atlas_slice, previous.verify_atlas
mapping, review, modes = previous.mapping, previous.review, previous.modes
named, flagged, plot_flags = previous.named, previous.flagged, previous.plot_flags
grows, srows, active = previous.grows, previous.srows, previous.active
uses_by_slot = previous.uses_by_slot
gallery, story, links = previous.gallery, previous.story, previous.links
eyes, programs = previous.eyes, previous.programs
controls = PRE/'r05'
assert sha((controls/'manifest.json').read_bytes())==OLD_MANIFEST
meta = load(controls/'manifest.json')
assert sha((controls/'delta.json').read_bytes())==meta['delta_sha256']
prior = load(controls/'delta.json')
assert sha((ARCHIVE/'delta.json').read_bytes())==OLD_RECEIPT
receipt = load(ARCHIVE/'delta.json')
assert receipt['pck']==PIN and receipt['manifest']==OLD_MANIFEST
assert receipt['integration_delta']==meta['delta_sha256'] and receipt['overlay'].keys()==meta['files'].keys()
assert prior['base']==previous.PIN and prior['version']=='r05'
files = previous.files.copy()
for member, checksum in meta['files'].items():
    raw = (controls/'project'/member).read_bytes()
    assert sha(raw)==checksum
    if member.startswith(PREFIX):
        assert member[len(PREFIX):] in files
        files[member[len(PREFIX):]]=raw
    else:
        assert member=='motion/events.gd'
        service=raw
assert files['links.json']==previous.files['links.json']
cards = json.loads(files['index.json'])['items'] | json.loads(files['lids.json'])
assert len(cards)==312 and cards.keys()==previous.cards.keys()
assert verify_atlas(files['iris.bin'],cards)==184
for name,card in cards.items():
    expected=previous.cards[name]
    if name in prior['panels']:
        card = card | {'iris_patch':card['iris_patch'] | {'digest':prior['panels'][name]['old_digest']}}
    assert card==expected
for row in grows+srows:
    entry = story[str(row['use_id'])] if 'use_id' in row else gallery[row['picture_id']]
    card = cards[row['card']]
    assert programs(card,entry)==row['programs'] and eyes(card)==row['eyes']
assert sorted(r['slot'] for r in grows)==prior['timing']['gallery_slots']
assert sorted(r['use_id'] for r in srows)==prior['timing']['story_uses']
assert sorted(active)==prior['timing']['cards']


def verify_installed():
    sys.path.insert(0,str(D/'ui-r40/release'))
    from pck40 import parse
    for location in [GAME,ARCHIVE]:
        data = (location/'Wingless.pck').read_bytes()
        if sha(data)!=PIN:
            continue
        members = parse(data)
        assert len(members)==887
        for key,blob in files.items():
            assert members[PREFIX+key]==blob,key
        assert members['motion/events.gd']==service
        return
    raise AssertionError('Missing verified blink05 base pack')


def inventory(emit=False):
    verify_installed()
    report = dict(base=PIN,base_manifest=OLD_MANIFEST,release_delta=OLD_RECEIPT,
                  gallery=grows,story=srows,slots=sorted({r['slot'] for r in grows+srows}),
                  cards=sorted(active),uses=sorted(r['use_id'] for r in srows),
                  gallery_breath=sorted(s for s,m in modes.items() if m=='breath'),
                  gallery_static=sorted(s for s,m in modes.items() if m=='static'),
                  story_breath=sorted(int(k) for k,v in story.items() if v['mode']=='breath'),
                  named=sorted(named),earlier_gallery_flags=sorted(flagged),
                  earlier_story_extra=sorted(plot_flags-flagged))
    assert [len(report[k]) for k in ('gallery','story','cards','gallery_breath','gallery_static','story_breath')]==[189,367,211,89,155,144]
    save(HERE/'baseline.json',pack(report),emit)
    print('baseline.json',sha(pack(report)),len(grows),len(srows),Counter(modes.values()))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--emit',action='store_true')
    inventory(**vars(ap.parse_args()))
