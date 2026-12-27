"""Read the original beta1 ZIP parts without joining them or running Windows files."""
from bisect import bisect_right
import hashlib
import io
import json
from pathlib import Path
import zipfile

import portable_data as data

FIRST = 'Wingless-beta1.zip.001'
# Immutable file digests from the owner's beta1 release.
VOLUMES = (
    (1800000000, 'fec8d312ca28427547722b42905f3f03739e87991015e307caf23a3da503a44b'),
    (1800000000, '1b408a789210629c57b60402dd4b1243a6d7529565b8e485a382ff828dde82ae'),
    (1800000000, '270f6f5dd4f8bca391edef008799fa425337e95cee6be75d30558ffefefac06b'),
    (1723532955, '2ff9bb1746aa63a900fd8d8470579acffc57d892af46e3b3181bf91992b58f76'),
)
DIRECTORY = (1365270, '685658874ba090e4afee9136688ab76be2c2c953ac3fd8923d29801ea0585fb1')
PREFIX = '我们没有翅膀 重制版/'


def select(path):
    if path.is_dir() and not (path / 'WinglessStory.wdb').exists() and (path / FIRST).is_file():
        return path / FIRST
    return path


class Volumes(io.RawIOBase):
    """Seekable, bounded read-only view. Hold each verified handle open through extraction."""

    def __init__(self, first, progress=None):
        super().__init__()
        self.streams = []
        self.ends = []
        self.pos = 0
        if first.name.lower() != FIRST.lower():
            raise ValueError('请选择 beta1 安装目录或 ' + FIRST)
        try:
            for i, (size, expected) in enumerate(VOLUMES, 1):
                if progress:
                    progress(f'校验原始分卷 {i}/4')
                part = first.with_suffix(f'.{i:03d}')
                file = data.checked_source(part.parent, part.name, size).open('rb')
                self.streams.append(file)
                self.ends.append(size + (self.ends[-1] if self.ends else 0))
                if hashlib.file_digest(file, 'sha256').hexdigest() != expected:
                    raise ValueError('原始分卷内容不符 ' + part.name)
            length, expected = DIRECTORY
            self.seek(-length, 2)
            if hashlib.sha256(self.read(length)).hexdigest() != expected:
                raise ValueError('Invalid beta1 central directory')
            self.seek(0)
        except BaseException:
            self.close()
            raise

    def close(self):
        for f in self.streams:
            f.close()
        super().close()

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, offset, whence=0):
        if whence not in (0, 1, 2):
            raise ValueError('Bad whence')
        pos = (0, self.pos, self.ends[-1])[whence] + offset
        if pos < 0:
            raise OSError('Invalid seek')
        self.pos = pos
        return pos

    def readinto(self, b):
        total = 0
        view = memoryview(b)
        while total < len(view) and self.pos < self.ends[-1]:
            i = bisect_right(self.ends, self.pos)
            stream = self.streams[i]
            stream.seek(self.pos - (self.ends[i-1] if i else 0))
            size = min(len(view) - total, self.ends[i] - self.pos)
            n = stream.readinto(view[total:total+size])
            if not n:
                raise ValueError('分卷读取中断')
            total += n
            self.pos += n
        return total


def entries(archive, files):
    original = json.loads(data.INVENTORY.read_bytes())
    infos = sorted(archive.infolist(), key=lambda info: info.header_offset)
    if (len(infos) != len(original) or {i.filename for i in infos} != {PREFIX + name for name in original}):
        raise ValueError('Unexpected beta1 contents')
    for info in infos:
        key = info.filename[len(PREFIX):]
        if (info.file_size != original[key][0] or info.compress_type not in (
                zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED) or info.flag_bits & 1):
            raise ValueError('Invalid ZIP entry ' + key)
        if key in files:
            yield key, info


def extract(first: Path, target=None, progress=None):
    """Copy only catalogued game data into a new private staging directory."""
    files, _ = data.inventory()
    data.make_plan(files)
    if target is not None:
        target.mkdir()
    with Volumes(first, progress) as stream, zipfile.ZipFile(stream) as archive:
        for i, (name, info) in enumerate(entries(archive, files), 1):
            if progress and (i == 1 or i % 500 == 0 or i == len(files)):
                progress(f'校验运行文件 {i:,}/{len(files):,}')
            with archive.open(info) as source:
                if target is None:
                    data._stream(source, name, *files[name])
                else:
                    path = target / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open('xb') as dst:
                        data._stream(source, name, *files[name], dst)
    return files
