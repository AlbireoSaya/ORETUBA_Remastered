"""S6 offline evidence. Run from anywhere with Python -B -X utf8 audit.py [--write].
Reads metadata, the pinned retail instruction ranges, and ordinary EF05C PNG
dimensions only. No game, save data or decoding of any other picture.
"""
import argparse
import json
import hashlib
import math
import re
import struct
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'Galgame.md').is_file())
TEMP = ROOT / '临时/Wingless-Stage210-20261220'
DATA = ROOT / '成品/我们没有翅膀 重制版/formal_data'
BASE = ROOT / '临时/Wingless-CGBreath-20261220/release/breath01/Wingless.pck'
OT = ROOT / '工程/我们没有翅膀/解包/SCRIPT'
R = ROOT / '工程/我们没有翅膀R/语料/R版SCRIPT'
PROOF = Path('X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otr-20261121')
RETAIL = ROOT / '备份/我们没有翅膀R-安装介质/SET_UP/ORETUBAR.EXE'
SCREEN = '41b9797a629eebe1d35a27ee7afa8a6c506cb76ef54b11c26e41650e74809a8e'
F483 = 'f483d94b663512c9415f2f26e34bdab879681396f5d1ac634d66f0d487f88221'
TARGET = 's03c_06a.tob'
R_ANCHOR = [1, 0, 400, 3000, 1, None, 1000, 1000, None]
OT_WORDS = [1, 1, 0, 400, 3000, 0, 1000, 1000, 0]
EF = re.compile(r'ef05[a-d]?\.', re.I)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def pin(path, expected=None):
    data = path.read_bytes()
    if expected:
        assert sha(data) == expected, path
    return data
def read(p):
    return json.loads(pin(p))
def packed():
    records = {}
    with BASE.open('rb') as f:
        assert hashlib.file_digest(f, 'sha256').hexdigest() == F483
        f.seek(32)
        index, = struct.unpack('<Q', f.read(8))
        f.seek(index)
        for _ in range(struct.unpack('<I', f.read(4))[0]):
            length, = struct.unpack('<I', f.read(4))
            name = f.read(length).rstrip(b'\0').decode()
            off, size, md, flags = struct.unpack('<QQ16sI', f.read(36))
            if name.endswith(('.gd', '.gdshader', '.gdshaderinc')):
                records[name] = (112 + off, size, md)
        out = {}
        for k, (off, size, md) in records.items():
            f.seek(off)
            b = f.read(size)
            assert hashlib.md5(b).digest() == md
            out[k] = b.decode()
    return out

def sob(p):
    b = pin(p)
    if b[:4] != b'SOB0':
        return None
    u = lambda offset: struct.unpack_from('<I', b, offset)[0]
    start = 16 + u(4)
    ptr, tables = 8, []
    for _ in range(6):
        n = u(ptr)
        ptr += 4
        tables.append({u(i): u(i + 4) for i in range(ptr, ptr + 8*n, 8)})
        ptr += 8*n
    assert ptr == start - 8
    return b[start:], tables[3]

def call_inputs(body, pc):
    row = struct.unpack_from('<18I', body, pc-72)
    assert set(row[::2]) == {8}, (pc, row)
    return list(row[1::2])

def r_proof():
    old = PROOF / 'stage-haze/r01'
    manifest = json.loads(pin(old / 'manifest.json', '8fdc456903cf763f5aadf7dfab1732f23558baeb8db5cf7c49223251305d90bc'))
    evidence = json.loads(pin(old / 'evidence.json', 'a36f84070c4412c47f935dfe8089a80f0cf98171c70017037f6964cdc024bd2e'))
    pin(PROOF / 'review/stage-haze-r01/review.md', '3ba499ca609596fc3db4b9a25a91e8b546d4d07beab19b67efec32bfe4f47cc1')
    b = pin(RETAIL, 'b26795b15a5b8a1f58102d30dcd60ae2b04cd19a6a936cd7024f55993a8ebf33')
    pe, = struct.unpack_from('<I', b, 0x3c)
    first = pe + 24 + struct.unpack_from('<H', b, pe + 20)[0]
    virtual, raw_len, raw = struct.unpack_from('<III', b, first + 12)
    def region(va, n):
        pos = va - 0x400000 - virtual + raw
        assert raw <= pos and pos + n <= raw + raw_len
        return b[pos:pos+n]
    for frame in manifest['original_ranges']:
        assert sha(region(int(frame['start'], 16), frame['length'])) == frame['sha256']
    selected = {}
    for lo, hi in [(0x488940, 0x4889e3), (0x49787d, 0x49795e), (0x497b50, 0x497e75)]:
        selected[f'{lo:x}..{hi:x}'] = sha(region(lo, hi-lo))
    assert region(0x4889a4, 2) == bytes.fromhex('d9ff')
    assert region(0x49787d, 5) == bytes.fromhex('b800000002')
    assert region(0x497d7d, 3) == bytes.fromhex('c1f909')
    trial = evidence['trials'][0]
    assert trial['args'] == R_ANCHOR
    sampled = []
    for frame in trial['frames']:
        ms = frame['clock'] - trial['frames'][0]['clock']
        for event in frame['events']:
            if event[0] == 'native_haze_frame':
                assert event[-2:] == [ms%3000*400//3000, min(ms, 1000)*512//1000]
                sampled.append([ms] + event[-2:])
    return evidence['inventory']['records'], {'retail':sha(b), 'rechecked_regions':len(manifest['original_ranges']),
            'row_and_table':selected, 'fixture_clock_ms_phase_gain':sampled}

def r_all(records, execution, nav):
    paths = sorted(R.glob('*.tob'))
    expected = {(n+'.tob', offset):(end, h, args) for n, offset, end, h, args in records}
    seen, stops = [], 0
    for path in paths:
        b = pin(path)
        stops += b.count(b'[ \x40\0\0\0')
        for m in re.finditer(re.escape(b'[ \x3c\0\0\0'), b):
            pc = m.start()
            end, h, args = expected[path.name, pc]
            assert sha(b[pc:end]) == h
            seen.append({'scene':path.name, 'pc':pc, 'record_sha256':h, 'args':args,
                'same_form':args == R_ANCHOR, 'r07':path.name in execution['OTR'],
                'chapter':('OTR:'+path.name) in nav, 'uses_target_shader':path.name == TARGET and pc == 2263})
    assert len(paths) == 418 and len(seen) == 24 and stops == 116
    assert {x['scene'] for x in seen if x['chapter']} == {TARGET}
    return {'tob':len(paths), 'op64':stops, 'op60':seen}

def ot_all(execution, nav):
    common = read(DATA / 'presentation-ot-stage-v1.json')['scenes']
    primary = read(DATA / 'presentation-ot-source-visual-program-v1.json')['scenes']
    whole = read(DATA / 'presentation-ot-whole-owner-program-v1.json')['scenes']
    cues = read(DATA / 'presentation-ot-approx-cues-v1.json')['scenes']
    live = {a['id'] for s in cues for x in s['before'] for a in x['actions'] if a.get('status') == 'selected'}
    modes = {}
    for s in primary + whole:
        prev = None
        for action in s['actions']:
            for op in action['operations']:
                if op['method'] == 'stage_visual' and op['args'].get('op') == 'prepare':
                    prev = (action, op)
                if op['args'].get('op') != 'haze_begin':
                    continue
                site = action['origin_site']
                assert site['callee'] == 73376
                entry = {'method':'nonstar_unchanged', 'live_cue':action['id'] in live,
                         'anchor':action['anchor'], 'args':action['raw_stack'][::-1]}
                if prev and EF.search(prev[1]['args'].get('asset_key','')):
                    a, visual = prev
                    key = visual['args']['asset_key']
                    binding = visual['bindings'][key]
                    assert binding['asset_key'] == key and binding['geometry']['native_size'] == [800,600]
                    assert binding['geometry']['native_origin'] == [0,0]
                    assert visual['args']['group'] == 1 and op['args']['group'] == 1
                    assert entry['live_cue'] and a['id'] in live and entry['args'] == OT_WORDS
                    assert sha(pin(OT / s['scene'])) == s['source_sha256']
                    entry.update(method='ef05_row_fix', prepare_pc=a['origin_site']['offset'],
                                 key=key, raster=binding['geometry']['raster_size'])
                modes[s['scene'],site['offset']] = entry
    for s in common:
        for x in s['before']:
            for a in x['actions']:
                if a.get('args',{}).get('op') == 'haze_begin':
                    assert a['args']['wave'] == [1,0,10]
                    modes[s['scene'],a['origin']['site']['offset']] = {'method':'existing_row_cos','args':OT_WORDS}
    modes['s01_01a.sob',724] = {'method':'existing_opening_table','args':OT_WORDS}
    count = 0
    sites = []
    for scene in sorted(execution['OT']):
        data = sob(OT / scene)
        if data is None:
            continue
        count += 1
        body, calls = data
        for ptr, value in calls.items():
            if value != 73376:
                continue
            pc = ptr-4
            row = modes[scene,pc]
            assert call_inputs(body,pc) == row['args']
            sites.append({'scene':scene,'pc':pc,'chapter':('OT:'+scene) in nav,**row})
    assert len(sites) == len(modes) == 23
    return {'ot_sob0':count,'calls':sites}

def galleries(execution, nav):
    folder = DATA / 'image-library'
    entries = read(folder / 'index.json')['scenes']
    matches, old = [], []
    for x in entries:
        for item in json.loads(pin(folder / x['file'], x['sha256']))['selections']:
            q = item['request']
            if EF.search(str(q.get('asset_key',''))):
                matches.append({k:q[k] for k in ['source','scene','site','role','asset_key']})
    for src, batch in execution.items():
        for entry in batch.values():
            steps = read(DATA/'执行稿/r07'/entry['file'])['steps']
            for a in steps:
                if EF.search(str(a.get('media',{}))):
                    old.append({'source':src,'scene':entry['scene'],'step':a['id'],'media':a['media']})
    assert len(matches) == 30
    ota = []
    files = sorted((DATA / 'ota-compiled-r01/scenes').glob('*.json'))
    for f in files:
        a = read(f)
        for r in a['steps']:
            if 'bg_haze' in str(r):
                assert r['origin']['site']['opcode'] == 59
                ota.append({'scene':a['scene'],'pc':r['origin']['site']['offset'],
                            'parameters':[x.get('raw_u32') for x in r['args']['parameters']]})
    assert len(ota) == 12
    pre = []
    prefiles = sorted((DATA/'prelude-chapters/source').glob('*.sob'))
    for f in prefiles:
        x = sob(f)
        if not x:
            continue
        body, calls = x
        for i, callee in calls.items():
            if callee == 64888:
                pre.append({'scene':f.name,'pc':i-4,'args':call_inputs(body, i-4),
                            'ef05': b'PIC\\EF05.ELG' in body.upper()})
    return {'library_scenes':dict(Counter(x['source'] for x in entries)),'ef05':matches,
            'r07_scenes':{k:len(v) for k,v in execution.items()},'r07_media_hits':old,
            'ota_compiled':len(files), 'ota_haze':ota,'prelude_scripts':len(prefiles),'prelude_haze':pre}

def r_entry():
    proof = read(DATA/'presentation-otr-06a-haze-preview-v1.json')
    scene = read(DATA/'presentation-otr-aya06-r01.json')['scenes'][TARGET]
    raw = pin(R/TARGET, '395856960c0a3ab32ab99df8abc5776006c8f06bdb8781e6400a75afc28309d4')
    assert raw == pin(DATA/'otr-donors'/TARGET)
    assert sha(raw) == scene['source_sha256'] == proof['source_sha256']
    path = proof['source_paths']
    entry = []
    for v in path['entry_records'] + path['stop_records']:
        loc = v['origin_site']
        assert sha(raw[loc['start']:loc['end']]) == loc['sha256']
        entry.append([loc['start'],v['command'],v['source_operand_values']])
    assert [i for i,v in enumerate(scene['frames']) if v['haze']] == [1]
    assert scene['groups']['line-2'][5]['render']['ms'] == 2000
    assert scene['groups']['line-9'][1]['render']['ms'] == 1000
    bg = scene['frames'][1]['bg']
    geom = bg['geometry']
    assert geom['native_size'] == [800,600] and geom['raster_size'] == [1920,1440]
    assert geom['native_origin'] == [0,0] and bg['asset_key'] == 'OTR:pic.lpk:ef05c.elg'
    native = geom['native_bindings']['decode_provenance']
    png = pin(Path(native['decoded_file']), native['decoded_file_sha256'])
    assert list(struct.unpack_from('>II',png,16)) == geom['native_size']
    return {'original':sha(raw),'raw_entry_exit':entry,'ordinary_bg_sha256':sha(png),
            'native':geom['native_size'],'raster':geom['raster_size'],'phase_lines':[2,8],
            'user_screen_sha256':SCREEN}

def source_check(old):
    candidate = HERE / 'project/formal'
    linked = HERE.parent / 'firstframe/project/formal/otr_aya06_runtime.gd'
    out = {f.name:sha(pin(f)) for f in sorted(candidate.glob('*'))}
    require = {
        'otr_aya06_runtime.gd': '159d46d689a628b03e5e5c2a7a896dd9566172841dfd4c3696d3b2c12735befe',
        'chapter01_haze.gd': 'f9edc2ff89e7615f41babd593da94f8e1b35689386e815632e0fe299c41102d9',
        'otr_06a_haze_preview.gdshader':'585de36571cb8fb6d6822504265c8b14cebe9e9a63fd7a46064ed1be6c59030d',
        'otr_06a_haze_preview.gd':'8e03c62a0611db4e25c755c067c63728da1471b476435441f3ca84cb3237b622',
        'ot_approx_background_effects.gd':'3c9491197a0d9f5e47dbc5a9ab936ca0ab5983f7a36f0c94538b946420e51e85'}
    for name, expected in require.items():
        assert sha(old['formal/'+name].encode()) == expected
    runtime = linked.read_text('utf8')
    assert '_haze_rows.publish(material, elapsed)' in runtime
    assert runtime.count('preload("res://formal/otr_06a_haze_rows.gd").new()') == 2
    assert '_haze_start = _clock' in runtime
    legacy = (candidate/'otr_06a_haze_preview.gd').read_text('utf8')
    assert legacy.count('_haze_rows.publish(') == 2
    shader = (candidate/'otr_06a_haze_preview.gdshader').read_text('utf8')
    ot_effect = (candidate/'ot_approx_background_effects.gd').read_text('utf8')
    assert 'source_phase_index * 0.125' not in shader and 'sin(' not in shader
    assert 'texelFetch(shifts' in shader and 'texelFetch(shifts' in ot_effect
    assert 'if(star_rows)' in ot_effect and 'p.x+=haze*0.018*sin' in ot_effect
    queries = {'old_phase_multiplier':r'source_phase_index\s*\*\s*0\.125',
               'old_16_lattice':r'lattice\.y\s*\*\s*1\.17',
               'other_xy_approx':r'(?:strength|haze)\s*\*\s*0\.018\s*\*\s*sin',
               'shader_hosts':r'preload\("res://formal/otr_06a_haze_preview\.gdshader"\)',
               'phase_index_writers':r'set_shader_parameter\("source_phase_index"'}
    hits = {q:sorted(k for k,t in old.items() if re.search(rx,t)) for q,rx in queries.items()}
    assert hits['old_phase_multiplier'] == hits['old_16_lattice'] == ['formal/otr_06a_haze_preview.gdshader']
    return {'scripts_scanned':len(old),'formula_and_hosts':hits, 'base':require,'project':out,
            's8_dependency':'firstframe/project/formal/otr_aya06_runtime.gd, three row hooks present'}

def numeric():
    # Independent scalar reference for signed 16.16 arithmetic and clipped retained pixels.
    span = 400
    step = 0x2000000 // span
    table = []
    for j in range(span):
        a = ((j * step) >> 16) & 511
        q = min(a,512-a)
        if q == 128:
            val = 0
        else:
            val = int(math.cos(math.tau * min(q,256-q)/512)*65536)*(1 if q < 128 else -1)
        table.append((val * 10) >> 16)
    assert table == [(int(math.cos(math.tau*((step*i)>>16)/512)*65536)*10)>>16 for i in range(400)]
    assert (min(table),max(table)) == (-10,10)
    assert [t * 400//3000 for t in (0,100,500,1000,1500)] == [0,13,66,133,200]
    assert [(t%3000)*400//3000 for t in range(3000)] == [(t%3000)*400//3000 for t in range(3000,6000)]
    assert [512-512*t//1000 for t in [0,500,999,1000]] == [512,256,1,0]
    # Explicitly test first/last ten columns and both center-band extremes.
    xs = list(range(10)) + [10,400,789] + list(range(790,800))
    prior = [[0]*21 for _ in range(600)]
    native = [[0]*len(xs) for _ in range(600)]
    skipped = checks = 0
    for tick in range(400):
        for y in range(600):
            shift = table[(tick+y)%400]
            if 0 <= y+shift < 600:
                prior[y][10] = shift
                for x in range(10):
                    if x+shift >= 0: prior[y][x] = shift
                    if x+790+shift < 800: prior[y][11+x] = shift
            for j,x in enumerate(xs):
                if 0 <= y+shift < 600 and 0 <= x+shift < 800:
                    native[y][j] = shift
                else:
                    skipped += 1
                band = x if x < 10 else x-779 if x >= 790 else 10
                assert native[y][j] == prior[y][band]
                checks += 1
    return {'span':span,'period_ms':3000,'old_components_cycles_in_3s':[round(400*0.125*e/math.tau,5) for e in (1,0.77,0.83,1)],
            'peak_axis_native_px':[-10,10], 'peak_axis_hd_px':[-18,18],
            'raster_1920x1440_texels_per_native_px':2.4,'phase_count':len(table),
            'phase_table_sha256':sha(struct.pack('<400b',*table)),'samples':checks,'retained_samples':skipped}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    execution = {}
    for x in read(DATA/'执行稿/r07/manifest.json')['scenes']:
        execution.setdefault(x['source'],{})[x['scene']] = x
    nav = read(DATA/'流程图/chapter-directory-r01.json')['chapters']
    old = packed()
    records, proof = r_proof()
    report = {'ticket':'S6','baseline':F483,'source':source_check(old),'r_entry':r_entry(),
              'retail_proof':proof,'R':r_all(records,execution,nav),'OT':ot_all(execution,nav),
              'other':galleries(execution,nav),'numeric':numeric()}
    blob = (json.dumps(report,ensure_ascii=False,indent=2,sort_keys=True)+'\n').encode()
    target = HERE / 'coverage.json'
    if args.write:
        with target.open('xb') as f: f.write(blob)
    assert target.read_bytes() == blob
    print('PASS',sha(blob),report['source']['formula_and_hosts'],
          Counter(r['method'] for r in report['OT']['calls']),report['other']['prelude_haze'])
if __name__ == '__main__':
    main()
