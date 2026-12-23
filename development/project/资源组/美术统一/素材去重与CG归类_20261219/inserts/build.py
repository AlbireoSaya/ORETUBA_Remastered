"""Read-only source verification for the insert subset of WINGS-ART-01.
Run under the project root. The only generated files are metadata in this folder.
"""
import argparse
import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parent
Q = OUT.parent
R = Q.parent.parent
W = R.parent
F = Path('成品/我们没有翅膀 重制版/formal_data')
A = W / 'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作'
DOCUMENTS = {
    'W12': '资源组/美术/背景CG编目.md §3.3 的 W12 无人物场景或单物插片记录。实物、文字与明暗以本次逐图复核为准。',
    'DESK': '资源组/美术/背景CG编目.md §3.5 的 ZZ 桌面学习道具。仅采用当前原件键的画面。',
    'EC': '资源组/片尾/片尾清单.tsv 中对应 OTR 版本的图内标题记录。',
    'PSV': '资源组/演出/演出_otv.tsv 及剧本/scene_otv.jsonl 的 OTV 本版插片调用和相邻文本。',
    'PRE': '资源组/美术统一/交付统计.md §八，独立的 Prelude 标题标志。',
    'LIGHT': '临时/Wingless-Assets-20261219/scenery/excluded.json 第 434、1054 号画面独立记录，逐版核对原图。',
    'PLATE': '资源组/美术统一/1080p批量超分/背景生产与编号审阅.md 第 6 行。原分辨率完整通道检查见 inserts/plate-extrema.jsonl。',
}
HAND = {65, 66, 107, 109, 110, 766}
SHARED = {65, 66, 77, 95, 96, 106, 110, 434, 753}
EXTRA_CONTEXT = {
    753: '资源组/演出/演出_ota.tsv · ota_13_2a #3 回家，随后提到用备用钥匙开玄关门。',
    755: '资源组/演出/演出_ota.tsv · ota_11_5c #54 查看设备说明书。',
    1012: '资源组/片尾/片尾清单.tsv 第 30 行给出标题用字。三版实图均可见人物脸部，不能仅由本场剧情推定姓名。',
}
HAND_CONTEXT = {
    (65, 'OT'): 'ot_s01_02c #102，举剑',
    (65, 'NP'): 'np_a03_b0 #39，迎敌',
    (66, 'OT'): 'ot_s01_02e #81，剑身发光',
    (66, 'NP'): 'np_a03_b0 #41，号令突击',
    (107, 'OT'): 'ot_s01_14c #128，启动卡带游戏机',
    (109, 'OT'): 'ot_s01_02c #84，交付护符',
    (110, 'OT'): 'ot_s01_02e #116，护符发光',
    (766, 'OTA'): 'ota_13_3d #30，收到钥匙',
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(p):
    return json.loads(p.read_text('utf-8-sig'))


def rows(p):
    return [json.loads(l) for l in p.read_text('utf-8-sig').splitlines()]


def encode(items):
    return ''.join(json.dumps(x, ensure_ascii=False, separators=(',', ':')) + '\n'
                   for x in items).encode('utf8')


INDEX = F / 'gallery-catalog/index.json'
for p, expected in {
    Q / 'links/links.jsonl': '06b3828aa1ad11427ac0762f56cc937abf3de2a0bc23927496b034a31df4cef1',
    Q / 'links/calls.jsonl': '49c76eecdd0577815e5889618311c70193edc1e24a21fd6f798a3d0f452aaaad',
    Q / 'links/selected.jsonl': '271e0d54cca7e64b83021dfb38bdf705dd5a63d927c617e707c9db85bd69a726',
    F / 'age-rating-r01.json': '550d61a1c743da42509667893687a393e270c3f4b994c6d8942c223d32ca6bcf',
    OUT / 'observations.tsv': '179f60688f00827e87ac72117eb3f4c05dbbb23802a36ac6122a7e00925baa8a',
}.items():
    require(sha(p) == expected, 'inspect changed evidence before updating ' + p.name)
RATING = read(F / 'age-rating-r01.json')
require(sha(INDEX) == RATING['gallery_catalog_sha256'] ==
        '77484ca44f915f04b88344ae6f26a97e0101bcba3e8d18267245e08e7e3f3059', 'gallery drift')
PICS = read(INDEX)['pictures']
LINKS = {r['key']: r for r in rows(Q / 'links/links.jsonl')}
CALLS = rows(Q / 'links/calls.jsonl')
SELECTED = {r['key']: r for r in rows(Q / 'links/selected.jsonl')}
require(len(LINKS) == 3542 and len(PICS) == 1159, 'incomplete input')
EXCLUDED = {'h:' + k[3:] for k in read(A / 'cg/approved_visual.json')}
EXCLUDED.update(v['key'] for v in rows(Q / 'links/supplement.jsonl'))
EXCLUDED.update(y for k in set(EXCLUDED).intersection(LINKS)
                for y in LINKS[k]['related_keys'] if y.startswith('g:'))


def proof(row, g):
    """Match the exact selected version, gallery asset, scene and call site."""
    key, gid = row['key'], g['key'][2:]
    require(key not in EXCLUDED and g['key'] not in EXCLUDED, 'owner conflict ' + key)
    require(g['key'] in row['all_ages_evidence'] and gid in RATING['all_ages_gallery_entries']
            and gid not in RATING['gallery_entries'], key + ' gallery gate')
    for record in [g, row]:
        require(record['age_gate'] == 'all_ages' and not record['rating_hits'], key + ' source gate')
        require(not set(record['source_keys']).intersection(RATING['gallery_assets']), key)
        if record['rating_scene_hits'] or set(record['visits']).intersection(RATING['scenes']):
            require(g['gallery_index'] in SHARED and not record['gates'], key + ' mixed scene')
    if key.startswith('h:'):
        require(row['legacy_bytes_match'] is True and row['selected_source_key'], key + ' legacy')
    use = []
    for j in row['call_rows']:
        call = CALLS[j]
        sk = call['asset_key']
        if sk not in g['source_keys'] or sk not in row['source_keys']:
            continue
        if row is not g and row.get('selected_source_key') != sk:
            continue
        for scene in g['visits']:
            if scene in RATING['scenes'] or scene not in call['calls'] or scene not in row['visits']:
                continue
            site, role, *_ = call['calls'][scene][0]
            use.append((sk, scene, j, site, role))
    require(bool(use), key + ' no same-source use')
    sk, scene, j, site, role = use[0]
    if row is not g:
        pick = SELECTED[key]
        require(pick['selected_source_key'] == sk and pick['sha256'] == row['sha256']
                and pick['path'] == row['path'] and pick['selected_gate'] == 'all_ages'
                and g['key'] in pick['selected_gallery_keys']
                and scene in pick['selected_unrated_visits'], key + ' selected source')
    if isinstance(site, dict):
        site = site.get('pc', site.get('offset', site))
    jobs = [e for e in row['job_ids'] if e in g['job_ids']]
    path = Path(row['path'])
    require(not path.is_absolute() and '..' not in path.parts and sha(path) == row['sha256'], key)
    p = PICS[g['gallery_index']]
    require(p['id'] == gid and scene in p['visits'] and p['image']['sha256'] == g['sha256']
            and (F / p['image']['file']).as_posix() == g['path'], gid)
    age = dict(picture=gid, scene=scene, art_id=jobs[0] if jobs else '', source_key=sk, call_row=j)
    return age, f'{scene} · {role} @ {site} · {sk} · links/calls.jsonl 行 {j + 1} · 全年龄鉴赏 {gid}'


def plate_measurement(r, g):
    # Only these six fully gated source files enter a decoder. Read channel extrema only.
    from PIL import Image
    n, tier = g['gallery_index'], r['key'][0]
    require(n in (1060, 1061) and r['label'].upper() == g['label'], r['key'])
    with Image.open(r['path']) as im:
        require(im.format == 'PNG' and im.mode == 'RGB' and im.n_frames == 1, r['key'])
        require(im.size == (r['width'], r['height']), r['key'])
        measured = im.getextrema()
        base = 0 if n == 1060 else 255
        expected = ((base, base),) * 3
        if tier == 'a':
            expected = ((0, 3), (0, 2), (0, 3)) if n == 1060 else ((254, 255), (253, 255), (252, 255))
        require(measured == expected, r['key'] + ' plate channel drift')
        return dict(key=r['key'], sha256=r['sha256'], mode=im.mode, extrema=measured, size=im.size)


def build():
    out, plates = [], []
    with (OUT / 'observations.tsv').open(encoding='utf-8-sig', newline='') as f:
        for n in csv.DictReader(f, delimiter='\t'):
            p = PICS[int(n['picture_index'])]
            g = LINKS['g:' + p['id']]
            require(g['label'] == n['label'] == p['label'], n)
            require(n['kind'] in {'cutin', 'other'} and n['content'], n)
            for key in [g['key'], *filter(bool, n['also_checked'].split('|'))]:
                r = LINKS[key]
                age, detail = proof(r, g)
                hand = g['gallery_index'] in HAND
                unnamed = hand or g['gallery_index'] == 1012
                mode, text = 'original', n['content']
                evidence = [detail, DOCUMENTS[n['source']], f"{r['label']} · {r['width']}×{r['height']} · 原图逐件核对"]
                if n['source'] == 'PLATE':
                    m = plate_measurement(r, g)
                    plates.append(m)
                    rng = '、'.join(str(a) if a == b else f'{a}–{b}' for a, b in m['extrema'])
                    mode = 'channel_extrema' if key.startswith('a:') else 'solid_rgba'
                    text += ('，现行版有微小色差' if mode == 'channel_extrema' else '，全图实色')
                    text += '。原始 R、G、B 通道取值依次为' + rng + '。'
                if r['rating_scene_hits'] or g['rating_scene_hits']:
                    evidence.append('只引用上述同源全年龄场次。其余场次保留原来的访问限制。')
                item = dict(key=key, path=r['path'], sha256=r['sha256'], kind=n['kind'],
                            people=[], primary=[], companions=[], person_count=int(unnamed), routes=[],
                            evidence=evidence, reason=text, review=False, age_gate='all_ages',
                            age_evidence=age, inspection=mode, preview_ok=True)
                if hand:
                    source = age['scene'].split(':')[0]
                    context = HAND_CONTEXT[g['gallery_index'], source]
                    evidence.append(f'资源组/演出/演出_{source.lower()}.tsv · {context}。只见持物手部，人物姓名未定。')
                if unnamed:
                    item['unidentified_count'] = 1
                if g['gallery_index'] in EXTRA_CONTEXT:
                    evidence.append(EXTRA_CONTEXT[g['gallery_index']])
                out.append(item)
    require(len(out) == len({x['key'] for x in out}), 'duplicate keys')
    require(len(plates) == 6, 'expected 6 plates')
    return out, plates


def run():
    ap = argparse.ArgumentParser(description=__doc__)
    group = ap.add_mutually_exclusive_group(required=True)
    group.add_argument('--check', action='store_true')
    group.add_argument('--write', action='store_true')
    args = ap.parse_args()
    out, plates = build()
    docs = {'visual.jsonl': encode(out), 'plate-extrema.jsonl': encode(plates)}
    for name, body in docs.items():
        target = OUT / name
        if args.write:
            temp = target.with_suffix(target.suffix + '.tmp')
            temp.write_bytes(body)
            temp.replace(target)
        else:
            require(body == target.read_bytes(), name + ' drift')
        print(name, len(body), hashlib.sha256(body).hexdigest())
    print(len(out), Counter((r['key'][0], r['kind']) for r in out))


if __name__ == '__main__':
    run()
