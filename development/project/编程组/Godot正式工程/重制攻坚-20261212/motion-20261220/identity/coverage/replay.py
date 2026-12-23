"""Strictly local replay of the approved portrait call sites.
No dialogue expansion, frame capture, asset rendering, or production modification.
The caller supplies the workspace root as its current working directory.
"""
import gzip, json, hashlib, math, re, sys
from pathlib import Path
from collections import Counter, defaultdict
from copy import deepcopy
root = Path.cwd()
assert __debug__ and root.drive.upper() == 'X:' and (root / 'AGENTS.md').exists()
W = root / '工程/我们没有翅膀——格雷塔迦露德与柳木原'
F = W / '编程组/Godot正式工程/重制攻坚-20261212/motion-20261220'
I = root / '临时/Wingless-FullMotion-20261219/formal'
FI = F / 'identity'
II = I / 'identity'
B = I / 'base/project/formal'
G = root / '成品/我们没有翅膀 重制版'
D = G / 'formal_data'
FC = FI / 'coverage'
IC = II / 'coverage'
js = lambda v: json.dumps(v, ensure_ascii=False, separators=(',', ':'), sort_keys=True)

def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
pins = {}

def tracked(p):
    b = p.read_bytes()
    pins[p.relative_to(root).as_posix()] = hashlib.sha256(b).hexdigest()
    return b

def load(p):
    return json.loads(tracked(p))
identity = load(FI / 'seals/r01.json')
assert sha(FI / 'seals/r01.json') == 'ae645ebf5a7bdc4fb1fd4b422748cd61abe5c203b6e7217a54d7e0a100920cd3'

def frozen(mod, name, spec, version='r01'):
    for p in [F / mod / 'history' / version / 'project' / name, F / mod / 'project' / name]:
        if p.is_file() and sha(p) == spec['sha256']:
            return p
    raise ValueError((mod, name, version))

def table(n):
    k = 'motion/identity/' + n
    f = frozen('identity', k, identity['files'][k])
    return json.loads(f.read_bytes())
profiles = {k: v for n in sorted(identity['files']) if n.startswith('motion/identity/profile-') for k, v in table(n.split('/')[-1]).items()}
assert all((q['eligible'] for q in profiles.values()))
rated = set(load(D / 'age-rating-r01.json')['scenes'])

def source(src):
    a = table('source-' + src + '.json')
    assert not any((src + ':' + s in rated for s in a['scenes']))
    return {(scene, js(site), uid, role, a['views'][slot][1]): a['views'][slot] for scene, rows in a['scenes'].items() for site, uid, role, slot in rows}

def dic(obj):
    if isinstance(obj, dict):
        yield obj
        for z in obj.values():
            yield from dic(z)
    if isinstance(obj, list):
        for z in obj:
            yield from dic(z)
members = {x['path']: x for x in map(json.loads, tracked(I / 'base/members.jsonl').decode('utf-8').splitlines())}

def unpack(name):
    meta = members['formal/' + name]
    with (I / 'base/backup/Wingless.pck').open('rb') as fh:
        fh.seek(meta['offset'])
        data = fh.read(meta['bytes'])
    assert hashlib.sha256(data).hexdigest() == meta['sha256']
    return json.loads(data)

def compiled(src, sc=None):
    folder = D / ('ota-compiled-r01' if src == 'OTA' else '执行稿/r07')
    ix = source(src)
    chosen = {q[0] for q in ix}
    for p in load(folder / 'manifest.json')['scenes']:
        if p['source'] != src or p['scene'] not in chosen or (sc and sc != p['scene']):
            continue
        file = folder / p['file']
        assert sha(file) == p['sha256']
        d = load(file)
        yield (p['scene'], d)
events = []
refs = {}
routed = defaultdict(set)
stats = defaultdict(Counter)

def maprows(src):
    refs[src] = source(src)
    return sorted({k[0] for k in refs[src]})

def material(src, sc, site, q, point=None, priority=0, role=None):
    """No name inference. All five keys must agree with the signed source view."""
    uid = int(q['use_id']) if q['use_id'] != None else None
    key = q['asset_key']
    role = role or q['role']
    k = (sc, js(site), uid, role, key)
    v = refs[src].get(k)
    if v:
        routed[src].add(k)
    return dict(id=v[0] if v else None, uid=uid, pc=site, point=point, z=priority, key=key)

def sig(v):
    return (v.get('key'), v.get('point'), v.get('z'), v.get('fx'), v.get('opacity', 1)) if v else None

def pointcmp(prev, nxt):
    return 'unknown' if prev is None or nxt is None else 'same' if prev == nxt else 'changed'

def expose(src, sc, pc, method, before, after, bg0, bg1, time, mixture, **meta):
    """Compare observed layer keys at a command. Retain same-pose and cross-slot controls separately."""
    valid = {i: v for i, v in before.items() if v and v.get('id') and (v.get('opacity', 1) > 0)}
    for j, y in after.items():
        if not y or not y.get('id') or y.get('opacity', 1) <= 0:
            continue
        b = profiles[y['id']]
        for i, x in valid.items():
            a = profiles[x['id']]
            if a['character_id'] != b['character_id'] or a['actor_id'] != b['actor_id'] or x['id'] == y['id']:
                continue
            if i != j and (sig(before.get(j)) == sig(y) or sig(after.get(i)) == sig(x)):
                continue
            pose = a['pose_id'] != b['pose_id']
            changes = sorted(set((str(z) for z in set(before) | set(after) if z not in (i, j) and sig(before.get(z)) != sig(after.get(z)))))
            events.append(dict(src=src, scene=sc, pc=pc, method=method, slot=i, to_slot=j, character=a['character_id'], pose=pose, previous=x['id'], current=y['id'], previous_pose=a['pose_id'], current_pose=b['pose_id'], from_site=x['pc'], to_site=y['pc'], from_use=x['uid'], to_use=y['uid'], old_position=x['point'], new_position=y['point'], point=pointcmp(x['point'], y['point']), camera=a['camera'] != b['camera'], costume=a['outfit'] != b['outfit'], bg=pointcmp(bg0, bg1), old_bg=bg0, new_bg=bg1, other_layers=changes, prior_layers=len(before), new_layers=len(after), duration_ms=time, mixture=mixture, **meta))
    stats[src]['op:' + method] += 1

def ota_motion(v, mode, bag):
    k = v[0]
    if k not in bag:
        return
    a = bag[k]
    p = a['point']
    o = a.get('origin')
    d = a.get('size')
    for text in str(v[1]).split():
        t = re.sub('^[0-9]+', '', text).lstrip('BF')
        t = re.sub('[ZR][+-]?[0-9]+(?:\\.[0-9]+)?', '', t)
        alpha = re.search('O([0-9]+)', t)
        if alpha:
            a['opacity'] = int(alpha[1]) / 255
        t = re.sub('O[0-9]+|[$%_^\\[\\]]', '', t)
        if not t or t == '<>':
            continue
        q = re.fullmatch('([clr]|d|i?![lrcd]?)?((?:[<>+-][0-9]{0,3})*)', t)
        if not q:
            p = None
            continue
        seat = (q[1] or '').lstrip('i')
        if seat in ('c', 'l', 'r'):
            p = [dict(c=400, l=200, r=600)[seat], 600]
        elif seat:
            if o and d:
                if seat == '!r':
                    p = [1200 - o[0], 600]
                elif seat == '!l':
                    p = [400 - o[0] - d[0], 600]
                elif seat == '!c':
                    p = [400, 1200 - o[1]]
                elif p:
                    p = [p[0], 1200 - o[1] - (d[1] if seat == 'd' else 0)]
            else:
                p = None
        if p:
            for sign, mag in re.findall('([<>+-])([0-9]{0,3})', q[2]):
                p[int(sign in '+-')] += int(mag or 1) * 25 * (-1 if sign in '<-' else 1)
    a['point'] = p
    if mode == 81:
        a['motion'] = True

def ota_scan():
    """Logical front/spare. The 102 copy is not a general replacement of page 1 assets."""
    src = 'OTA'
    maprows(src)
    for sc, d in compiled(src):
        pages = [{}, {}]
        bg = [None, None]
        last = -1
        fx = [False, False]
        for s in d['steps']:
            if s.get('command') != 'ota.chapter_visual':
                continue
            site = s['origin']['site']
            op = site['opcode']
            pc = site['offset']
            a = s['args']
            assert pc > last
            last = pc
            if op in [-1, None]:
                continue
            assert a['guard']['kind'] == 'always'
            values = [w.get('signed', w.get('decoded')) for w in a['parameters']]
            v = [int(w) if type(w) == float else w for w in values]
            res = [z for z in dic(a['resources']) if z.get('site') == 'tob:' + str(pc) and z.get('asset_key')]

            def trans(time, kind, reason=''):
                expose(src, sc, pc, 'ota.' + str(op), pages[0], pages[1], bg[0], bg[1], time, kind, motion=any((x.get('motion') for b in pages for x in b.values())), effect=any(fx), reason=reason)
                pages.reverse()
                bg.reverse()
                fx.reverse()
            if op in (34, 35):
                n = v[1] or 0
                bg[n] = res[0]['asset_key'] if op == 34 else 'rgb:' + str(v[0])
                fx[n] = False
            elif op in (73, 102):
                k = v[0]
                target = 1 if op == 102 else v[3]
                if op == 102:
                    pages[1] = deepcopy(pages[0])
                    bg[1] = bg[0]
                    fx[1] = fx[0]
                table = pages[target]
                old = deepcopy(table)
                pr = old.get(k, {})
                point = pr.get('point', [400, 600])
                if not v[1]:
                    table.pop(k, None)
                else:
                    assert len(res) == 1
                    if v[2] != None and v[2] >= 0:
                        point = [[400, 600], [200, 600], [600, 600]][min(2, v[2])]
                    entry = material(src, sc, res[0]['site'], res[0], point)
                    if entry['id']:
                        view = refs[src][sc, js(res[0]['site']), entry['uid'], res[0]['role'], entry['key']]
                        entry['size'] = view[4]
                        entry['origin'] = view[5]
                    if pr.get('key') == entry['key']:
                        entry.update({j: pr[j] for j in ['opacity', 'motion'] if j in pr})
                    table[k] = entry
                if op == 102:
                    trans(v[3] or 300, 'cross')
                elif target == 0:
                    expose(src, sc, pc, 'ota.73', old, table, bg[0], bg[0], 0, 'replace')
                else:
                    stats[src]['prepared_73'] += 1
            elif op == 80:
                pages[v[0]] = {}
            elif op == 90:
                pages[1] = deepcopy(pages[0])
                bg[1] = bg[0]
                fx[1] = fx[0]
            elif op in (81, 82):
                ota_motion(v, op, pages[(v[3] if op == 81 else v[2]) or 0])
            elif op == 85:
                for k, x in pages[0].items():
                    if v[0] in (None, k):
                        x.pop('motion', None)
            elif op == 93:
                trans(v[0] or 1000, 'cross')
            elif op == 94:
                trans(v[1] or 1000, 'rule')
            elif op == 95:
                trans(v[1], 'style')
            elif op in (97, 101, 104):
                pages[1] = {}
                if op == 97:
                    bg[1] = 'rgb:0'
                    fx[1] = False
                elif op == 101:
                    bg[1] = res[0]['asset_key'] if res else None
                    fx[1] = False
                else:
                    bg[1] = bg[0]
                    fx[1] = fx[0]
                trans(v[2] if op == 101 else v[0] or 300, 'exit')
            elif op in (37, 47, 48, 59, 63):
                fx[0] = fx[1] = True

def records(src):
    allp = defaultdict(list)
    for folder in sorted((p for p in D.glob('presentation-otr-*/') if p.is_dir())):
        for p in sorted(folder.glob('s03c*.tob.json')):
            if p.stem not in {i[0] for i in refs[src]} or p.stem.startswith('s03c_06'):
                continue
            for pg in load(p).get('programs', []):
                for t in pg['source_records']:
                    allp[p.stem].append((t['origin_site']['start'], t['origin_site']['native'], t, pg, folder.name))
    return allp

def r06_scan():
    """Separate frame bindings including 06c. Exclude the historical overlapping live chain."""
    src = 'OTR'
    chosen = maprows(src)
    for sc, d in {**load(D / 'presentation-otr-aya06-r01.json')['scenes'], 's03c_06c.tob': load(D / 'presentation-otr-aya06c-opening-r05.json')['program']}.items():
        if sc not in chosen:
            continue
        frames = []
        for f in d['frames']:
            t = {}
            for k, v in f['layers'].items():
                a = v['asset']
                q = a.get('image_selection_request', {})
                if q:
                    assert q['asset_key'] == a['asset_key'] and q['scene'] == sc
                    t[int(k)] = material(src, sc, q['site'], q, [v['rect'][0] - a['geometry']['native_origin'][0] + 400, v['rect'][1] - a['geometry']['native_origin'][1] + 600], v.get('z', 0))
                else:
                    t[int(k)] = {'key': a.get('asset_key')}
            bg = f['bg'].get('asset_key', f['bg'].get('solid_color'))
            frames.append((t, bg))
        for group, rows in d['groups'].items():
            for row in rows:
                r = row.get('render')
                if not r:
                    continue
                fr, to = (frames[r['from']], frames[r['to']])
                origin = row['origin_site']
                t = r['effect']['type']
                expose(src, sc, origin['start'], 'aya06.' + origin['native'], fr[0], to[0], fr[1], to[1], r['ms'], 'cross' if t == -1 else 'rule' if t == -2 else 'effect', anchor=group, frames=[r['from'], r['to']], effect=t)

def rmore_scan(checkpoint=True):
    """Replay twice, with and without optional native page checkpoint restoration."""
    src = 'OTR'

    def page(sc, p):
        actors = {}
        bg = None
        if p.get('background'):
            b = p['background']
            o = b.get('image', b)
            q = o.get('resolver_request')
            bg = q['asset_key'] if q else None
        for actor in p.get('actors', []):
            o = actor['origin']
            q = o.get('resolver_request')
            if not q:
                continue
            point = actor.get('layout') or [[400, 600], [200, 600], [600, 600]][max(0, actor['placement'])]
            actors[actor['slot']] = material(src, sc, q['site'], q, point)
            actors[actor['slot']]['opacity'] = actor.get('alpha', 255) / 255
        return (actors, bg)
    for sc, rows in records(src).items():
        assert len({c[0] for c in rows}) == len(rows)
        pages = [{}, {}]
        bg = [None, None]
        fx = [False, False]
        last = None
        for pc, op, row, pg, folder in sorted(rows):
            assert row['source_condition']['kind'] == 'always'
            pin = row['portrait_recipe']
            q = row.get('resolver_request')
            v = row['source_operand_values']
            cp = pg.get('aya_checkpoint_front') or pg.get('aya_source_front_anchor') or {}
            if pg['id'] != last:
                check = [False, False]
                for i, proof in enumerate([cp, cp.get('spare', {})]):
                    if not proof:
                        continue
                    acts, bb = page(sc, proof)
                    if 'actors' in proof:
                        check[i] = True
                        if set(((k, v['key']) for k, v in pages[i].items())) != set(((k, v['key']) for k, v in acts.items())):
                            stats[src]['checkpoint_disagrees_' + str(i)] += 1
                        if checkpoint:
                            pages[i] = acts
                    if bb and checkpoint:
                        bg[i] = bb
                        fx[i] = bool(set(proof.get('background', {})) & {'crop', 'zoom', 'gray'})
                last = pg['id']

            def transition(ms, mix):
                expose(src, sc, pc, 'live.' + op, pages[0], pages[1], bg[0], bg[1], ms, mix, anchor=pg.get('host_anchor'), after_line=pg.get('after_line'), before_line=pg.get('before_line'), checkpoint=check[0], effect=any(fx), provider=folder)
                pages.reverse()
                bg.reverse()
                fx.reverse()
                check.reverse()
            if op in ['op73', 'op103']:
                k = pin['slot']
                n = 1 if op == 'op103' else pin['bank']
                assert pin['kind'] == 0
                if op == 'op103':
                    pages[1] = deepcopy(pages[0])
                    bg[1] = bg[0]
                    fx[1] = fx[0]
                    check[1] = check[0]
                prev = deepcopy(pages[n])
                old = prev.get(k, {})
                if not pin['path']:
                    pages[n].pop(k, None)
                else:
                    assert q and pin['asset']['asset_key'] == q['asset_key'] and (q['site'] == sc + '@' + str(pc))
                    point = old.get('point', [400, 600]) if pin['placement'] < 0 else [[400, 600], [200, 600], [600, 600]][pin['placement']]
                    item = material(src, sc, q['site'], q, point)
                    if old.get('key') == item['key']:
                        item['opacity'] = old.get('opacity', 1)
                    pages[n][k] = item
                if op == 'op103':
                    transition(v[3] or 300, 'cross')
                elif n == 0:
                    expose(src, sc, pc, 'live.op73', prev, pages[n], bg[n], bg[n], 0, 'replace', anchor=pg.get('host_anchor'), after_line=pg.get('after_line'), before_line=pg.get('before_line'), checkpoint=check[0], provider=folder)
                else:
                    stats[src]['prepared_73'] += 1
            elif op in ['op81', 'op82', 'op76'] and pin['slot'] in pages[pin['bank']]:
                k = pin['slot']
                bag = pages[pin['bank']]
                if 'aya_retail_absolute_anchor' in row:
                    bag[k]['point'] = row['aya_retail_absolute_anchor']
                elif op == 'op76':
                    bag[k]['point'] = None
                elif op == 'op82' and pin.get('retail_stage_anchor'):
                    b = pin['retail_stage_anchor']
                    bag[k]['point'] = [b[0] + pin.get('instant_dx', 0), b[1] + pin.get('instant_dy', 0)]
                else:
                    ota_motion([k, pin['path']], int(op[2:]), bag)
            elif op == 'op80':
                pages[v[0]] = {}
            elif op == 'op35':
                bg[v[1]] = q['asset_key']
                fx[v[1]] = False
            elif op == 'op36':
                bg[v[1]] = 'rgb:' + str(v[0])
                fx[v[1]] = False
            elif op == 'op90':
                pages[1] = deepcopy(pages[0])
                bg[1] = bg[0]
                fx[1] = fx[0]
                check[1] = check[0]
            elif op in ['op93', 'op94', 'op95', 'op96']:
                transition(v[0] if op == 'op93' else v[1], {'op93': 'cross', 'op94': 'rule', 'op95': 'style', 'op96': 'effect'}[op])
            elif op in ['op98', 'op99', 'op102', 'op105']:
                if op == 'op105':
                    pages[1] = {}
                    bg[1] = bg[0]
                    fx[1] = fx[0]
                elif op == 'op102':
                    bg[1] = q['asset_key']
                    fx[1] = False
                    if row.get('aya_native_clear_ec28') or row.get('verified_otr_tail_clear_spare') or row.get('aya_native_clear_title', {}).get('prep') == 'load_spare_background_then_apply_options_and_clear_all_spare_actors':
                        pages[1] = {}
                else:
                    bg[1] = 'rgb:' + ('0' if op == 'op98' else '16777215')
                    pages[1] = {}
                    fx[1] = False
                transition(v[2] if op == 'op102' else 300 if op == 'op105' else v[0], 'style' if op == 'op102' else 'exit')
            elif op in ['op38', 'op74', 'op48', 'op49', 'op50', 'op57', 'op58']:
                fx[1] = True

def np_scan():
    """Only _DrawBS creates a slot. Face bindings do not count as additional bodies."""
    src = 'NP'
    uses = unpack('np_r10_data/uses.json')

    def move(k, p):
        return p + k - (268435456 if k < 402653184 else 536870912) if 268435456 <= k < 536870912 else k
    for sc in maprows(src):
        program = unpack('np_r10_data/' + sc.split(':')[-1] + '.json')
        assert program['scene'] == sc
        shown = {}
        pending = {}
        bg = None
        eye = False
        shake = set()
        for st in program['steps']:
            n = st.get('np_node', {})
            s = n.get('semantics', {})
            rule = s.get('rule')
            v = s.get('source_push_order') or []
            pc = n.get('site', {}).get('CODE')
            if rule in ['draw_scene', 'draw_bg', 'fade_scene', 'draw_bustshot']:
                qs = {uses[str(uid)]['role']: uses[str(uid)] for uid in s['asset_uses']}
            if rule == 'draw_bustshot':
                q = qs['bustshot']
                assert q['scene'] == sc and q['site'] == n['site']
                off = (488, 96) if q['use_id'] in (717551, 717554) else (0, 0)
                k = v[0]
                entry = material(src, sc, q['site'], q, [v[4] + off[0], v[5] + off[1]], v[16] + k)
                if v[18]:
                    stats[src]['deferred'] += 1
                    pending[k] = entry
                else:
                    new = {**shown, k: entry}
                    expose(src, sc, pc, rule, shown, new, bg, bg, v[17], 'replace', entrance=v[7] != 0, shake=bool(shake))
                    shown = new
            elif rule in ['draw_scene', 'fade_scene', 'draw_bg']:
                b = next((qs[role]['asset_key'] for role in ['scene_main', 'scroll_scene_main', 'draw_bg'] if role in qs), None)
                if not b:
                    b = 'solid:' + (v[0]['sha256'][:10] if isinstance(v[0], dict) else 'black')
                tm = v[{'draw_bg': 6, 'draw_scene': 7, 'fade_scene': 2}[rule]]
                ms = 0 if eye else tm * 1.5 if tm >= 300 else tm
                new = shown if rule == 'draw_bg' else pending
                if pending:
                    stats[src]['install_with_' + rule] += 1
                expose(src, sc, pc, rule, shown, new, bg, b, ms, 'rule' if 'scene_wipe' in qs else 'cross', eye=eye, raw_ms=tm, shake=bool(shake))
                bg = b
                eye = False
                if rule != 'draw_bg':
                    shown = new
                    pending = {}
                    shake.clear()
            elif rule == 'move_bustshot' and v[0] in shown:
                row = shown[v[0]]
                row['point'] = [move(v[2], row['point'][0]), move(v[3], row['point'][1])]
                if v[7] >= 0:
                    row['opacity'] = v[7] / 256
            elif rule == 'fade_bustshot':
                shown.pop(v[0], None)
                shake.discard(v[0])
            elif rule == 'shake_bustshot':
                shake.add(v[0])
            elif rule == 'stop_bustshot_shake':
                shake.discard(v[0])
            elif rule == 'eyecatch':
                eye = True
            elif rule and 'scroll' in rule:
                bg = None
        stats[src]['pending_at_end'] += len(pending)

def otv_scan():
    """Pair actual actor_instance values and pose bindings with stage task bytes."""
    src = 'OTV'
    chosen = maprows(src)
    actor = {c['scene']: {v['source_site']['offset']: v for v in c['rows']} for c in load(D / 'character-program.candidate.json')['scenes'] if c['scene'] in chosen}
    stage = {c['scene']: c['rows'] for c in load(D / 'stage-program.candidate.json')['scenes'] if c['scene'] in chosen}
    assert set(actor) == set(stage) == set(chosen)
    for sc, rows in stage.items():
        shown = {}
        pending = {}
        bg = {}
        newbg = {}
        covered = False
        fx = set()
        for row in rows:
            pc = row['site']['offset']
            kind = row['kind']
            f = row['fields_first_occurrence']
            if kind.startswith('Character'):
                c = actor[sc][pc]
                assert c['kind'] == kind and c['task'] == row['task'] and (c['source_site'] == row['site'])
                if kind in ('CharacterOpen', 'CharacterOpenBS'):
                    table = pending if kind == 'CharacterOpenBS' else shown
                    old = table.copy()
                    for child in c['children']:
                        b = child['pose_binding']
                        k = child['actor_instance']
                        role = 'character_staged_pose' if kind == 'CharacterOpenBS' else 'character_pose'
                        req = material(src, sc, row['task'] + ':L' + str(row['site']['line']), b, child['fields']['Position'], child['fields'].get('Priority', old.get(k, {}).get('z', 0)), role)
                        assert b['use_id'] in row['all_original_use_ids']
                        table[k] = req
                    if kind == 'CharacterOpen':
                        expose(src, sc, pc, kind, old, shown, bg, bg, 0, 'replace', covered=covered, task=row['task'])
                    else:
                        stats[src]['staged'] += 1
                elif kind == 'CharacterDelete':
                    for k in [x['actor_instance'] for x in c['children']] if f.get('SpriteMax', 0) else list(shown):
                        shown.pop(k, None)
                elif kind == 'CharacterMove':
                    for child in c['children']:
                        k = child['actor_instance']
                        if k in shown:
                            shown[k]['point'] = child['fields']['Position'][:2]
            elif kind in ('SpriteBG', 'SpriteBS', 'Sprite'):
                table = newbg if kind == 'SpriteBS' else bg
                if kind == 'SpriteBG' and f.get('SpriteDelete', 1):
                    bg.clear()
                key = row['instance'] - (10000000 if kind == 'SpriteBS' else 0)
                item = next((z for z in row['bindings'] if z['role'] in ['stage-background', 'staged-picture', 'stage-sprite']))
                table[key] = [item['asset_key'], f.get('Position'), f.get('Priority')]
            elif kind in ('SpriteDeleteBG', 'SpriteDelete'):
                bg.pop(f['SpriteNumber'], None)
            elif kind == 'SpriteMove':
                k = f.get('SpriteNumber', f.get('Texture'))
                if k in bg:
                    bg[k][1] = f.get('Position')
            elif kind in ('InOut', 'InOut_Act'):
                tp = f['Type']
                m = 'cross' if kind == 'InOut' and tp == 0 else 'rule' if kind == 'InOut' else 'act'
                if kind == 'InOut_Act' and tp in [0, 7] and (f.get('Param') != 2):
                    m = 'cross'
                tm = round(1000 * (2 * math.ceil(f['Time'] / 8) if m == 'act' else 2 * f['Time'] if m == 'rule' else f['Time']) / 60, 3)
                expose(src, sc, pc, kind, shown, pending, deepcopy(bg), deepcopy(newbg), tm, m, source_type=tp, param=f.get('Param'), time_ticks=f['Time'], covered=covered, task=row['task'])
                if pending:
                    stats[src]['with_staged_' + kind] += 1
                shown = pending
                pending = {}
                bg = newbg
                newbg = {}
            elif kind == 'FadeOut':
                covered = f['Color'][-1] == 255
                if f['SpriteDelete'] == 1:
                    bg.clear()
                    newbg.clear()
                    shown.clear()
                    pending.clear()
            elif kind == 'FadeIn':
                covered = False

def pre_movement(item, cmd, now):
    o = item.get('origin')
    s = item.get('size')
    point = item.get('point')
    fade = ''
    for token in re.findall('![clr]|a-?\\d+|[iobfclr]|[<>+\\-]\\d*|[\\[\\]$_^%]\\d*', cmd):
        c = token[0]
        if c in 'clr':
            point = [dict(c=400, l=200, r=600)[c], 0]
        elif c == '!':
            point = None if not s or not o else {'l': [400 - s[0] - o[0], 0], 'r': [1200 - o[0], 0], 'c': [400, 600 - o[1]]}[token[1]]
        elif c in '<>+-' and point:
            point[int(c in '+-')] += int(token[1:] or 1) * 25 * (-1 if c in '<-' else 1)
        elif c in 'io':
            fade = c
        elif c in 'bf':
            item['z'] = c
    if fade:
        item['opacity'] = int(fade == 'i')
    item['point'] = point
    item['moving'] = not now

def pre_scan():
    """Reuse the pinned 49-stage admission map. Keep inherited slots through page operations."""
    src = 'Prelude'
    maprows(src)
    e = load(I / 'reviews/actors-r01/prelude.json')
    assert e['role_table'] == identity['files']['motion/identity/source-Prelude.json']['sha256']
    strict = {(s, pc, slot, fr, to) for s, fp, slot, fr, char, fpose, pc, to, pose, ms in e['pairs']}
    for sc, (stage, h, admit, h2, total) in e['scene_map'].items():
        p = G / 'prelude-source' / stage
        a = D / 'prelude-image-admission/scenes' / admit
        assert sha(p) == h and sha(a) == h2
        rows = load(p)['rows']
        calls = load(a)['calls']
        pages = [{}, {}]
        bg = [None, None]
        fx = [False, False]
        guard = False
        for seq, t in enumerate(rows):
            op = t['method']
            v = t['args']
            pc = t['pc']
            n = v.get('group', 0)
            slot = v.get('slot', 0)
            if t['disposition'] == 'hold':
                guard = True
            if t['disposition'] != 'candidate':
                continue
            if t.get('guard_requirements'):
                guard = True

            def swap():
                expose(src, sc, pc, 'pre.' + op, pages[0], pages[1], bg[0], bg[1], v['duration_ms'], v.get('transition', 'scroll'), guard=guard, motion=any((a.get('moving') for p in pages for a in p.values())), effect=any(fx))
                pages.reverse()
                bg.reverse()
                fx.reverse()
            if op in ['copy', 'actor_clear_slot_cross', 'actor_pose_cross', 'actor_clear_cross']:
                pages[1] = deepcopy(pages[0])
                bg[1] = bg[0]
                fx[1] = fx[0]
            table = pages[n]
            if op in ['actor_prepare', 'actor_pose_cross']:
                old = deepcopy(table)
                prior = old.get(slot, {})
                call = calls[str(pc)]
                assert call['method'] == op and (not call['held'])
                q = next((o['request'] for o in call['rows'] if o['request']['asset_key'] == v['asset_key']))
                item = material(src, sc, q['site'], q, prior.get('point', [400, 0]), prior.get('z', slot))
                item['opacity'] = prior.get('opacity', 1)
                if item['id']:
                    proof = refs[src][sc, js(q['site']), q['use_id'], q['role'], q['asset_key']]
                    item['origin'] = proof[5]
                    item['size'] = proof[4]
                else:
                    stats[src]['unregistered_nonportrait'] += 1
                place = v.get('placement', -1)
                if place >= 0:
                    item['point'] = [[400, 0], [200, 0], [600, 0]][place]
                table[slot] = item
                if op == 'actor_pose_cross':
                    swap()
                elif n == 0:
                    expose(src, sc, pc, 'pre.actor_prepare', old, table, bg[0], bg[0], 0, 'replace', guard=guard)
                else:
                    stats[src]['prepared'] += 1
            elif op in ['actor_clear_cross', 'actor_clear_slot_cross']:
                if op == 'actor_clear_cross':
                    pages[1] = {}
                else:
                    pages[1].pop(slot, None)
                swap()
            elif op == 'actor_clear_slot':
                table.pop(slot, None)
            elif op == 'clear_group':
                pages[n] = {}
            elif op in ['shot_named', 'shot_numbered', 'bg_prepare', 'solid_prepare', 'fade_solid', 'fade_black']:
                bg[n] = v.get('asset_key', 'rgb:' + str(v.get('packed_color', v.get('solid', 0))))
                fx[n] = False
                if v.get('clear_actors'):
                    pages[n] = {}
                if op not in ['bg_prepare', 'solid_prepare']:
                    swap()
            elif op in ['cross', 'scroll']:
                swap()
            elif op == 'flash':
                pages[1] = {}
                bg[1] = None
            elif op.startswith('background_'):
                fx[n] = True
            elif slot in table:
                item = table[slot]
                if op == 'actor_place':
                    if v['mode'] == 0:
                        item['point'] = [[400, 0], [200, 0], [600, 0]][v['placement']]
                    elif v['mode'] == 1:
                        pre_movement(item, ['!c', '!l', '!r'][v['placement']], True)
                elif op == 'actor_place_absolute':
                    item['point'] = [v['x'], v['y']]
                elif op in ['actor_raise', 'actor_lower']:
                    item['z'] = v['source_rank']
                elif op in ['actor_processing', 'actor_zoom']:
                    item['fx'] = pc
                elif op in ['actor_motion_direct', 'actor_motion']:
                    pre_movement(item, v['motion'], op == 'actor_motion_direct')
                elif op == 'actor_wait':
                    item['moving'] = False
    for v in events:
        if v['src'] == src:
            v['adjacent_evidence'] = (v['scene'], v['pc'], v['slot'], v['previous'], v['current']) in strict

def sample_targets(events):
    keys = {'s03c_07a.tob': [4714], 's03c_08c.tob': [6225], 's03c_10b.tob': [12494], 's03c_06a.tob': [10972], 'p04_01c.sob': [20528], '02_03i.sob': [4164], '02_02a.sob': [4412, 5744, 24580], 'M03_01': [11200], '11_1b': [10549, 14120, 17181], 'np-v101-bgi1539:data01100.arc:a03_a0': [47264], 'np-v101-bgi1539:data01100.arc:a05_b0': [6012], 'np-v101-bgi1539:data01100.arc:a05_c0': [3288]}
    picks = [v for v in events if v['scene'] in keys and v['pc'] in keys[v['scene']] and (v['slot'] == v['to_slot']) and v['pose']]
    assert sum(map(len, keys.values())) == len({(v['scene'], v['pc']) for v in picks})
    note = {'method': 'Program-command and page pairs. Static review only. Guard or camera motion may make a row invisible. The samples are test targets, not observations.', 'identity': sha(FI / 'seals/r01.json'), 'base': sha(I / 'base/backup/Wingless.pck'), 'prelude_pairs': sha(I / 'reviews/actors-r01/prelude.json'), 'samples': sorted(picks, key=lambda t: (t['src'], t['scene'], t['pc'], t['slot']))}
    return (js(note) + '\n').encode()
