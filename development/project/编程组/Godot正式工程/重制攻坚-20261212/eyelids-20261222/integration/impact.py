"""Audit assets and publish a complete gallery/story reuse ledger per candidate."""
import argparse
import hashlib
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import baseline as b
from assemble import release
from classify import MAIN, EXTRA, PROTECT, join


def compare(version, emit):
    folder = b.HERE / version
    manifest = b.load(folder / 'manifest.json')
    assert manifest['version'] == version and manifest['base'] == b.PIN
    assert b.sha((folder / 'delta.json').read_bytes()) == manifest['delta_sha256']
    delta = b.load(folder / 'delta.json')
    for path, sha in manifest['files'].items():
        assert b.sha((folder / 'project' / path).read_bytes()) == sha
    signatures = delta['signatures']
    atlas = signatures.get('atlas', {})
    assert set(atlas) == set(delta.get('panels', {}))
    media = {}
    def verify_media(path, sha, size):
        if path in media:
            assert media[path] == (sha, size)
            return
        with path.open('rb') as f:
            header = f.read(24)
            assert header[:8] == b'\x89PNG\r\n\x1a\n' and list(struct.unpack('>II', header[16:24])) == size
            f.seek(0)
            assert hashlib.file_digest(f, 'sha256').hexdigest() == sha
        media[path] = (sha, size)

    def affected(row):
        return ([pg for pg in row['programs'] if str(row['slot']) in signatures.get(pg, {})]
                + (['iris.bin'] if row['card'] in atlas else []))

    new_gallery = {t['slot']: t for t in b.grows if affected(t)}
    new_story = {t['use_id']: t for t in b.srows if affected(t)}
    assert sorted(new_gallery.values(), key=lambda t: t['slot']) == delta['gallery']
    assert sorted(new_story.values(), key=lambda t: t['use_id']) == delta['story']
    if delta['previous'] != 'eyelids07':
        prior = b.HERE / delta['previous']
        assert b.sha((prior / 'manifest.json').read_bytes()) == delta['previous_manifest']
    g_inc = {t['slot'] for t in delta['incremental']['gallery']}
    s_inc = set(delta['incremental']['uses'])
    rows = [['槽位', '鉴赏标题', '原标签', '上轮点名', '本轮试点', '鉴赏模式', '鉴赏07', '剧情代表07',
             '上轮主要检查项', '核对风险', '鉴赏相对07', '本版关联文件', '同名程序重新编译风险',
             '剧情有改动的位点', '剧情沿用眼动位点', '剧情仅呼吸位点', '相对前一合版鉴赏需复核',
             '相对前一合版剧情需复核', '鉴赏眼数', '鉴赏ID']]
    sr = [['剧情位点', '槽位', '鉴赏标题', '原标签', '剧情眼数', '程序', '相对07改动', '实际卡名',
           '与鉴赏同卡', '与鉴赏同裁幅', '与鉴赏同原图', '分辨率', '原图摘要', '来源', '场次', '场内位点']]
    compiled = {key.rsplit('/', 1)[-1][:-9] for key in manifest['files'] if key.endswith('.gdshader')}
    same_recipe_recompiled = []
    for slot, m in sorted(b.mapping.items()):
        picture = m['row']['id']
        g = b.gallery.get(picture, {})
        gallery = next((t for t in b.grows if t['slot'] == slot), None)
        calls = [r for r in b.srows if r['slot'] == slot]
        changed = [r['use_id'] for r in calls if affected(r)]
        inherited = [r['use_id'] for r in calls if not affected(r)]
        breath = [uid for uid, mode in b.uses_by_slot[slot] if mode == 'breath']
        assert len(changed) + len(inherited) + len(breath) == len(b.uses_by_slot[slot])
        if slot in new_gallery:
            im = g['image']
            verify_media(b.DATA / im['file'], im['sha256'], im['size'])
        mode = b.modes[slot]
        risk = []
        if gallery and slot not in new_gallery:
            risk = sorted(compiled & set(gallery['programs']))
            if risk:
                same_recipe_recompiled.append(slot)
        label = {'static': '保持静态', 'breath': '仅呼吸，保持表情', 'motion': '沿用原眼动'}[mode]
        if slot in new_gallery:
            label = '眼睑局部调整'
        name, watch = (MAIN | EXTRA).get(slot, ('', PROTECT.get(slot, '')))
        old = b.review.get(slot, {})
        rows.append([slot, m['title'], m['row']['label'], int(slot in b.named), int(slot in b.PILOT), mode,
                     old.get('07图库结论', ''), old.get('07剧情结论', ''), name, watch, label,
                     join(affected(gallery)) if gallery else '', join(risk), join(changed), join(inherited), join(breath),
                     int(slot in g_inc), join(s_inc & {r['use_id'] for r in calls}), gallery['eyes'] if gallery else 0, picture])
    for row in sorted(b.srows, key=lambda v: v['use_id']):
        use, slot = row['use_id'], row['slot']
        m = b.mapping[slot]
        g = b.gallery[m['row']['id']]
        sch = b.story[str(use)]
        req = sch['request']
        if affected(row):
            stem = 'media' if use == 82595 else 'image-library/objects'
            sha = sch['sha']
            verify_media(b.DATA / stem / sha[:2] / (sha + '.png'), sha, sch['size'])
        sr.append([use, slot, m['title'], m['row']['label'], row['eyes'], join(row['programs']),
                   join(affected(row)) or '沿用原眼动', row['card'], int(g['id'] == row['card']),
                   int(g['rect'] == sch['rect']), int(g['image']['sha256'] == sch['sha']),
                   'x'.join(map(str, sch['size'])), sch['sha'], req['source'], req['scene'], req['site']])
    assert len(rows) == 434 and len(sr) == 368
    assert not (new_gallery.keys() - b.flagged)
    assert not (new_gallery.keys() & PROTECT.keys())
    area = b.HERE / 'coverage'
    tables = {version + '-鉴赏433.tsv': b.tsv(rows), version + '-剧情眨眼367.tsv': b.tsv(sr)}
    for name, blob in tables.items():
        b.save(area / name, blob, emit)
    summary = dict(version=version, base=manifest['base'], previous=delta['previous'],
                   manifest=b.sha((folder / 'manifest.json').read_bytes()),
                   tables={name: b.sha(blob) for name, blob in tables.items()},
                   changed_gallery=len(new_gallery), changed_gallery_eyes=sum(r['eyes'] for r in new_gallery.values()),
                   changed_gallery_titles=sorted({b.mapping[s]['title'] for s in new_gallery}),
                   prior_flags_unchanged=sorted(b.flagged - new_gallery.keys()),
                   same_recipe_changed_shader=same_recipe_recompiled,
                   named_changed=sorted(b.named & new_gallery.keys()),
                   named_unchanged=sorted(b.named - new_gallery.keys()),
                   plot_changed_uses=len(new_story),
                   plot_groups=len({(v['sha'], v['card'], tuple(b.story[str(k)]['rect'])) for k, v in new_story.items()}),
                   plot_only_slots=sorted({r['slot'] for r in new_story.values()} - new_gallery.keys()),
                   atlas_changed_pixels=sum(p['pixels'] for p in delta.get('panels', {}).values()),
                   atlas_changed_bytes=sum(p['bytes'] for p in delta.get('panels', {}).values()),
                   images_verified_by_hash_and_size=len({sha for sha, size in media.values()}),
                   static=155, breath_only=89, plot_breath_only=144)
    b.save(area / (version + '.json'), b.pack(summary), emit)
    print(version, 'report', b.sha(b.pack(summary)))
    print('Gallery', len(new_gallery), 'eyes', summary['changed_gallery_eyes'], 'named', summary['named_changed'])
    print('Source paths', len(media), 'distinct images', summary['images_verified_by_hash_and_size'],
          'plot uses', len(new_story), 'plot configurations', summary['plot_groups'])
    print('Untouched flags', len(summary['prior_flags_unchanged']), 'unchanged path, recompiled', len(same_recipe_recompiled))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('version', type=release)
    parser.add_argument('--emit', action='store_true')
    compare(**vars(parser.parse_args()))
