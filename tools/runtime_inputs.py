"""Import only the pinned inputs from an extracted final Windows release."""
import argparse
import json
from pathlib import Path
import re
import struct
from compression import zstd
from pack import PIN, check, read, sha

ROOT = Path(__file__).resolve().parents[1]

def source_font(data):
    # This exact 4.7.2 RSCC member carries the unmodified upstream TTF.
    mode, block, total = struct.unpack_from('<III', data, 4)
    if data[:4] != b'RSCC' or mode != 2 or block != 4096 or total != 14389351:
        raise ValueError('Unexpected font import')
    count = total // block + 1
    pos = 16 + 4 * count
    decoded = bytearray()
    for size in struct.unpack_from(f'<{count}I', data, 16):
        decoded.extend(zstd.decompress(data[pos:pos+size]))
        pos += size
    if len(decoded) != total:
        raise ValueError('Font import length mismatch')
    return bytes(decoded[1075:1075+14388016])

def material(runtime, mapping):
    data = (runtime/'Wingless.pck').read_bytes()
    if sha(data) != PIN:
        raise ValueError('Use the release identified in assets/install.json')
    members = read(data)
    motion = None
    for target, (method, name, digest) in mapping.items():
        check(target)
        if method == 'member':
            buf = members[check(name)]
        elif method == 'installed':
            buf = (runtime/check(name)).read_bytes()
        elif method == 'font':
            buf = source_font(members[check(name)])
        elif method == 'snow':
            buf = re.search(rb'const TEXTURES := (\[.*?\r\n\])', members[check(name)], re.S)[1]
            if len(json.loads(buf)) != 5:
                raise ValueError('Unexpected snow texture count')
        elif method == 'motion':
            if motion is None:
                motion = (runtime/'WinglessMotion.assets').read_bytes()
            offset, size = name
            buf = motion[offset:offset+size]
        else:
            raise ValueError(method)
        if sha(buf) != digest:
            raise ValueError('Unexpected input hash for '+target)
        yield target, buf

def run(runtime, apply=False):
    mapping = json.loads((ROOT/'assets/runtime-inputs.json').read_bytes())
    added = missing = same = 0
    for target, buf in material(runtime, mapping):
        dst = ROOT / target
        if not dst.resolve().is_relative_to(ROOT):
            raise ValueError(target)
        if dst.exists():
            if dst.read_bytes() != buf:
                raise FileExistsError('Preserving local edit: '+target)
            same += 1
        elif apply:
            dst.parent.mkdir(parents=True, exist_ok=True)
            with dst.open('xb') as fp:
                fp.write(buf)
            added += 1
        else:
            missing += 1
    print('Verified',len(mapping),'existing',same,'added',added,'available to import',missing)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runtime',type=Path)
    parser.add_argument('--apply',action='store_true',help='Write missing files only. By default check without writing.')
    args = parser.parse_args()
    run(args.runtime,args.apply)
