"""Materialize exact source-index media into a local, content-addressed store."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import csv
from functools import cached_property
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
import struct
import sys
import tempfile
import wave

from PIL import Image


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PROJECT = HERE.parents[2]
LEGACY = PROJECT / "资源组/krkr素材库"
INDEX = ROOT / "工具/五源素材索引/asset-index.sqlite3"
SHARED = Path("X:/E盘暂存/codex借用/临时/five-source-used-assets-20261122")
SEMANTICS = SHARED.parent / "unified-semantics-20261114"
NP_POLICY = PROJECT / "编程组/统一素材索引/np-product-scope.json"
OTR_SCOPE = SEMANTICS / "otr-20261121/semantic-coverage/r01/summary.json"
OTV_SEAM = SEMANTICS / "otv-20261121/public-content-coverage-r02/seam-contract.json"
OTA_PROGRAM_CACHE = ROOT / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTA-roundtrip"
LUCIFEN = ROOT / "工具/lucifen/Lucifen-Tools"
IMAGE_FORMATS = {"PNG": ".png", "JPEG": ".jpg", "BMP": ".bmp", "GIF": ".gif", "WEBP": ".webp"}
SOURCES = ("OT", "OTA", "NP", "OTR", "OTV")
METADATA = ("bindings", "origin", "embedded_anchor", "loop_enabled", "loops", "channels",
            "sample_rate", "samples", "effective_samples", "playback_metadata", "state_sheets",
            "frame_count", "trim_start", "trim_end", "bw", "decode_status")
MEDIA_FIELDS = ("status", "path", "sha256", "bytes", "media_format", "representation", "evidence",
                "width", "height")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def jsonlines(path):
    with path.open(encoding="utf-8") as stream:
        yield from map(json.loads, stream)


def atomic_jsonlines(path, rows):
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    temporary.replace(path)


def source_archive(record):
    locator = record["locator"]
    if isinstance(locator, dict):
        return locator.get("archive") or locator.get("path")
    return record.get("archive_path") or record.get("source_path")


def visual_identity(record):
    return record.get("visual_sha256") or record.get("rgba_sha256")


def append_path(path):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


class MediaUnavailable(ValueError):
    pass


class Materializer:
    def __init__(self, out, stack):
        self.out = out
        self.stack = stack
        self.existing = defaultdict(list)
        self.checks = Counter()
        self.objects = {}
        self.raw_available = {}
        self.native_available = {}
        self.recovered_pixels = {}
        self.streams = {}
        self.archives = {}
        with (LEGACY / "_命名映射表.tsv").open(encoding="utf-8-sig", newline="") as stream:
            for source, archive, name, rel, _file, _kind, _size in list(csv.reader(stream, delimiter="\t"))[1:]:
                if source != "otp":
                    self.existing[source.upper(), Path(name).stem.casefold()].append((archive, LEGACY / rel))

    @cached_property
    def ot(self):
        append_path(SHARED / "OT")
        from ot_asset_catalog import Catalog
        return self.stack.enter_context(Catalog())

    @cached_property
    def pc_lpk(self):
        append_path(LUCIFEN)
        append_path(PROJECT / "资源组/工具")
        import lpk_media
        lpk_media.KEYS = str(LUCIFEN / "LPK-Keys.json")
        return lpk_media

    @cached_property
    def np(self):
        append_path(SHARED / "NP")
        import media
        return media

    @cached_property
    def vita(self):
        append_path(SHARED / "OTV")
        import integrate_otv
        return integrate_otv

    @cached_property
    def np_fast_cbg(self):
        _ = self.np
        from fast_cbg import bridge, supported
        return bridge() if supported() else None

    def seed_aliases(self, source, targets):
        checkpoint = HERE / f"manifest-{source}.jsonl"
        if not checkpoint.is_file():
            return
        for row in jsonlines(checkpoint):
            source_digest = row["original_sha256"]
            if source_digest not in targets or row["status"] != "available":
                continue
            if not (HERE / row["path"]).is_file():
                continue
            proof = {name: row[name] for name in MEDIA_FIELDS if name in row}
            if row["representation"] == "original_payload":
                self.raw_available[source_digest, "." + row["media_format"]] = proof
            elif row["representation"] == "native_pixels":
                self.native_available[source_digest, row["rgba8_sha256"]] = proof

    def recover_native_blobs(self, records):
        targets = defaultdict(set)
        for record in records:
            digest = visual_identity(record)
            if digest and record.get("frame_count") == 1 and not record.get("source_palette"):
                targets[record["width"], record["height"]].add(digest)
        for path in (self.out / "blobs").glob("*/*.png"):
            with Image.open(path) as original:
                if original.size not in targets:
                    continue
                with original.convert("RGBA") as image:
                    digest = sha(image.tobytes())
                    if digest in targets[original.size]:
                        self.recovered_pixels.setdefault((digest, *original.size), path)
        print("verified reusable native rasters", len(self.recovered_pixels), flush=True)

    def read_extent(self, path, start, length):
        handle = self.streams.get(path)
        if handle is None:
            handle = self.streams[path] = self.stack.enter_context(Path(path).open("rb"))
        handle.seek(start)
        payload = handle.read(length)
        if len(payload) != length:
            raise MediaUnavailable("incomplete_archive_extent")
        return payload

    def read_original(self, row, record):
        source = row["source"]
        key = row["asset_key"]
        loc = record["locator"]
        archive = source_archive(record)
        if source == "OT":
            return self.ot.read(key)
        if source in {"OTA", "OTR"}:
            path = Path(archive)
            if path.suffix.casefold() != ".lpk":
                return path.read_bytes()
            lpk = self.archives.get(path)
            if lpk is None:
                game = {"OTA": "Ore-tachi ni Tsubasa wa Nai AfterStory",
                        "OTR": "Ore-tachi ni Tsubasa wa Nai R"}[source]
                lpk = self.archives[path] = self.pc_lpk.load(str(path), game=game)
                self.stack.callback(lpk["f"].close)
                self.stack.callback(lpk["mm"].close)
            member = loc.get("entry") if isinstance(loc, dict) else record["member"]
            entry = self.pc_lpk.info(lpk, member)
            if not entry:
                raise MediaUnavailable("original_archive_member_not_found")
            if lpk["prefix"] and not lpk["flags"] & self.pc_lpk.X.IS_COMPRESSED:
                # For uncompressed LPKs, the archive counts the shared prefix in sc.
                stop = entry["off"] + entry["sc"] - len(lpk["prefix"])
                payload = bytearray(lpk["mm"][entry["off"]:stop])
                if lpk["flags"] & self.pc_lpk.X.IS_ENCRYPTED2:
                    self.pc_lpk.X.decrypt_content_2_full(payload, self.pc_lpk.X.CONTENT_XOR)
                if lpk["flags"] & self.pc_lpk.X.IS_ENCRYPTED1:
                    self.pc_lpk.X.decrypt_content_1_first_256(payload, lpk["k1"], self.pc_lpk.X.ROTATE_PATTERN)
                return bytes(lpk["prefix"] + payload)
            return self.pc_lpk.read(lpk, member)
        if source == "NP":
            return self.read_extent(archive, loc["offset"], loc["raw_bytes"])
        if record.get("storage") == "loose_file":
            return Path(record["source_path"]).read_bytes()
        if record.get("compressed"):
            return self.vita.cpk(Path(archive)).file_bytes(record["toc_index"])
        return self.read_extent(archive, record["offset"], record["size"])

    def existing_candidates(self, row, record):
        archive = Path(source_archive(record) or "").name.casefold()
        candidates = self.existing[row["source"], Path(row["name"]).stem.casefold()]
        if row["source"] == "OTA" and archive == "script.lpk" and record.get("subkind") == "source_companion_data":
            return [OTA_PROGRAM_CACHE / row["name"]]
        if row["source"] not in {"OTV", "NP"}:
            return [path for src, path in candidates if Path(src).name.casefold() == archive]
        return [path for _, path in candidates]

    def store(self, digest, suffix, data):
        rel = Path("blobs") / digest[:2] / (digest + suffix)
        if rel in self.objects:
            self.checks["deduplicated_logical_rows"] += 1
            return rel.as_posix()
        destination = self.out / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        size = data.stat().st_size if isinstance(data, Path) else len(data)
        if destination.exists():
            if destination.stat().st_size != size or file_sha(destination) != digest:
                raise RuntimeError(f"existing media blob mismatch: {destination}")
            self.checks["reused_blob"] += 1
        elif isinstance(data, Path):
            os.link(data, destination)
            self.checks["hardlinked_blob"] += 1
            self.checks["hardlinked_bytes"] += size
        else:
            with tempfile.NamedTemporaryFile(dir=destination.parent, suffix=".tmp", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(data)
            try:
                temporary.replace(destination)
            finally:
                temporary.unlink(missing_ok=True)
            self.checks["written_blob"] += 1
            self.checks["written_bytes"] += size
        self.objects[rel] = size
        return rel.as_posix()

    def bind(self, row, record, data, suffix, representation, evidence, digest=None, dimensions=None):
        digest = digest or (file_sha(data) if isinstance(data, Path) else sha(data))
        relative = self.store(digest, suffix, data)
        result = {"status": "available", "path": relative, "sha256": digest,
                  "bytes": self.objects[Path(relative)], "media_format": suffix[1:],
                  "representation": representation, "evidence": evidence}
        if dimensions:
            result["width"], result["height"] = dimensions
        if representation == "original_payload":
            self.raw_available[row["raw_sha256"], suffix] = result.copy()
        if representation == "native_pixels":
            self.native_available[row["raw_sha256"], visual_identity(record)] = result.copy()
        return result

    def from_existing(self, row, record):
        expected_raw = row["raw_sha256"]
        expected_visual = visual_identity(record)
        for path in self.existing_candidates(row, record):
            if not path.is_file():
                continue
            suffix = path.suffix.casefold()
            if row["kind"] == "image" and suffix in IMAGE_FORMATS.values():
                try:
                    with Image.open(path) as im, im.convert("RGBA") as pixels:
                        dimensions = pixels.size
                        raster_digest = sha(pixels.tobytes())
                        index_sha = sha(im.tobytes()) if im.mode == "P" else None
                except (OSError, ValueError):
                    continue
                expected_indices = record.get("bindings", {}).get("index_sha256")
                if (expected_visual and raster_digest == expected_visual
                        and dimensions == (record["width"], record["height"])) and (
                        not expected_indices or index_sha == expected_indices):
                    return self.bind(row, record, path, suffix, "native_pixels", "indexed_rgba8_sha256",
                                     dimensions=dimensions)
                continue
            digest = file_sha(path)
            if expected_raw and digest == expected_raw:
                return self.bind(row, record, path, suffix, "original_payload", "indexed_raw_sha256",
                                 digest=digest)
            bw = record.get("bw", {})
            if suffix == ".ogg" and digest == bw.get("embedded_stream_sha256"):
                return self.bind(row, record, path, suffix, "original_embedded_stream",
                                 "indexed_embedded_sha256", digest=digest)
        if row["source"] == "NP" and expected_visual and not record.get("source_palette"):
            dimensions = record["width"], record["height"]
            path = self.recovered_pixels.get((expected_visual, *dimensions))
            if path:
                return self.bind(row, record, path, ".png", "native_pixels",
                                 "indexed_rgba8_sha256", dimensions=dimensions)
        return None

    def decode_image(self, row, record, payload):
        suffix = Path(row["name"]).suffix.casefold()
        if suffix == ".elg":
            append_path(LUCIFEN)
            from elg2png import Reader
            return Reader(payload).decode()
        if row["source"] == "NP":
            return self.decode_np_image(record, payload)
        return Image.open(BytesIO(payload))

    def decode_np_image(self, record, payload):
        np_source = self.np
        import ctypes

        if payload.startswith(b"DSC FORMAT 1.00"):
            payload = np_source.dsc_decompress(payload)
        if payload[4:8] == b"bw  ":
            payload = np_source.bw_decode.parse_bw(payload)["payload"]
        if payload.startswith(b"CompressedBG"):
            header = np_source.cbg_decode.read_header(payload)
            width, height, bpp = header["w"], header["h"], header["bpp"]
            if self.np_fast_cbg and header["ver"] == 1 and bpp in (8, 24, 32):
                result = ctypes.create_string_buffer(width * height * 4)
                if self.np_fast_cbg(payload, len(payload), result, len(result)) == 0:
                    rgba = result.raw
                    if sha(rgba) == visual_identity(record):
                        img = Image.frombytes("RGBA", (width, height), rgba)
                        with img:
                            return img.convert({8: "L", 24: "RGB", 32: "RGBA"}[bpp])
            _, pixels = np_source.cbg_decode.decode(payload)
        elif record.get("format") == "BGI-raw-bitmap":
            width, height, bpp = struct.unpack_from("<HHI", payload)
            pixels = payload[16:]
        elif record.get("format") == "BGI-BMP/BGRA":
            offset, _dib, width, height = struct.unpack_from("<IIii", payload, 10)
            return Image.frombytes("RGBA", (width, abs(height)), payload[offset:], "raw", "BGRA", 0,
                                   -1 if height > 0 else 1)
        else:
            return Image.open(BytesIO(payload))
        modes = {8: ("L", "L"), 16: ("RGB", "BGR;16"), 24: ("RGB", "BGR"), 32: ("RGBA", "BGRA")}
        mode, order = modes[bpp]
        return Image.frombytes(mode, (width, height), pixels, "raw", order)

    def otv_audio(self, row, record, payload):
        append_path(SHARED / "shared-media/lib")
        import av

        start, length = record.get("trim_start"), record.get("effective_samples")
        proof = record.get("effective_pcm_sha256")
        codec = record.get("codec")
        if codec not in {"adx", "hca"} or start is None or length is None or not proof:
            raise MediaUnavailable("missing_verified_psv_pcm_contract")
        packed = bytearray()
        consumed = 0
        channels, rate = record["channels"], record["sample_rate"]
        unit = channels * 4
        stop = start + length
        with av.open(BytesIO(payload), format=codec) as container:
            stream, = container.streams.audio
            stream.codec_context.thread_count = 1
            convert = av.AudioResampler(format="s32", layout=stream.layout, rate=stream.rate)

            def consume(frame):
                nonlocal consumed
                for pcm in convert.resample(frame):
                    first = max(start - consumed, 0)
                    last = min(pcm.samples, stop - consumed)
                    if first < last:
                        packed.extend(memoryview(pcm.planes[0])[first * unit:last * unit])
                    consumed += pcm.samples

            try:
                for frame in container.decode(stream):
                    if frame.is_corrupt:
                        raise MediaUnavailable("psv_audio_decoder_flagged_corruption")
                    consume(frame)
            except av.InvalidDataError:
                if codec != "adx" or consumed < stop:
                    raise MediaUnavailable("psv_audio_decoder_rejected_stream") from None
            consume(None)
        if len(packed) != length * unit or sha(packed) != proof:
            raise MediaUnavailable("decoded_pcm_does_not_match_index")
        use_16bit = not any(packed[0::4]) and not any(packed[1::4])
        if use_16bit:
            pcm = bytearray(len(packed) // 2)
            pcm[0::2], pcm[1::2] = packed[2::4], packed[3::4]
        else:
            pcm = packed
        out = BytesIO()
        with wave.open(out, "wb") as wav:
            wav.setnchannels(channels)
            wav.setsampwidth(2 if use_16bit else 4)
            wav.setframerate(rate)
            wav.writeframes(pcm)
        result = self.bind(row, record, out.getvalue(), ".wav", "native_pcm",
                           "indexed_raw_and_effective_pcm32_sha256")
        result.update(pcm_bits_per_sample=16 if use_16bit else 32, effective_pcm_sha256=proof)
        return result

    def original_result(self, row, record, payload):
        suffix = Path(row["name"]).suffix.casefold()
        kind = row["kind"]
        if kind == "video":
            return self.bind(row, record, payload, suffix, "original_payload", "indexed_raw_sha256",
                             digest=row["raw_sha256"])
        if kind == "audio":
            if payload.startswith(b"OggS"):
                return self.bind(row, record, payload, ".ogg", "original_payload", "indexed_raw_sha256",
                                 digest=row["raw_sha256"])
            if row["source"] == "NP":
                audio_payload = (self.np.dsc_decompress(payload)
                                 if payload.startswith(b"DSC FORMAT 1.00") else payload)
                if audio_payload[4:8] == b"bw  ":
                    try:
                        info = self.np.bw_decode.parse_bw(audio_payload)
                    except self.np.bw_decode.BwError as error:
                        raise MediaUnavailable("invalid_bgi_audio_wrapper") from error
                    stream = info["payload"]
                    digest = sha(stream)
                    if info["kind"] == "ogg" and digest == record.get("bw", {}).get("embedded_stream_sha256"):
                        return self.bind(row, record, stream, ".ogg", "original_embedded_stream",
                                         "indexed_embedded_sha256", digest=digest)
            if payload.startswith(b"RIFF") and payload[8:12] == b"WAVE":
                return self.bind(row, record, payload, ".wav", "original_payload", "indexed_raw_sha256",
                                 digest=row["raw_sha256"])
            if row["source"] == "OTV":
                return self.otv_audio(row, record, payload)
            raise MediaUnavailable("original_audio_has_no_verified_playable_representation")
        if kind == "other":
            if row["source"] == "OTV" and row["asset_key"] == "SCRIPT.cpk::chract":
                suffix = ".dat"
            if suffix not in {".gmp", ".lgm", ".ini", ".txt", ".dat", ".lag", ".fon", ".ttf"}:
                raise MediaUnavailable("non_media_or_unhandled_control_format")
            return self.bind(row, record, payload, suffix, "original_payload", "indexed_raw_sha256",
                             digest=row["raw_sha256"])
        visual = visual_identity(record)
        if not visual:
            if suffix == ".lag" and payload.startswith(b"LAG\x00"):
                return self.bind(row, record, payload, suffix, "original_payload", "indexed_raw_sha256",
                                 digest=row["raw_sha256"])
            if suffix == ".png" and payload.startswith(b"\x89PNG\r\n\x1a\n"):
                with Image.open(BytesIO(payload)) as im:
                    return self.bind(row, record, payload, suffix, "original_payload", "indexed_raw_sha256",
                                     digest=row["raw_sha256"], dimensions=im.size)
            raise MediaUnavailable("original_image_has_no_verified_native_raster")
        with self.decode_image(row, record, payload) as native, native.convert("RGBA") as image:
            if image.size != (record["width"], record["height"]) or sha(image.tobytes()) != visual:
                raise MediaUnavailable("decoded_pixels_do_not_match_index")
            dimensions = image.size
            if native.format in IMAGE_FORMATS and payload.startswith(b"\x89PNG\r\n\x1a\n"):
                return self.bind(row, record, payload, ".png", "original_payload", "indexed_raw_and_rgba8_sha256",
                                 digest=row["raw_sha256"], dimensions=dimensions)
            out = BytesIO()
            native.save(out, format="PNG", compress_level=2)
            return self.bind(row, record, out.getvalue(), ".png", "native_pixels", "indexed_raw_and_rgba8_sha256",
                             dimensions=dimensions)

    def build(self, row, *, included):
        result = {field: row[field] for field in ("source", "asset_key", "name", "kind")}
        record = json.loads(row["record_json"])
        result["original_sha256"] = row["raw_sha256"]
        if not included:
            return {**result, "status": "unavailable", "path": None, "reason": "outside_product_scope"}
        if not row["raw_sha256"]:
            return {**result, "status": "unavailable", "path": None, "reason": "no_indexed_raw_identity"}
        suffix = Path(row["name"]).suffix.casefold()
        if row["kind"] == "other" and suffix in {".tob", ".sob", ".dll"}:
            return {**result, "status": "unavailable", "path": None, "reason": "source_program_outside_media"}
        try:
            reused = (self.raw_available.get((row["raw_sha256"], suffix)) or
                      self.native_available.get((row["raw_sha256"], visual_identity(record))))
            materialized = reused or self.from_existing(row, record)
            if reused:
                self.checks["deduplicated_logical_rows"] += 1
            if materialized is None:
                payload = self.read_original(row, record)
                if sha(payload) != row["raw_sha256"]:
                    raise MediaUnavailable("archive_bytes_do_not_match_index")
                materialized = self.original_result(row, record, payload)
        except (FileNotFoundError, KeyError, MediaUnavailable, OSError, ValueError, TypeError) as error:
            return {**result, "status": "unavailable", "path": None,
                    "reason": str(error) if isinstance(error, MediaUnavailable) else type(error).__name__,
                    "detail": str(error)[:400]}
        result.update(materialized)
        if row["kind"] == "video" or result["media_format"] == "lag":
            result["requires_format_adapter"] = True
        if row["kind"] == "image" and visual_identity(record):
            result["rgba8_sha256"] = visual_identity(record)
        result.update({name: record[name] for name in METADATA if name in record})
        return result


def database():
    con = sqlite3.connect(INDEX.as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def scope(con):
    """Use product evidence for the three partial source versions."""
    np_policy = json.loads(NP_POLICY.read_bytes())
    excluded_np = {row["key"] for field in ("excluded_gallery_addresses", "excluded_audio_addresses")
                   for row in np_policy[field]}
    otr_scope = json.loads(OTR_SCOPE.read_bytes())["scene_manifest"]
    otr_scenes = {name + ".tob" for name, row in otr_scope.items()
                  if row["bucket"] in {"r_new", "r_mixed_unpartitioned"}}
    # Shared scenes whose source-specific choice/continuation is still needed.
    otr_scenes.update({"s03c_01d.tob", "s04_05i.tob", "s04_06j1.tob"})
    otr_keys = {key for key, scene in con.execute(
        "select distinct asset_key,scene from asset_use where source='OTR' and resolved=1")
        if scene in otr_scenes}
    # The negative branch's first uniquely proven R voice, without its shared body.
    otr_keys.update(key for key, in con.execute(
        """select asset_key from asset_use where source='OTR' and scene='s03c_01d2.tob'
           and site_json=? and resolved=1 and kind='audio'""", (json.dumps("s03c_01d2.tob@2077"),)))
    otr_keys.add("OTR:data.lpk:bg.txt")
    seam = json.loads(OTV_SEAM.read_bytes())
    takeover = seam["j2_body_fence"]["takeover"]
    donor = {entry["task"] for entry in takeover["retained_nojump_roles"]}
    startup = seam["start"]["original_otv"]
    startup_tasks = set(seam["start"]["psv_control_and_opening_task_refs"])
    otv_conditions = """scene glob 'M0*' or scene in
        ('S01_14J2','S01_01','@system/choices','@system/message-window','@system/system-dialog')"""
    otv_keys = {
        key for key, scene, site in con.execute(f"""select distinct asset_key,scene,site_json from asset_use
            where source='OTV' and resolved=1 and ({otv_conditions})""")
        if (scene != "S01_14J2" or json.loads(site).split(":")[0] in donor)
        and (scene != startup or json.loads(site).split(":")[0] in startup_tasks)
    }
    return excluded_np, otr_keys, otv_keys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scene", help="Publish the fixed OT scene pilot only")
    parser.add_argument("--source", nargs="+", choices=SOURCES, help="Build per-source manifest checkpoints")
    parser.add_argument("--assemble", action="store_true", help="Combine all built checkpoints without rebuilding")
    parser.add_argument("--resume", action="store_true", help="Retain verified rows from this run and retry gaps")
    parser.add_argument("--recover-np-rasters", action="store_true",
                        help="Match previously generated NP PNG files to exact source pixels")
    args = parser.parse_args()
    if not args.scene and args.assemble:
        atomic_jsonlines(HERE / "manifest.jsonl",
                         (row for source in SOURCES for row in jsonlines(HERE / f"manifest-{source}.jsonl")))
        return
    with database() as con, ExitStack() as stack:
        builder = Materializer(HERE, stack)
        if args.scene:
            assets = con.execute(
                """select a.* from asset a where a.source='OT' and a.asset_key in
                (select distinct asset_key from asset_use where source='OT' and scene=?) order by asset_key""",
                (args.scene,),
            )
            rows = [builder.build(asset, included=True) for asset in assets]
            if not rows:
                parser.error("no exact asset addresses for scene")
            atomic_jsonlines(HERE / "pilot-manifest.jsonl", rows)
            print(json.dumps({"items": dict(Counter(row["status"] for row in rows)),
                              "blobs": dict(builder.checks)}, ensure_ascii=False))
            return
        sources = args.source or SOURCES
        excluded_np, otr_keys, otv_keys = scope(con)
        if args.recover_np_rasters and "NP" in sources:
            builder.recover_native_blobs(json.loads(record) for key, record in con.execute(
                "select asset_key,record_json from asset where source='NP' and kind='image'")
                if key not in excluded_np)
        if args.source and "OTR" in sources:
            targets = {digest for key, digest in con.execute("select asset_key,raw_sha256 from asset where source='OTR'")
                       if key in otr_keys}
            for source in ("OT", "OTA"):
                if source not in sources:
                    builder.seed_aliases(source, targets)
        for source in sources:
            assets = con.execute("select * from asset where source=? order by asset_key", (source,))
            checkpoint = HERE / f"manifest-{source}.jsonl"
            previous = ({row["asset_key"]: row for row in jsonlines(checkpoint)}
                        if args.resume and checkpoint.is_file() else {})
            rows = []
            for asset in assets:
                key = asset["asset_key"]
                included = ((source in {"OT", "OTA"}) or (source == "NP" and key not in excluded_np)
                            or (source == "OTR" and key in otr_keys) or (source == "OTV" and key in otv_keys))
                prior = previous.get(key)
                if (included and prior and prior["status"] == "available"
                        and prior["original_sha256"] == asset["raw_sha256"]
                        and (HERE / prior["path"]).is_file()):
                    record = json.loads(asset["record_json"])
                    prior.update({name: record[name] for name in METADATA if name in record})
                    rows.append(prior)
                else:
                    rows.append(builder.build(asset, included=included))
                if len(rows) % 3000 == 0:
                    print(source, len(rows), flush=True)
            atomic_jsonlines(checkpoint, rows)
            print(source, dict(Counter(row.get("reason", row["status"]) for row in rows)),
                  dict(builder.checks), flush=True)
    if not args.source:
        atomic_jsonlines(HERE / "manifest.jsonl",
                         (row for source in SOURCES for row in jsonlines(HERE / f"manifest-{source}.jsonl")))


if __name__ == "__main__":
    main()
