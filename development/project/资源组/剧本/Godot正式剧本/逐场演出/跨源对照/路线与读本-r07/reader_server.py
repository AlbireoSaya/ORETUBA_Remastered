"""Serve fixed evidence with historical notices and bounded access to the original AVI."""

import argparse
import hashlib
import importlib.util
import json
import re
import time
from pathlib import Path
from urllib.parse import unquote, urlsplit


HERE = Path(__file__).resolve().parent
R06 = HERE.with_name("路线与读本-r06")
R06_SHA = "cea2af9b6ceeb3f08f6e04335f5310e37e78bd849f7ed2de1b8d84123b8bb37d"
receipt_file = R06 / "固定回执.json"
raw_receipt = receipt_file.read_bytes()
if hashlib.sha256(raw_receipt).hexdigest() != R06_SHA:
    raise ValueError("Frozen r06 receipt changed")
release = json.loads(raw_receipt)
previous_code = R06 / "reader_server.py"
if hashlib.sha256(previous_code.read_bytes()).hexdigest() != release["outputs_sha256"]["reader_server.py"]:
    raise ValueError("Frozen r06 server changed")
spec = importlib.util.spec_from_file_location("reader_r06", R06 / "reader_server.py")
older = importlib.util.module_from_spec(spec)
spec.loader.exec_module(older)
older.pin(R06 / "现场证据.json", release["outputs_sha256"]["现场证据.json"])
base = older.base
previous = older.previous
evidence_r06 = older.load_evidence
OTV_OLD = base.SCENES / "OTV/原作核验-r03/build16宿主与素材对照-r01.md"
OTV_OLD_SHA = "e65e3cacc0ac9e38f530462984fd901b36a72b74a9152a996b52d51097effd7a"
OTV_NOW = base.SCENES / "OTV/原作核验-r03/build16宿主消费勘误-r02.md"
REVIEW_R06 = base.WORKSPACE / "工程记录/2026-11-28_对于五源路线与逐场读本r06的独立差审.md"
REVIEW_R06_SHA = "8c03852c4028c8f8b8c8b18f9d80e4270d982c690010b51bd3f4aa00bfd55b17"
CHUNK_SIZE = 256 * 1024


def differences():
    return json.loads((HERE / "证据增补.json").read_bytes())


def expanded_evidence(rows):
    groups = evidence_r06(rows)
    extra = differences()
    roots = {"workspace": base.WORKSPACE, "formal": base.FORMAL, "scenes": base.SCENES}
    chapter = next(group for group in groups if group["id"] == "ot-picture")
    for item in extra["chapter_files"]:
        item["root"] = "workspace"
        chapter["files"].append(item)
    for group in extra["groups"]:
        for site in group["sites"]:
            if site["anchor"] not in older.ids(previous.target(rows[site["scene"]])):
                raise ValueError(f"Unverified current anchor: {site}")
        groups.append(group)
    for group in groups:
        for item in group["files"]:
            if "file" in item:
                continue
            file = roots[item["root"]] / item["path"]
            if "size" in item:
                if file.stat().st_size != item["size"]:
                    raise ValueError(f"Frozen video size changed: {file}")
            else:
                older.pin(file, item["sha256"])
            item["file"], item["href"] = file, base.to_url(file)
    return groups


def requested_range(value, size):
    if value is None:
        return 0, size - 1
    match = re.fullmatch(r"bytes=(\d{0,20})-(\d{0,20})", value.strip())
    if not match or not any(match.groups()):
        raise ValueError("Unsupported byte range")
    first, last = match.groups()
    if not first:
        quantity = int(last)
        if quantity == 0:
            raise ValueError("Empty suffix")
        return max(0, size - quantity), size - 1
    start = int(first)
    end = min(int(last), size - 1) if last else size - 1
    if start > end:
        raise ValueError("Range outside source")
    return start, end


class Handler(older.Handler):
    def stream_item(self):
        path = urlsplit(self.path).path
        return self.server.evidence_files.get(path) if path.endswith("/candidate-final-r01/game.avi") else None

    def send_video(self, item, head_only=False):
        file, group = item
        manifest_item, = [entry for entry in group["files"] if entry["file"] == file]
        size = file.stat().st_size
        if size != manifest_item["size"]:
            self.send_error(409, "Frozen AVI size changed")
            return
        header = self.headers.get("Range")
        try:
            start, end = requested_range(header, size)
        except ValueError:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        remaining = end - start + 1
        self.send_response(206 if header else 200)
        self.send_header("Content-Type", "video/x-msvideo")
        self.send_header("Content-Disposition", 'inline; filename="game.avi"')
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(remaining))
        self.send_header("Cache-Control", "no-store")
        if header:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        if head_only:
            return
        with file.open("rb") as stream:
            stream.seek(start)
            try:
                while remaining:
                    chunk = stream.read(min(CHUNK_SIZE, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

    def do_HEAD(self):
        item = self.stream_item()
        if item:
            self.server.last_read = time.monotonic()
            self.send_video(item, head_only=True)
        else:
            self.send_error(405)

    def do_GET(self):
        item = self.stream_item()
        if item:
            self.server.last_read = time.monotonic()
            self.send_video(item)
        elif urlsplit(self.path).path == base.to_url(OTV_OLD):
            self.server.last_read = time.monotonic()
            banner = ('<p><strong>历史 r01。</strong>两处 build16 宿主判断已撤回。J2 接棒退役时先清旧轨，'
                      'Task990 没有旧轨可渐退；片尾实体 START 没有产生 start_edge，右键是独立产品路径。'
                      '两项均以 r02 为准。</p>')
            link = previous.a(base.to_url(OTV_NOW), "回现行 OTV 勘误 r02", "current-otv")
            self.respond(previous.wrap("历史 OTV 宿主对照 r01", banner + base.render_markdown(OTV_OLD), link))
        else:
            super().do_GET()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true")
    settings = parser.parse_args()
    older.pin(OTV_OLD, OTV_OLD_SHA)
    older.pin(REVIEW_R06, REVIEW_R06_SHA)
    older.Handler = Handler
    older.load_evidence = expanded_evidence
    older.serve(not settings.no_open)


if __name__ == "__main__":
    main()
