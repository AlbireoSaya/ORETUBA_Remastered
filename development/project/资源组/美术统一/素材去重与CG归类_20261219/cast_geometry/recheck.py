"""Rebuild 62 metadata-only composition checks.  No game code or images are loaded."""

from collections import Counter
from pathlib import Path
import argparse
import csv
import hashlib
import io
import json
import math
import sys

OUT = Path(__file__).resolve().parent
Q = OUT.parent
U = Q.parent.parent
W = U.parent
ROOT = W.parent.parent
DRAFT = ROOT / '临时/Wingless-Assets-20261219/cast_geometry'
E = W / 'UI组/_工作/ISSUE-20260928-02_1028'
P = W / 'UI组/Godot界面开发实例/冬日回眸-明日香动态标题-r01/全量制作'
TITLE = P.parent / '证据/十四景'
ART = U / '游戏资源库/美术'
V = Q / 'visual'
LOCK = {
    'cast': '5c8ae494f2f1b4e5a03a2bc99a52971e99a5d67ba160758c7afdb3e1ae52681a',
    'links': '06b3828aa1ad11427ac0762f56cc937abf3de2a0bc23927496b034a31df4cef1',
    'visual': '05ed1a317d764dcd90d61905dfa2d0091705fccaee1b51d9b9a11a93dd58e36b',
}
INPUTS = {}
LINES = {}


def require(value, context):
    if not value:
        raise ValueError(context)


def one(items, context):
    values = list(items)
    require(len(values) == 1, (context, len(values)))
    return values[0]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(name, path):
    require(name not in INPUTS and path.resolve().is_relative_to(W.resolve()), name)
    require(path.suffix in {'.md', '.py', '.gd', '.gdshader', '.sha256', '.json', '.jsonl', '.tsv'}, path)
    data = path.read_bytes()
    INPUTS[name] = {'path': path.relative_to(ROOT).as_posix(), 'sha256': sha(data), 'bytes': len(data)}
    if name in LOCK:
        require(LOCK[name] == sha(data), name + ' changed')
    return data.decode('utf-8-sig')


def table(name, path, field='key'):
    content = read(name, path)
    if path.suffix == '.tsv':
        rows = ((i, row) for i, row in enumerate(csv.DictReader(io.StringIO(content), delimiter='\t'), 2)
                if row['类别'] == 'CG背景')
    else:
        rows = ((i, json.loads(line)) for i, line in enumerate(content.splitlines(), 1))
    indexes = {}
    LINES[name] = {}
    for line, row in rows:
        key = row[field]
        require(key not in indexes, (name, key))
        indexes[key] = row
        LINES[name][key] = line
    return indexes


def ref(name, key):
    return f'{name}#L{LINES[name][key]}'


def objects(name, path):
    return json.loads(read(name, path))


def size(row):
    return [row['width'], row['height']]


def origin(row, source):
    return one((s for s in row['origins'] if s['asset_key'] == source), (row['key'], source))


def load():
    global cast, links, visual, selected, provenance, art, catalog, coverage, decisions, plans
    global anchors, zones, cards, geometry, receipt, replacement, release, quality, delivery
    global title_sources, textures, points, sample, title_freeze, task, poses, title_roles, approved_ids
    cast = table('cast', Q / 'cast/cast.jsonl')
    links = table('links', Q / 'links/links.jsonl')
    visual = table('visual', V / 'visual.jsonl')
    selected = table('selected', Q / 'links/selected.jsonl')
    provenance = table('provenance', Q / 'links/hd-provenance.jsonl')
    art = table('art', ART / '索引.jsonl', 'path')
    plans = table('plans', Q.parent / '1080p超分试制_20261125/原画排单.jsonl', 'job_id')
    catalog = table('catalog', P / 'catalog/cg.jsonl', 'id')
    coverage = table('coverage', P / 'cg/coverage.jsonl', 'id')
    decisions = table('decisions', P / 'cg_review/decisions.jsonl', 'id')
    approved_ids = set(objects('approved_ids', P / 'cg/approved_visual.json'))
    anchors = objects('anchors', V / 'anchors.json')
    zones = objects('zones', V / 'zones.json')
    cards = objects('cards', P / 'project/motion/cg/index.json')['items']
    geometry = objects('geometry', P / 'cg/geometry.json')['items']
    receipt = table('receipt', U / '美术统一_超分/超分清单.tsv', '统一名')
    replacement = table('replacement', E / '替换记录_275.tsv', '统一名')
    release = table('release', E / '放行清单_v3.tsv', '统一名')
    quality = table('quality', E / '质量轴_v2.tsv', '统一名')
    delivery = table('delivery', U / '美术统一_交付/交付清单.tsv', '统一名')
    title_sources = {r['id']: r for r in objects('title_sources', TITLE / '原画来源.json')}
    textures = {r['id']: r for r in objects('textures', TITLE / '无损纹理.json')}
    points = objects('points', TITLE / '身体抽样点.json')
    sample = objects('sample', TITLE / '验收摘要.json')['sample']
    title_freeze = read('title_freeze', TITLE / '冻结清单.sha256').splitlines()
    task = read('task', P.parent / '试验任务书.md').splitlines()
    poses = read('poses', P.parent / '模块说明/十四景姿态.md').splitlines()
    title_roles = read('title_roles', P.parent / '十五景试演任务书.md').splitlines()
    # Bind the original conventions and formulas. Never execute their contents.
    for name, path, token in [
        ('composition_rules', P / 'cg/README.md', '椭圆记录中心、半径、角度、强度和内核占比'),
        ('motion', P / 'project/motion/cg/surface.gd', 'Vector4(cos(angle),sin(angle),z[5],z[6])'),
        ('shader', P / 'project/motion/cg/paper.gdshader', 'smoothstep(cg_turn[j].w,1.0,length(d))'),
        ('plate_rules', E / '复现脚本/run_outpaint.py', 'NW += (8 - NW % 8) % 8'),
        ('measurement_rules', V / 'build.py', 'def measured_head_zones('),
        ('cast_rules', Q / 'cast/build.py', 'selected_title_record'),
    ]:
        require(token in read(name, path), name)
    require(cast.keys() == links.keys() and len(cast) == 3542 and len(visual) == 1275, 'inventory')


def full_master(t, native, scale, refs):
    """Check the selected full raster. Derivative crop plans do not change it."""
    k, source = t['key'], t['selected_source_key']
    job = one(t['job_ids'], k)
    path = (ROOT / t['path']).relative_to(ART).as_posix()
    a, plan = art[path], plans[job]['source']
    sel = one((i for i in a['source_identities'] if i['relation'] == 'selected_source'), k)
    s, g = origin(t, source), a['geometry']
    require(selected[k]['selected_source_key'] == a['asset_key'] == sel['asset_key'] == plan['key'] == source, k)
    require(a['job_id'] == job and a['status'] == 'selected' and a['representation'] == 'proportional_master', k)
    require(t['sha256'] == a['sha256'] == selected[k]['sha256'] and t['bytes'] == a['bytes'], k)
    require(t['selected_source'] == sel['source'] == s['source'] == plan['source'], k)
    require(sel['native_canvas'] == plan['native_canvas'] == g['native_canvas'] == native, k)
    require(sel['original_bytes_sha256'] == s['original_sha256'] == plan['original_bytes_sha256'], k)
    require(sel['rgba_sha256'] == plan['rgba_sha256'], k)
    require(s['native_identity'] == f"rgba8:{native[0]}x{native[1]}:1:{sel['rgba_sha256']}", k)
    require(g['source_to_output_scale_xy'] == [scale, scale], k)
    require(size(t) == size(a) == g['target_canvas'] == [scale * n for n in native], k)
    refs.extend([ref('selected', k), ref('art', path), ref('plans', job)])
    return a


def motion_record(h, source, native, count, refs):
    """Bind the physical H file, extracted input, original scale receipt and signed regions."""
    o, p = links[h], provenance[h]
    f, cid = Path(o['path']).name, 'cg:' + h[2:]
    a, info, card, cover = art[p['legacy_index']], catalog[cid], cards[cid], coverage[cid]
    legacy, r = o['legacy_record'], receipt[f]
    require(selected[h]['selected_source_key'] == source == info['asset_key'] == o['selected_source_key'], h)
    require(p['recovered_source_key'] == source and p['bytes_equal']
            and p['input_sha256'] == p['extracted_sha256'], h)
    require(p['input_path'] == legacy['input_path'], h)
    require(a['origin_path'] == p['path'] == o['path'] == info['file'] == selected[h]['path'], h)
    require(a['bytes'] == a['origin_bytes'] == o['bytes'] == info['bytes'], h)
    require(a['origin_sha256'] == a['sha256'] == p['sha256'] == o['sha256'] == info['sha256']
            == card['sha256'] == cover['sha256'] == selected[h]['sha256'], h)
    require(info['size'] == card['size'] == size(o) == size(a), h)
    require(cover['people'] == len(card['people']) == len(geometry[cid]['actors']) == count, h)
    require(card['origin'] == cover['origin'] and card['mode'] == cover['mode'] == 'motion', h)
    require(cid in approved_ids and info['eligible'] and decisions[cid]['decision'] == 'ordinary', h)
    review = decisions[cid]['evidence']
    require(info['art_id'] == one(o['job_ids'], h) and info['art_id'] in review
            and review.split()[-1] in info['gallery_ids'], h)
    require(r['输入md5'] == legacy['input_md5'] and r['输出md5'] == legacy['output_md5'], h)
    require(r['状态'] == 'ok' and r['倍数'] == '2', h)
    for side, factor in [('输入', 1), ('输出', 2)]:
        shape = 'x'.join(str(n * factor) for n in native)
        require(r[side + '画布(w,h)'] == r[side + '内容bbox(w,h)'] == shape, h)
    refs.extend([ref(name, h) for name in ('links', 'selected', 'provenance')])
    refs.extend([ref('art', p['legacy_index']), ref('receipt', f)])
    refs.extend([ref(name, cid) for name in ('catalog', 'coverage', 'decisions')])
    refs.extend([f'approved_ids#{cid}', f'cards#items/{cid}', f'geometry#items/{cid}'])
    return cid, f, card, p


def first_field(person):
    role = next(r for r in ('head', 'coat', 'arm') if person.get(r))
    return role, person[role][0]


def pair(u, v):
    return [round(u, 6), round(v, 6)]


def plate(k, x, refs):
    t, h = links[k], x['observed_key']
    o, v = links[h], visual[h]
    source = o['selected_source_key']
    require(x['count_source'] == 'inspected_frame' and size(o) == [1920, 1080], k)
    require(all(x[name] == v[name] for name in ('people', 'primary', 'companions', 'person_count')), k)
    require(origin(t, source) == origin(o, source), k)
    cid, f, card, p = motion_record(h, source, [800, 600], x['person_count'], refs)
    require(p['scale_canvas_changed'], h)
    if k.startswith('g:'):
        require(size(t) == [800, 600] and t['sha256'] == p['input_sha256'], k)
        method = 'same_input_bytes'
    else:
        require(k.startswith('a:') and t['selected_source_key'] == source, k)
        full_master(t, [800, 600], 2.4, refs)
        method = 'same_native_full_master'

    # Replacement and release records are bound to the original 2x input plate.
    old, new, released, spec = receipt[f], replacement[f], release[f], quality[f]
    require(old['输出md5'] == new['旧md5'] and new['新md5'] == delivery[f]['母版md5'], f)
    require(new['采用桶'] == released['采用产物'] and int(new['新字节']) == o['bytes'], f)
    require(spec['源尺寸'] == old['输出画布(w,h)'] == '1600x1200', f)
    w, ht = map(int, spec['源尺寸'].split('x'))
    nw = round(ht * 16 / 9)
    nw += (-nw) % 8
    ox = (nw - w) // 2
    width, height = card['size']
    left, right = round(ox * width / nw), round((ox + w) * width / nw)
    require(ht % 8 == 0 and [nw, ox, left, right] == [2136, 268, 241, 1679], f)
    require((int(spec['xl']), int(spec['xr'])) == (left, right), f)
    refs.extend([ref(name, f) for name in ('replacement', 'delivery', 'release', 'quality')])
    refs.extend(['plate_rules#L221-L234', 'measurement_rules#L240-L259', 'composition_rules#L38',
                 'motion#L108-L110', 'shader#L30-L34', f'anchors#{cid}', f'zones#{h}'])

    a, z = anchors[cid], zones[h]
    require(a['card'] == z['card'] and z['sha256'] == o['sha256'], h)
    require(all(a[name] == card[name] for name in ('origin', 'size', 'rect')), h)
    require(len(a['people']) == len(z['zones']) == len(card['people']), h)
    rx, ry, rw, rh = card['rect']
    areas = []
    for i, field in enumerate(card['people']):
        role, data = first_field(field)
        require(first_field(a['people'][i]) == (role, data[:4]), (k, i))
        cx, cy, r1, r2, degrees, strength, frac = data
        require(0 < frac <= 1 and min(strength, r1, r2) > 0, (k, i))
        x1, y1, x2, y2, lo, hi = z['zones'][i]
        rect = [max(0, int((cx-r1-rx)*width/rw)), max(0, int((cy-r2-ry)*height/rh)),
                min(width, int((cx+r1-rx)*width/rw)), min(height, int((cy+r2-ry)*height/rh))]
        require(rect == [x1, y1, x2, y2] and x1 < x2 and y1 < y2 and hi - lo > 16, (k, i))
        u, v0 = (cx-rx)*width/rw, (cy-ry)*height/rh
        angle = math.radians(degrees)
        radius_x = math.hypot(r1 * math.cos(angle), r2 * math.sin(angle)) * width / rw
        margin = min(u - left, right - u)
        inner = margin - radius_x * frac
        require(inner > 0 and 0 <= v0 < height, (k, i))
        eyes = [((eye['origin'][0]-rx)*width/rw, (eye['origin'][1]-ry)*height/rh)
                for eye in field.get('eyes', [])]
        require(all(left <= ex < right and 0 <= ey < height for ex, ey in eyes), (k, i))
        # Inverse of continuous source -> padded plate -> final raster (geometric coordinates).
        tx, ty = (u * nw / width - ox) * t['width'] / w, v0 * t['height'] / height
        require(0 <= tx < t['width'] and 0 <= ty < t['height'], (k, i))
        areas.append({
            'index': i, 'region': role, 'center_h_px': pair(u, v0), 'projected_center_target_px': pair(tx, ty),
            'center_margin_x_px': round(margin, 6), 'core_margin_x_px': round(inner, 6),
            'eye_origins_h_px': [pair(*xy) for xy in eyes],
            'sample_h_xyxy': rect, 'sample_overrun_left_right_px': [max(left - x1, 0), max(x2 - right, 0)],
            'sample_inside_fraction': round((min(x2, right) - max(x1, left)) / (x2 - x1), 9),
        })
    return {
        'method': method, 'native_source_key': source, 'native_canvas': [800, 600],
        'same_source_h': h, 'plate_release': new['采用桶'], 'plate_content_x': [left, right],
        'regions': areas, 'sample_crosses_seam': any(any(a['sample_overrun_left_right_px']) for a in areas),
        'scope': 'core_inside_original_width',
    }


ASUKA = {'asu20': 'asuka', 'asu21': 'summer', 'asu21a': 'summer_a', 'asu21b': 'summer_b'}



def exact_title(t, x, a, refs):
    k, uid = t['key'], t['label'].lower()
    title_id = 'ASU21' if uid in ('asu21a', 'asu21b') else uid.upper()
    n, lead = one(((i, parts[2].strip()) for i, line in enumerate(title_roles, 1)
                   if line.startswith('|') and len(parts := line.split('|')) >= 6
                   and title_id in parts[3].strip().split('、')), k)
    require(x['primary'] == [lead], k)
    refs.append(f'title_roles#L{n}')
    if uid in ASUKA:
        dest = 'project/art/' + ASUKA[uid] + '.png'
        row = one((i for i, line in enumerate(title_freeze, 1) if line.split() == [t['sha256'], dest]), k)
        line = 9 if uid == 'asu20' else 33
        require(Path(t['path']).name in task[line - 1] and Path(dest).name in task[line - 1], k)
        require(x['primary'] == x['people'] == ['渡来明日香'] and x['person_count'] == 1, k)
        refs.extend([f'title_freeze#L{row}', f'task#L{line}'])
        return {'method': 'title_frozen_file', 'title_file': dest, 'scope': 'same_file_title_record'}

    rec, tex, pts = title_sources[uid], textures[uid], points[uid]
    require(rec['sha256'] == t['sha256'] and rec['bytes'] == t['bytes'], k)
    require(Path(rec['src']).name == Path(t['path']).name, k)
    require(size(rec) == tex['dimensions'] == size(t), k)
    dest = rec['dest'].replace('res://', 'project/')
    freeze_line = one((i for i, line in enumerate(title_freeze, 1) if line.split() == [t['sha256'], dest]), k)
    refs.append(f'title_freeze#L{freeze_line}')
    require(tex['sha256_png_RGBA8'] == tex['sha256_ctex_RGBA8'] == a['rgba_sha256'], k)
    row = one((i for i, val in enumerate(poses, 1) if val.startswith('| ' + uid.upper() + ' |')), k)
    for name, pt in pts.items():
        require(sample[uid]['points'][name]['pt'] == pt
                and f'({pt[0]},{pt[1]})' in poses[row-1] and 0 <= pt[0] < 800 and 0 <= pt[1] < 600, k)
    actors = {name: pt for name, pt in pts.items() if name in ('primary', 'companion')}
    require(len(actors) == x['person_count'], k)
    if uid == 'hiy09':
        require('归鹫介' in poses[row-1], k)
    require(x['people'] == x['primary'] + (['千岁鹫介'] if uid == 'hiy09' else []), k)
    require(('companion' in actors) == (uid in ('ai_36a', 'ai_38', 'hiy09')), k)
    refs.extend([f'title_sources#id={uid}', f'textures#id={uid}', f'points#{uid}',
                 f'sample#sample/{uid}/points', f'poses#L{row}'])
    return {'method': 'title_frozen_points', 'title_id': uid, 'title_file': dest, 'actor_points_800x600': actors,
            'scope': 'same_file_title_regions'}


def native_regions(t, x, refs):
    k, source = t['key'], t['selected_source_key']
    cid = one((c for c, row in catalog.items() if row['asset_key'] == source
               and row['art_id'] in t['job_ids']), k)
    h = 'h:' + cid[3:]
    r = links[h]
    require(source == r['selected_source_key'] and origin(r, source) == origin(t, source), k)
    require(h != x['observed_key'] and r['sha256'] != t['sha256'] and size(r) == size(t), k)
    ident, filename, card, p = motion_record(h, source, [967, 725], x['person_count'], refs)
    require(ident == cid and p['input_sha256'] == origin(t, source)['original_sha256'], k)
    require(not p['scale_canvas_changed'] and filename not in replacement, k)
    require(x['people'] == x['primary'] == [coverage[cid]['actor']] and x['person_count'] == 2, k)
    require(x['review'] and x['unidentified_count'] == 1 and card['rect'] == [0, 0, 800, 600], k)
    areas = []
    for i, person in enumerate(card['people']):
        role, (u, v, rx, ry, *_) = first_field(person)
        require(0 <= u < 800 and 0 <= v < 600, (k, i))
        areas.append({
            'index': i, 'region': role, 'center_800x600': [u, v], 'radii_800x600': [rx, ry],
            'center_native_2x_px': pair(u * t['width'] / 800, v * t['height'] / 600),
            'box_reaches_left_edge': u - rx <= 0,
        })
    require([a['region'] for a in areas] == {'cg:cg_asu01a': ['head', 'head'],
            'cg:mis51': ['head', 'coat']}[cid], k)
    return {'method': 'same_original_parallel_2x', 'same_source_h': h, 'same_source_h_sha256': r['sha256'],
            'regions': areas, 'scope': 'same_native_size_distinct_files'}


def composition(k, x, refs):
    t = links[k]
    source = t['selected_source_key']
    require(k.startswith('a:') and t['selected_source'] == 'OTV' and source not in links[x['observed_key']]['source_keys'], k)
    a = full_master(t, [967, 725], 2, refs)
    if x['count_source'] == 'selected_title_record':
        proof = exact_title(t, x, a, refs)
    else:
        require(x['count_source'] == 'documented_composition', k)
        proof = native_regions(t, x, refs)
    return dict(proof, native_source_key=source, native_canvas=[967, 725])


def inspect():
    denominators = Counter()
    comparable = Counter()
    out = []
    for k, x in sorted(cast.items()):
        b = x['basis']
        if x['kind'] != 'cg' or not x['people'] or b not in ('same_source', 'approved_composition'):
            continue
        denominators[b] += 1
        if not x.get('observed_key'):
            continue
        comparable[b] += 1
        h = x['observed_key']
        t, o = links[k], links[h]
        if t['width'] * o['height'] == o['width'] * t['height']:
            continue
        require(o['sha256'] == visual[h]['sha256'] and x['sha256'] == t['sha256'], k)
        require(t['job_ids'] == o['job_ids'] and len(t['job_ids']) == 1, k)
        require(len(x['people']) + x['unidentified_count'] == x['person_count'], k)
        refs = [ref('cast', k), ref('links', k), ref('visual', h)]
        if b == 'same_source':
            proof = plate(k, x, refs)
        else:
            refs.append(ref('links', h))
            proof = composition(k, x, refs)
        differences = [name for name in ('people', 'primary', 'person_count') if x[name] != visual[h][name]]
        out.append({
            'key': k, 'label': t['label'], 'job_id': t['job_ids'][0], 'basis': b, 'count_source': x['count_source'],
            'sha256': x['sha256'], 'size': size(t), 'observed_key': h, 'observed_size': size(o),
            'observed_used_for_count': b == 'same_source', 'observed_differences': differences,
            'frozen_cast': {name: x[name] for name in ['people', 'primary', 'companions', 'person_count',
                            'unidentified_count', 'person_count_is_lower_bound', 'review', 'personal_routes']},
            **proof, 'evidence': refs,
        })
    require(denominators == {'same_source': 256, 'approved_composition': 28}, denominators)
    require(comparable == {'same_source': 256, 'approved_composition': 19}, comparable)
    require(Counter(r['basis'] for r in out) == {'same_source': 47, 'approved_composition': 15}, 'subset')
    same = [r for r in out if r['basis'] == 'same_source']
    approved = [r for r in out if r['basis'] == 'approved_composition']
    areas = [a for r in same for a in r['regions']]
    plates = {r['observed_key']: r['plate_release'] for r in same}
    eyes = [eye for a in areas for eye in a['eye_origins_h_px']]
    cross = [r['label'] for r in same if r['sample_crosses_seam']]
    require(len(plates) == 38 and len(areas) == 49 and len(eyes) == 62, 'regions')
    require(sorted(cross) == sorted('HIY09 KOB04 KOB04A KOB04B KOB04C NAR13 NAR13A NAR13B NAR13C'.split()), cross)
    require(sum(any(a['sample_overrun_left_right_px']) for a in areas) == 10, 'boxes')
    require(sum(r['frozen_cast']['review'] for r in out) == 4, 'reviews')
    methods = Counter(r['method'] for r in out)
    require(methods == {'same_input_bytes': 37, 'same_native_full_master': 10, 'title_frozen_points': 9,
                        'title_frozen_file': 4, 'same_original_parallel_2x': 2}, methods)
    summary = {
        'version': 'WINGS-ART-01/cast_geometry-r01', 'inventory': len(cast),
        'named_cg_by_basis': denominators, 'with_observed_key': comparable,
        'unequal_ratios': Counter(r['basis'] for r in out), 'proof_methods': methods,
        'same_source': {
            'unique_h': len(plates), 'unique_h_release': Counter(plates.values()),
            'regions_by_target': Counter(a['region'] for a in areas),
            'center_x_margin_min_px': min(a['center_margin_x_px'] for a in areas),
            'core_x_margin_min_px': min(a['core_margin_x_px'] for a in areas),
            'eye_origins_by_target': len(eyes),
            'eye_x_margin_min_px': round(min(min(ex - 241, 1679 - ex) for ex, ey in eyes), 6),
            'sample_boxes_crossing_seam': sum(any(a['sample_overrun_left_right_px']) for a in areas),
            'sample_boxes_touching_vertical_extent': sum(a['sample_h_xyxy'][1] == 0 or a['sample_h_xyxy'][3] == 1080 for a in areas),
            'core_outside_width': sum(a['core_margin_x_px'] <= 0 for a in areas),
            'observed_annotation_differences': sum(bool(r['observed_differences']) for r in same),
            'sample_fraction_min': min(a['sample_inside_fraction'] for a in areas),
            'crossing_labels': sorted(cross),
        },
        'approved_composition': {
            'observed_sizes': Counter('x'.join(map(str, r['observed_size'])) for r in approved),
            'observed_16x9': sorted(r['label'] for r in approved if r['observed_size'] == [1920, 1080]),
            'selected_size': [1934, 1450], 'selected_native': [967, 725],
            'nonbinding_differences': {r['label']: r['observed_differences'] for r in approved if r['observed_differences']},
        },
        'unchanged_review_labels': sorted(r['label'] for r in out if r['frozen_cast']['review']),
        'labels_with_unnamed_people': sorted(r['label'] for r in out if r['frozen_cast']['unidentified_count']),
        'negative_checks': negative_checks(out),
        'scope': 'Follows recorded transforms and marked regions only. Untagged periphery was not inspected.',
    }
    return out, summary


def negative_checks(rows):
    """Isolated one-field perturbations to in-memory copies of metadata, always restored."""
    def key(label, method):
        return one((r['key'] for r in rows if r['label'] == label and r['method'] == method), label)
    old = key('HIY09', 'same_input_bytes')
    direct = key('AI_38', 'title_frozen_points')
    file_only = key('ASU21B', 'title_frozen_file')
    same_native = key('MIS51', 'same_original_parallel_2x')
    witness = cast[old]['observed_key']
    f = Path(links[witness]['path']).name
    master = art[(ROOT / links[direct]['path']).relative_to(ART).as_posix()]
    edge = cards['cg:hiy09']['people'][0]['head'][0]
    dest = next(i for i, line in enumerate(title_freeze) if line.endswith('project/art/summer_b.png'))
    cases = [
        ('source_substitution', direct, selected[direct], 'selected_source_key', 'other'),
        ('derivative_instead_of_master', direct, master['geometry'], 'target_canvas', [1920, 1080]),
        ('wrong_release_fingerprint', old, replacement[f], '新md5', 'invalid'),
        ('wrong_seam', old, quality[f], 'xl', '240'),
        ('overwide_core', old, edge, 6, 1.0),
        ('wrong_title_file', file_only, title_freeze, dest, 'different'),
        ('borrowed_companion', direct, cast[direct], 'people', list(visual[cast[direct]['observed_key']]['people'])),
        ('missing_region', same_native, coverage['cg:mis51'], 'people', 1),
    ]
    rejected = []
    for name, k, node, field, change in cases:
        previous = node[field]
        require(previous != change, name)
        node[field] = change
        try:
            (plate if k == old else composition)(k, cast[k], [])
        except ValueError:
            rejected.append(name)
        else:
            raise ValueError('undetected: ' + name)
        finally:
            node[field] = previous
    return rejected


def encode(obj, pretty=False):
    return (json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True,
                       indent=2 if pretty else None, separators=None if pretty else (',', ':')) + '\n').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--draft', action='store_true', help='Write a temporary check for comparison')
    parser.add_argument('--check', action='store_true', help='Recompute in memory and compare with sealed results')
    args = parser.parse_args()
    require(not (args.check and args.draft), 'choose one mode')
    load()
    rows, summary = inspect()
    files = {
        'checks.jsonl': b''.join(encode(row) for row in rows),
        'summary.json': encode(summary, True),
        'inputs.json': encode(INPUTS, True),
    }
    if args.draft:
        DRAFT.mkdir(exist_ok=True, parents=True)
        for name, data in files.items():
            (DRAFT / name).write_bytes(data)
    else:
        for name, data in files.items():
            require((OUT / name).read_bytes() == data, name)
        seal = ''.join(sha((OUT / name).read_bytes()) + '  ' + name + '\n'
                       for name in sorted([*files, 'README.md', 'recheck.py']))
        require((OUT / 'freeze.sha256').read_bytes() == seal.encode(), 'seal')
    print('OK', 'draft' if args.draft else 'sealed', len(rows), 'checks', len(INPUTS), 'inputs',
          sha(files['checks.jsonl']))


if __name__ == '__main__':
    sys.exit(main())
