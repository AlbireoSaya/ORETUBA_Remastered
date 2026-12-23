"""Read the fixed isolated Godot test saves without starting Godot."""
from compression import zstd
from hashlib import sha256
from pathlib import Path
import struct


class VariantReader:
    """Decode only the data-only Variant subset used by the pinned saves."""

    def __init__(self, data):
        self.data = data
        self.offset = 0

    def take(self, size):
        end = self.offset + size
        if end > len(self.data):
            raise ValueError(f"truncated Variant at {self.offset}")
        value = self.data[self.offset:end]
        self.offset = end
        return value

    def unpack(self, fmt):
        return struct.unpack("<" + fmt, self.take(struct.calcsize("<" + fmt)))[0]

    def aligned_bytes(self):
        size = self.unpack("I")
        content = self.take(size)
        self.take(-size % 4)
        return content

    def value(self):
        header = self.unpack("I")
        kind, flags = header & 0xff, header & ~0xff
        if kind == 2 and flags in (0, 0x10000):
            return self.unpack("q" if flags else "i")
        if kind == 3 and flags in (0, 0x10000):
            return self.unpack("d" if flags else "f")
        if kind == 28 and flags == 0x10000:
            self.unpack("I")  # built-in element Variant type
            flags = 0
        if flags:
            raise ValueError(f"unsupported Variant flags {header:#x} at {self.offset - 4}")
        if kind == 0:
            return None
        if kind == 1:
            return bool(self.unpack("I"))
        if kind == 4:
            return self.aligned_bytes().decode("utf-8")
        if kind == 27:
            size = self.unpack("I") & 0x7fff_ffff
            return {self.value(): self.value() for _ in range(size)}
        if kind == 28:
            size = self.unpack("I") & 0x7fff_ffff
            return [self.value() for _ in range(size)]
        if kind == 29:
            return self.aligned_bytes()
        raise ValueError(f"unsupported Variant type {kind} at {self.offset - 4}")

    @classmethod
    def decode(cls, data):
        reader = cls(data)
        value = reader.value()
        if reader.offset != len(data):
            raise ValueError(f"trailing Variant bytes at {reader.offset}")
        return value


def decode_save(path: Path, manifest: str):
    content = path.read_bytes()
    format_id, meta_size, payload_size = struct.unpack_from("<III", content)
    end = 12 + meta_size
    if format_id not in (0x57534601, 0x57534602) or end + payload_size != len(content):
        raise ValueError(f"unexpected storage header in {path.name}")
    metadata = VariantReader.decode(content[12:end])
    payload = content[end:]
    if sha256(payload).digest() != metadata["hash"] or metadata["manifest"] != manifest:
        raise ValueError(f"payload or manifest hash mismatch in {path.name}")
    if format_id == 0x57534602:
        payload = zstd.decompress(payload)
        if len(payload) != metadata["decoded_bytes"]:
            raise ValueError(f"unexpected decompressed size in {path.name}")
    return sha256(content).hexdigest(), metadata["sequence"], VariantReader.decode(payload)


def unpack_bookmark(packed, parts):
    runtime = packed["runtime"].copy()
    presentation = packed["presentation"].copy()
    for destination, field, expected in (
        (runtime, "state", dict),
        (runtime, "stack", list),
        (presentation, "stage", dict),
    ):
        index = destination.get(field)
        if type(index) is int:
            if not 0 <= index < len(parts):
                raise ValueError(f"invalid history part {field}={index}")
            destination[field] = parts[index]
        if not isinstance(destination.get(field), expected):
            raise ValueError(f"unexpected history part {field}")
    return {**packed, "runtime": runtime, "presentation": presentation}
