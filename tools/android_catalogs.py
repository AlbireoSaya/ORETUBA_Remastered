"""Qualify beta1's four precomputed catalogs for a verified, single Android APK.

Run after the media converters and refresh_pins, before writing the APK.
The converters authenticate physical data. This module separately checks the
original script closures, the catalog inputs, and the allowed representation
changes. It never issues pixel receipts or changes a scene or playback hash.
"""
from compression import zstd
import hashlib
import json
import re
import struct
import zipfile

import android_art as art
import android_sound as sound

# Order matters. Optional owners include both catalog readers in their closure.
SCENES = 'formal/ot_approx_scene_catalog.gd'
CUES = 'formal/session_cue_catalog.gd'
STAGE = 'formal/main_opening_stage_witness.gd'
OPTIONAL = 'formal/presentation_optional_inputs.gd'
# Exact reviewed readers. The original closure hashes are read from these files.
READERS = {
    SCENES: ('0558e3af0c7424741744ef8007ecf2c2d1c112006d4e43bf8bf6c6e5d4ebf827',
             'VALIDATORS', 'A1_EXTRA', 'A1_RAW_SHA256'),
    CUES: ('a7421c34e53ab7c441bbdd5c8ee172772270841fb1331299eb97de5a2cd0ce13',
           'VALIDATORS', 'A1_EXTRA', 'A1_RAW_SHA256'),
    STAGE: ('e5b3f298878ac22f080261a4e5f887a069a8d119f7b3e339ee2b32a9b6a1a038',
            'VALIDATORS', 'VALIDATOR_RESOURCES', 'SOURCE_VALIDATORS_SHA256'),
    OPTIONAL: ('1c044e9101a9d9c63ea383601ad1422bb6288df45bfe3932c588db4c1656425d',
               'CODE_SCRIPTS', 'CODE_RESOURCES', 'SOURCE_CODE_SHA256'),
}
# Only guards inserted by android_template.guard_sizes within these closures.
GUARDS = {
    'fast/archive.gd': ('path', 'path+".wfc"'),
    'fast/sound.gd': ('path',),
    'fast/treatments.gd': ('path',),
}
ART = 'fast/art.idx'
VOICES = 'fast/voices.idx'
PINS = 'fast/pins.gd'
SOUND = 'fast/sound.gd'
INDEX = 'fast/sound.idx'
IDENTITY = 'fast/sound_identity.gd'
MUTABLE = {ART, VOICES, PINS, SOUND, INDEX, IDENTITY}


def _check(ok, label):
    if not ok:
        raise ValueError('Android catalog qualification failed: ' + label)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _chain(items):
    return _sha('\n'.join(items).encode())


def _array(text, name):
    body = re.search(rf'const {name} := \[(.+?)\]', text, re.S)[1]
    return re.findall(r'"([^"]+)"', body)


def _pin(text, name):
    return re.search(rf'const {name} := "([a-f0-9]{{64}})"', text)[1]


def _original(name, raw):
    for argument in GUARDS.get(name, ()):
        call = f'FileAccess.get_size({argument})'
        guard = f'({call} if FileAccess.file_exists({argument}) else -1)'.encode()
        _check(raw.count(guard) == 1, name + ' size guard')
        raw = raw.replace(guard, call.encode())
    return raw


def _read_engine(base):
    groups = {}
    with zipfile.ZipFile(base) as z:
        names = set(z.namelist())
        _check(len(names) == len(z.infolist()) and 'assets/ports/android_bundle.gd' in names
               and 'assets/ports/device_qa.gd' not in names, 'expected release engine')
        for name, (digest, scripts, extra, _) in READERS.items():
            raw = z.read('assets/' + name)
            _check(_sha(raw) == digest, name + ' reader')
            text = raw.decode()
            paths = _array(text, scripts) + _array(text, extra)
            groups[name] = [p.removeprefix('res://') if '/' in p else 'formal/' + p for p in paths]
        source = {}
        for path in set(READERS).union(*groups.values(), {INDEX}):
            asset = 'assets/' + path
            _check(asset in names and asset + '.remap' not in names and asset + 'c' not in names,
                   'missing or redirected ' + path)
            source[path] = z.read(asset)
    # Prove each pre-Android closure before deriving any new digest.
    for name, paths in groups.items():
        digest = _chain(_sha(_original(path, source[path])) for path in paths)
        _check(digest == _pin(source[name].decode(), READERS[name][-1]), name + ' baseline')
    return source, groups


def _check_inputs(source, files):
    """Match all 218 stage/optional inputs, including packed JSON, and both catalogs."""
    archive = json.loads(zstd.decompress(source['fast/archive.idx']))

    def check(text, leaves, field):
        entries = []
        for leaf in leaves:
            name = 'formal_data/' + leaf
            if name in files:
                digest = files[name][1]
            else:
                _check(name in archive and archive[name][2:4] == files.get(name + '.wfc'), name)
                digest = archive[name][1]
            entries.append(digest + '  ' + leaf)
        _check(_chain(entries) == _pin(text, field), field)

    stage = source[STAGE].decode()
    check(stage, _array(stage, 'TABLES'), 'TABLES_SHA256')
    scenes = [f'执行稿/r07/scenes/OT-{key}.json' for key in _array(stage, 'SCENES')]
    donors = [f'otr-donors/{key}.tob' for key in _array(stage, 'DONORS')]
    check(stage, scenes + donors, 'SCENES_AND_DONORS_SHA256')
    optional = source[OPTIONAL].decode()
    check(optional, _array(optional, 'INPUTS'), 'INPUTS_SHA256')
    for name in (SCENES, CUES):
        text = source[name].decode()
        path = 'formal_data/' + re.search(r'const FILE := "([^"]+)"', text)[1]
        size = int(re.search(r'const BYTE_COUNT := (\d+)', text)[1])
        _check(files.get(path) == [size, _pin(text, 'SHA256')], path)


def _check_sound(source, current, files, voices):
    """Check logical identity and physical layout independently of bank contents.

    android_sound._verify_bank already reconstructs and hashes every emitted packet.
    Here, also exclude a head inside the table, an offset into the wrong record,
    incorrect sizes or a different prefix search order, even for a re-pinned index.
    """
    original, count, groups = sound._directory(source)
    directory = current[INDEX]
    mobile = directory != original
    width = sound.MOBILE.size if mobile else sound.ROW.size
    pool = sound.BASE + count * width
    _check(pool < len(directory) <= 1 << 24, 'sound directory bounds')
    if mobile:
        _check(current[SOUND] == sound._reader(source[SOUND]), 'audio reader')
        identity = (f'extends RefCounted\nconst SIZE := {len(directory)}\nconst COUNT := {count}\n'
                    f'const SHA := "{_sha(directory)}"\n').encode()
        _check(current[IDENTITY] == identity, 'audio pins')
        _check(directory[:16] == original[:16] and directory[48:sound.BASE] == original[48:sound.BASE],
               'sound prefix directory')
    else:
        _check(all(current[n] == source[n] for n in (SOUND, IDENTITY, VOICES)), 'original sound')

    heads = set()
    seen = set()
    for bank, (name, group) in enumerate(zip(sound.BANKS, groups, strict=True)):
        size = struct.unpack_from('<I', directory, 16 + 4 * bank)[0]
        _check(name in files and size == files[name][0], name + ' inventory')
        position = 16
        for i, row in group:
            if mobile:
                entry = sound.MOBILE.unpack_from(directory, sound.BASE + i * width)
                key, offset, length, flag, n, second, _, logical, digest = entry
                _check(key == row[0] and logical == row[2] and flag >> 24 == row[3] >> 24,
                       f'logical sound identity {i}')
            else:
                key, offset, length, flag, n, second, _ = row
            head = flag & 0xffffff
            _check(pool <= head and head + n <= len(directory)
                   and 27 <= second <= n - 27 and n < length <= row[2], f'sound header {i}')
            _check(offset == position and offset + length - n <= size, f'sound offset {i}')
            heads.add((head, n))
            position += length - n
            if flag >> 24 == 2:
                voice = voices.get(key.hex())
                _check(voice and voice[0] == length and (not mobile or voice[1] == digest.hex()),
                       f'voice identity {i}')
                seen.add(key.hex())
        _check(position == size, name + ' final offset')
    _check(seen == voices.keys(), 'voice membership')
    for head, n in sorted(heads):
        _check(head == pool, 'sound header pool gap or overlap')
        pool += n
    _check(pool == len(directory), 'unreferenced sound headers')


def _check_media(source, current, files):
    # Revalidate physical art entries against the final inventory. Only WFI -> WebP
    # may alter a row. Original size, geometry, channel count and donor must agree.
    rows, _ = art._read_index(current[ART], files)
    old = json.loads(zstd.decompress(source[ART]))
    _check(rows.keys() == old.keys(), 'art identities')
    for key, row in rows.items():
        before = old[key]
        _check(row == before or (len(before) == 10 and len(row) == 9 and row[4] < before[4]
               and row[:4] == before[:4] and row[6:] == before[6:9]), 'art geometry ' + key)

    voices = json.loads(zstd.decompress(current[VOICES]))
    old = json.loads(zstd.decompress(source[VOICES]))
    _check(voices.keys() == old.keys(), 'voice identities')
    for key, row in voices.items():
        _check(row[2:] == old[key][2:], 'voice timing ' + key)
    _check_sound(source, current, files, voices)

    prefix = b'extends RefCounted\nconst TABLES := '
    pins = json.loads(source[PINS].removeprefix(prefix))
    for name, key in ((ART, 'art'), (VOICES, 'voices')):
        packed = current[name]
        pins[key][:3] = [len(packed), _sha(packed), len(zstd.decompress(packed))]
    expected = prefix + json.dumps(pins, separators=(',', ':')).encode() + b'\n'
    _check(current[PINS] == expected, PINS)


def _allow_bundle(text):
    # Stage and optional snapshots share this exact root predicate. Keep the
    # platform, engine, directory, script and data checks in both callers.
    old = 'static func _is_native_absolute(path: String, windows: bool) -> bool:\n'
    guard = ('\tif not windows and OS.has_feature("android") and OS.has_feature("wingless_apk") '
             'and path == "res://wingless-data/formal_data":\n\t\treturn true\n')
    _check(text.count(old) == 1, 'root predicate')
    return text.replace(old, old + guard)


def qualify(base, members, files):
    """Publish the four Android reader edits only after every condition holds."""
    source, groups = _read_engine(base)
    _check_inputs(source, files)
    for name, raw in members.items():
        _check(not name.endswith(('.gd.remap', '.gdc')), 'unexpected redirect ' + name)
        if name in source and name not in MUTABLE:
            _check(raw == source[name], 'unexpected rewrite ' + name)
    current = source | members
    _check_media(source, current, files)
    qualified = {}
    for name, paths in groups.items():
        text = source[name].decode()
        if name == STAGE:
            text = _allow_bundle(text)
        field = READERS[name][-1]
        old = f'const {field} := "{_pin(text, field)}"'
        _check(text.count(old) == 1, name + ' constant')
        digest = _chain(_sha(current[path]) for path in paths)
        current[name] = text.replace(old, f'const {field} := "{digest}"').encode()
        qualified[name] = digest
    for name, paths in groups.items():
        _check(_chain(_sha(current[path]) for path in paths) == qualified[name], name + ' closure order')
    members.update({name: current[name] for name in groups})
    return qualified
