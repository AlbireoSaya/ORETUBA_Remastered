"""Adjust only Godot 4.7.2's launcher activity in an unsigned offline export."""
import struct

APP = 'com.godot.game.GodotApp'
ANDROID = 'http://schemas.android.com/apk/res/android'
NONE = 0xffffffff
NAME = 0x01010003
LAUNCH_MODE = 0x0101001d
TARGET = 0x01010202
SINGLE_TASK = 2
SINGLE_INSTANCE_PER_TASK = 4


def _require(ok):
    if not ok:
        raise ValueError('Unexpected Godot AndroidManifest.xml structure')


def _strings(chunk):
    # Godot rewrites the pool as contiguous, unstyled, short UTF-16 strings.
    count, styles, flags, start, style_start = struct.unpack_from('<5I', chunk, 8)
    _require(not (styles or flags or style_start) and start == 28 + 4 * count and start <= len(chunk))
    strings = []
    pos = start
    for (offset,) in struct.iter_unpack('<I', chunk[28:start]):
        _require(start + offset == pos)
        units, = struct.unpack_from('<H', chunk, pos)
        end = pos + 2 + 2 * units
        _require(units < 0x8000 and chunk[end:end+2] == b'\0\0')
        value = bytes(chunk[pos+2:end]).decode('utf-16-le')
        _require('\0' not in value)
        strings.append(value)
        pos = end + 2
    # Godot 4.7 copies the original UTF-16 terminator and alignment bytes
    # after its rewritten table, then aligns again. Package and version
    # lengths can therefore leave up to 2 + 2 + 2 trailing zero bytes.
    _require(len(chunk) - pos <= 6 and not any(chunk[pos:]))
    return strings


def _attributes(chunk, node, strings, ids, android):
    start, stride, count, ident, cls, style = struct.unpack_from('<6H', chunk, 24)
    _require(start == stride == 20 and not (ident or cls or style) and len(chunk) == 36 + count * 20)
    seen = set()
    attrs = {}
    for at in range(36, len(chunk), 20):
        uri, key, raw, size, reserved, value_type, value = struct.unpack_from('<IIIHBBI', chunk, at)
        _require(size == 8 and reserved == 0 and key < len(strings))
        _require((uri == android and key < len(ids)) or (uri == NONE and key >= len(ids)))
        _require((uri, strings[key]) not in seen)
        seen.add((uri, strings[key]))
        if value_type == 3:  # TYPE_STRING
            _require(value < len(strings) and raw == value)
        else:
            _require(raw == NONE and value_type in (1, 0x10, 0x11, 0x12))
        if uri == android:
            resource = ids[key]
            if resource in (NAME, TARGET):
                _require(value_type == 3)
                attrs[resource] = strings[value]
            elif resource == LAUNCH_MODE:
                _require(value_type == 0x10)  # TYPE_INT_DEC
                attrs[resource] = (value, node + at + 16)
    return attrs


def _launch_offset(blob):
    # Restrict this reader to the AXML layout emitted by the pinned exporter.
    _require(struct.unpack_from('<HHI', blob) == (3, 8, len(blob)))
    pos = 8

    def take(expected, header):
        nonlocal pos
        kind, size, length = struct.unpack_from('<HHI', blob, pos)
        _require(kind in expected and size == header and header <= length <= len(blob) - pos and not length % 4)
        pos += length
        return kind, blob[pos-length:pos]

    _, pool = take((0x001,), 28)
    strings = _strings(pool)
    _, resources = take((0x180,), 8)
    ids = [item for item, in struct.iter_unpack('<I', resources[8:])]
    _require(len(set(strings[:len(ids)])) == len(ids) and ids == sorted(set(ids)))
    for resource, key in ((NAME, 'name'), (LAUNCH_MODE, 'launchMode'), (TARGET, 'targetActivity')):
        _require(resource in ids and strings[ids.index(resource)] == key)

    _, ns = take((0x100,), 16)
    _require(len(ns) == 24)
    prefix, android = struct.unpack_from('<II', ns, 16)
    _require(strings[prefix] == 'android' and strings[android] == ANDROID)
    stack = []
    application = launcher = False
    offset = None
    while True:
        node = pos
        kind, chunk = take((0x102, 0x103), 16)
        namespace, tag = struct.unpack_from('<II', chunk, 16)
        _require(namespace == NONE)
        element = strings[tag]
        if kind == 0x103:
            _require(len(chunk) == 24 and stack and stack.pop() == tag)
            if not stack:
                break
            continue

        attrs = _attributes(chunk, node, strings, ids, android)
        _require((element == 'manifest') == (not stack))
        if element == 'application':
            _require(len(stack) == 1 and not application)
            application = True
        elif element in ('activity', 'activity-alias'):
            _require(len(stack) == 2 and strings[stack[-1]] == 'application' and NAME in attrs)
            if attrs[NAME] == APP:
                _require(element == 'activity' and offset is None and LAUNCH_MODE in attrs)
                mode, offset = attrs[LAUNCH_MODE]
                _require(mode in (SINGLE_INSTANCE_PER_TASK, SINGLE_TASK))
            elif attrs[NAME] == APP + 'Launcher':
                _require(element == 'activity-alias' and not launcher and offset is not None)
                _require(attrs.get(TARGET) == APP and LAUNCH_MODE not in attrs)
                launcher = True
        stack.append(tag)

    _, end = take((0x101,), 16)
    _require(end[16:] == ns[16:] and pos == len(blob) and launcher and offset is not None)
    return offset


def single_task(manifest: bytes) -> bytes:
    """Use singleTask on API 24+, including launcher re-entry after installer OPEN.

    Godot's singleInstancePerTask was introduced in API 31. Preserve the alias
    and every other activity, including the separate ProcessPhoenix process.
    """
    try:
        offset = _launch_offset(memoryview(manifest))
    except (IndexError, struct.error) as exc:
        raise ValueError('Invalid Godot AndroidManifest.xml reference or length') from exc
    return manifest[:offset] + struct.pack('<I', SINGLE_TASK) + manifest[offset+4:]
