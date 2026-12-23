"""Serve the exact files linked from the mounted evidence reports."""

import argparse
import hashlib
import html
import importlib.util
import json
import mimetypes
import re
import time
from functools import cache
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit
from urllib.request import url2pathname


HERE = Path(__file__).resolve().parent
R07 = HERE.with_name("路线与读本-r07")
R07_SHA = "b9c123c446f90686843c0035664e16f860803882b7aa98d582ca180675b0fe53"
PUBLIC_MANIFEST = "/_reader_evidence/attachments.json"
LOCAL_ENTRY = "/_reader_evidence/local/"
ABSOLUTE_MARKER = "/_report_file/"
AUDIT_ORIGIN = "http://reader.local"

previous_receipt = (R07 / "固定回执.json").read_bytes()
previous_code = R07 / "reader_server.py"
if hashlib.sha256(previous_receipt).hexdigest() != R07_SHA:
    raise ValueError("Frozen r07 receipt changed")
if hashlib.sha256(previous_code.read_bytes()).hexdigest() != json.loads(previous_receipt)["outputs_sha256"]["reader_server.py"]:
    raise ValueError("Frozen r07 server changed")
spec = importlib.util.spec_from_file_location("reader_r07", previous_code)
r07 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(r07)
base, older, previous = r07.base, r07.older, r07.previous

MEDIA = {".avi", ".mkv", ".mp4", ".ogg", ".wav"}
ATTACHMENT_TYPES = MEDIA | {".png", ".jpg", ".jpeg", ".webp", ".json", ".jsonl", ".txt", ".tsv"}
ATTACHMENT_ROOTS = tuple(path.resolve() for path in (
    base.FORMAL, base.CAPTURES,
    base.WORKSPACE / "临时/Godot-build16-r04-素材接入-r01/chapter/recording",
    base.WORKSPACE / "临时/Godot-build16-r04-素材接入-r01/chapter/formal_data",
    base.WORKSPACE / "临时/Godot-r07-program-release-hotfix-r06/build-16-fast",
    base.WORKSPACE / "临时/Godot-r07-program-release-hotfix-r06/build-16",
    base.SOURCE_EVIDENCE,
))
READABLE_ROOTS = (base.WORKSPACE.resolve(), base.SOURCE_EVIDENCE.resolve())
ATTR = {"a": re.compile(r'(\shref\s*=\s*)(["\'])(.*?)\2', re.I | re.S),
        "img": re.compile(r'(\ssrc\s*=\s*)(["\'])(.*?)\2', re.I | re.S)}


def pin_predecessor_inputs():
    older.pin(r07.OTV_OLD, r07.OTV_OLD_SHA)
    older.pin(r07.REVIEW_R06, r07.REVIEW_R06_SHA)


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def is_attachment(file):
    return (file.suffix.lower() in ATTACHMENT_TYPES
            and any(file.is_relative_to(root) for root in ATTACHMENT_ROOTS)
            and ".browser-check-cache" not in file.parts)


class SourceRenderer(base.MarkdownRenderer):
    def link(self, text, url, title=None):
        decoded = unquote(url)
        if re.match(r"^[a-zA-Z]:[/\\]", decoded):
            return base.mistune.HTMLRenderer.link(self, text, ABSOLUTE_MARKER + quote(decoded, safe=""), title)
        return super().link(text, url, title)


class ReportLinks(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.lines = [0] + [match.end() for match in re.finditer("\n", markup)]
        self.references = []
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        if tag not in ATTR:
            return
        match = ATTR[tag].search(self.get_starttag_text())
        if match:
            line, column = self.getpos()
            start = self.lines[line - 1] + column
            self.references.append((tag, html.unescape(match[3]), start + match.start(3), start + match.end(3), start + match.end()))

    handle_startendtag = handle_starttag


@cache
def report_html(file):
    render = base.mistune.create_markdown(renderer=SourceRenderer(escape=False), plugins=["table", "strikethrough"])
    markup = render(file.read_text(encoding="utf-8-sig"))
    return markup, ReportLinks(markup).references


def reports(groups):
    paths = {item["file"].resolve(): group["id"] for group in groups
             for item in group["files"] if item["file"].suffix.lower() == ".md"}
    paths[r07.OTV_OLD.resolve()] = "otv-build16"
    return paths


def original_href(value):
    return unquote(value.removeprefix(ABSOLUTE_MARKER)) if value.startswith(ABSOLUTE_MARKER) else value


def path_for_link(report, href):
    if href.startswith(ABSOLUTE_MARKER):
        path, _, fragment = original_href(href).partition("#")
        return Path(path).resolve(), urlsplit("#" + quote(fragment, safe=""))
    parsed = urlsplit(href)
    if parsed.scheme == "file" and not parsed.netloc:
        return Path(url2pathname(parsed.path)).resolve(), parsed
    if parsed.scheme or parsed.netloc:
        return None, parsed
    absolute = urlsplit(urljoin(AUDIT_ORIGIN + base.to_url(report), href))
    if absolute.netloc != urlsplit(AUDIT_ORIGIN).netloc:
        return None, absolute
    relative = unquote(absolute.path).lstrip("/")
    if relative.startswith("_source/"):
        return (base.SOURCE_EVIDENCE / relative.removeprefix("_source/")).resolve(), absolute
    return (base.WORKSPACE / relative).resolve(), absolute


def build_manifest(groups):
    manifest = {"base_r07_sha256": R07_SHA, "reports": {}, "attachments": {}, "local_entries": {}}
    for file, group in sorted(reports(groups).items()):
        report_url = base.to_url(file)
        _, references = report_html(file)
        report = {"group": group, "sha256": older.file_sha(file), "links": []}
        for index, (tag, raw_href, _, _, _) in enumerate(references):
            if raw_href == "#harmful-link":
                raise ValueError(f"Evidence link was dropped by the Markdown renderer: {file}")
            target, parsed = path_for_link(file, raw_href)
            if target is None:
                mode, href = "external", raw_href
            elif not any(target.is_relative_to(root) for root in READABLE_ROOTS):
                mode, href = "out_of_scope", LOCAL_ENTRY + str(len(manifest["local_entries"]))
                manifest["local_entries"][href] = {"mode": mode, "path": None, "fragment": "", "report": report_url}
            elif target == file:
                mode, href = "same_report", urlunsplit(("", "", report_url, parsed.query, parsed.fragment))
            elif target.is_file() and is_attachment(target):
                mode, path = "attachment", base.to_url(target)
                href = urlunsplit(("", "", path, parsed.query, parsed.fragment))
                if path not in manifest["attachments"]:
                    media = target.suffix.lower() in MEDIA
                    with target.open("rb") as stream:
                        sample = stream.read(64).hex() if media else None
                    manifest["attachments"][path] = {"bytes": target.stat().st_size,
                        "sha256": older.file_sha(target), "sample_hex": sample, "media": media}
            elif target.is_file() and base.resolve_url(base.to_url(target)) == target:
                mode, href = "reader_source", urlunsplit(("", "", base.to_url(target), parsed.query, parsed.fragment))
            else:
                mode = "local_file" if target.is_file() else "local_directory" if target.is_dir() else "missing"
                href = LOCAL_ENTRY + str(len(manifest["local_entries"]))
                manifest["local_entries"][href] = {"mode": mode, "path": target.as_posix(),
                                                   "fragment": unquote(parsed.fragment), "report": report_url}
            report["links"].append({"index": index, "tag": tag, "report_href": original_href(raw_href), "href": href, "mode": mode})
        manifest["reports"][report_url] = report
    return manifest


def target_for_attachment(url):
    target, parsed = path_for_link(r07.OTV_OLD, url)
    if (target is None or parsed.query or parsed.fragment
            or not is_attachment(target) or base.to_url(target) != url):
        raise ValueError(f"Unapproved evidence attachment: {url}")
    return target.resolve(strict=True)


def load_manifest(groups):
    data = (HERE / "附件清单.json").read_bytes()
    receipt = json.loads((HERE / "固定回执.json").read_bytes())
    if hashlib.sha256(data).hexdigest() != receipt["outputs_sha256"]["附件清单.json"]:
        raise ValueError("Frozen attachment list changed")
    manifest = json.loads(data)
    mounted = reports(groups)
    if set(manifest["reports"]) != {base.to_url(file) for file in mounted}:
        raise ValueError("Frozen report inventory changed")
    for file in mounted:
        older.pin(file, manifest["reports"][base.to_url(file)]["sha256"])
    for url, item in manifest["attachments"].items():
        file = target_for_attachment(url)
        if file.stat().st_size != item["bytes"]:
            raise ValueError(f"Frozen attachment size changed: {file}")
        if not item["media"]:
            older.pin(file, item["sha256"])
    return manifest


def render_report(file):
    try:
        links = manifest["reports"][base.to_url(file)]["links"]
    except (ValueError, KeyError):
        return render_previous(file)
    markup, references = report_html(file.resolve())
    if [(tag, original_href(href)) for tag, href, *_ in references] != [(item["tag"], item["report_href"]) for item in links]:
        raise ValueError(f"Report links no longer match the frozen inventory: {file}")
    chunks = []
    offset = 0
    for (_, _, start, end, attr_end), item in zip(references, links, strict=True):
        chunks += [markup[offset:start], html.escape(item["href"], quote=True),
                   markup[end:attr_end],
                   f' data-report-ref="{item["index"]}" data-link-mode="{item["mode"]}"']
        offset = attr_end
    chunks.append(markup[offset:])
    return "".join(chunks)


render_previous = base.render_markdown
manifest = {}


class Handler(r07.Handler):
    def attachment(self, head_only=False):
        uri = urlsplit(self.path).path
        item = manifest["attachments"].get(uri)
        if item is None:
            return False
        self.server.last_read = time.monotonic()
        try:
            file = target_for_attachment(uri)
            stream = file.open("rb")
        except (OSError, ValueError):
            self.send_error(409, "Frozen attachment is unavailable")
            return True
        with stream:
            size = stream.seek(0, 2)
            if size != item["bytes"]:
                self.send_error(409, "Frozen attachment size changed")
                return True
            value = self.headers.get("Range")
            try:
                start, end = r07.requested_range(value, size)
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return True
            remaining = end - start + 1
            self.send_response(206 if value else 200)
            kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            if file.suffix.lower() == ".jsonl":
                kind = "text/plain;charset=utf-8"
            self.send_header("Content-Type", kind)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(remaining))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if value:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if head_only:
                return True
            stream.seek(start)
            try:
                while remaining:
                    chunk = stream.read(min(r07.CHUNK_SIZE, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass
        return True

    def local_entry(self, item):
        mode, path = item["mode"], item["path"]
        title = {"local_file": "本机来源文件", "local_directory": "本机来源目录",
                 "missing": "原报告路径当前不可达", "out_of_scope": "来源超出本机读本范围"}[mode]
        safe_path = html.escape(path or "")
        detail = '<p>可复制下列路径到 Windows 文件资源管理器。</p>' if mode.startswith("local_") else ""
        fragment = html.escape(item["fragment"])
        if fragment:
            detail += f"<p>原链接位置 <code>{fragment}</code></p>"
        self.respond(previous.wrap(title, f"<h1>{title}</h1>{detail}<p><code>{safe_path}</code></p>",
                                   previous.a(item["report"], "回原证据报告", "back-report")))

    def do_HEAD(self):
        if not self.attachment(head_only=True):
            super().do_HEAD()

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.attachment():
            return
        if path == PUBLIC_MANIFEST:
            self.send_response(200)
            self.send_header("Content-Type", "application/json;charset=utf-8")
            self.send_header("Content-Length", str(len(manifest_bytes)))
            self.end_headers()
            self.wfile.write(manifest_bytes)
        elif path in manifest["local_entries"]:
            self.server.last_read = time.monotonic()
            self.local_entry(manifest["local_entries"][path])
        else:
            super().do_GET()


def main():
    global manifest, manifest_bytes
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-open", action="store_true")
    settings = parser.parse_args()
    pin_predecessor_inputs()
    rows = previous.load_current()
    manifest = load_manifest(r07.expanded_evidence(rows))
    manifest_bytes = json_bytes(manifest)
    base.render_markdown = render_report
    older.Handler = Handler
    older.load_evidence = r07.expanded_evidence
    older.serve(not settings.no_open)


if __name__ == "__main__":
    main()

