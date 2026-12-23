"""Godot 4.7.2 PCK v4 reader and deterministic writer for this project."""
import hashlib
import struct
from pathlib import PurePosixPath

PIN = 'dd4f882e3f1b14f219bc33f5a3f0c0672ca0e0b188c78f85412ab0772c178609'
HEADER = struct.pack('<4s5IQ', b'GDPC', 4, 4, 7, 2, 2, 112)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def check(path):
    p = PurePosixPath(path)
    if not p.parts or p.is_absolute() or '..' in p.parts or p.as_posix() != path or any(c in path for c in ':\\\0'):
        raise ValueError(path)
    return path

def read(data):
    if data[:32] != HEADER:
        raise ValueError('unexpected pack type')
    start, = struct.unpack_from('<Q', data, 32)
    count, = struct.unpack_from('<I', data, start)
    pos = start + 4
    result = {}
    for _ in range(count):
        n, = struct.unpack_from('<I', data, pos)
        pos += 4
        k = check(data[pos:pos+n].rstrip(b'\0').decode())
        pos += n
        off, size, md5, flags = struct.unpack_from('<QQ16sI', data, pos)
        pos += 36
        payload = data[112+off:112+off+size]
        if flags or k in result or off+112+size > start or hashlib.md5(payload).digest() != md5:
            raise ValueError(k)
        result[k] = payload
    if pos != len(data):
        raise ValueError('unexpected directory length')
    return result

def encode(members):
    out = bytearray(HEADER + bytes(80))
    directory = bytearray(struct.pack('<I', len(members)))
    for key, payload in sorted(members.items()):
        k = check(key).encode()
        k += bytes(-len(k) % 4)
        directory.extend(struct.pack('<I', len(k)) + k)
        directory.extend(struct.pack('<QQ16sI', len(out)-112, len(payload), hashlib.md5(payload).digest(), 0))
        out.extend(payload)
        out.extend(bytes(-len(out) % 16))
    struct.pack_into('<Q', out, 32, len(out))
    return out + directory

def payload(root, relative):
    data = (root/check(relative)).read_bytes()
    if relative == 'game/formal/otr_aya_snow_retail_data.gd':
        marker = b'static var TEXTURES: Array = JSON.parse_string(FileAccess.get_file_as_string("res://private_native/snow.json"))'
        if marker in data:
            import base64, json
            raw = (root/'game/private_native/snow.json').read_bytes()
            items = json.loads(raw)
            if len(items) != 5 or not all(base64.b64decode(v, validate=True).startswith(b'\x89PNG\r\n\x1a\n') for v in items):
                raise ValueError('Expected five snow textures')
            data = data.replace(marker, b'const TEXTURES := '+raw)
    return data
