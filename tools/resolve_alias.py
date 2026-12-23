"""Resolve one logical input from the beta1 manifests without copying whole trees."""
import argparse
import csv
import hashlib
from pathlib import Path

from pack import PIN, check, read, sha

ROOT = Path(__file__).resolve().parents[1]


def lookup(name):
    with (ROOT / "assets/aliases.tsv").open(encoding="utf-8", newline="") as fp:
        for row in csv.reader(fp, delimiter="\t"):
            if row[0] == name:
                return row[1:]
    raise KeyError("No alias for " + name)


def source(root, name):
    path = (root / check(name)).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError(name)
    return path


def export(name, runtime, data, output):
    kind, ref, pin, size = lookup(check(name))
    print(kind, ref, pin)
    if output is None:
        return
    if kind == "开发文件":
        src = source(data if ref.startswith(("metadata/", "translations/", "scenario/")) else ROOT, ref)
    elif runtime is None:
        raise ValueError("Use --runtime with the directory containing Wingless.exe")
    elif kind == "安装目录":
        src = source(runtime, ref)
    elif kind == "PCK 成员":
        pack = source(runtime, "Wingless.pck").read_bytes()
        if sha(pack) != PIN:
            raise ValueError("Wrong PCK version")
        buf = read(pack)[check(ref)]
        src = None
    elif kind == "动效图层":
        rel, position = ref.rsplit("#", 1)
        offset, count = map(int, position.split("+"))
        if count != int(size) or offset < 0:
            raise ValueError(ref)
        with source(runtime, rel).open("rb") as fp:
            fp.seek(offset)
            buf = fp.read(count)
        src = None
    else:
        raise ValueError(kind)
    if src is not None:
        with src.open("rb") as fp:
            if src.stat().st_size != int(size) or hashlib.file_digest(fp, "sha256").hexdigest() != pin:
                raise ValueError(ref)
            fp.seek(0)
            with output.open("xb") as dst:
                for block in iter(lambda: fp.read(1 << 20), b""):
                    dst.write(block)
    else:
        if len(buf) != int(size) or sha(buf) != pin:
            raise ValueError(ref)
        with output.open("xb") as dst:
            dst.write(buf)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", help="First column of assets/aliases.tsv")
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--data", type=Path, default=ROOT, help="Extracted story files")
    parser.add_argument("--output", type=Path, help="Write to a new file. Default only prints the source.")
    args = parser.parse_args()
    export(args.name, args.runtime, args.data, args.output)
