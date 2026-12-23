#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT bulk adapter: classify, build and index the frozen 413-file source set.

This module deliberately reuses the existing OT converter entry
(``dispatch-20261031-node5-ot-scene2-presentation/ot_version_adapter.py``),
the existing lossless SOB loader and the existing source IR.  It does not
re-implement the parser, the VM, the relocator or the full scene entry; it
only drives them once per frozen module and emits batch data.

All source reads are local and read-only.  Dialogue text is never printed;
only module ids, offsets, counts, hashes and derived scene-request ids leave
this module.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import re
import struct
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(r"E:\ZCode Workspace\Galgame")
H = Path(__file__).resolve().parent
D_ROOT = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk")
SOURCE = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"
PROFILE = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
           / "r-local-return-and-conditional-20261019" / "real32-new-provider-20261025-01"
           / "85-v2-ot-source-profile-20261027" / "real-profile-root01")
IR = ROOT / "子代理工作区" / "ISSUE-20261010-06" / "module-b0" / "ir-final-01"
TOOLS = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组" / "工具"
RES_TOOLS = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "工具"
EXE = Path(r"D:\Gal\[Navel]我们没有翅膀\ORE_TUBA.EXE")
CORPUS = (ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "资源组" / "剧本"
          / "scene_ot.jsonl")
CONVERTER = TOOLS / "ot_version_adapter.py"
NODE6 = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
         / "dispatch-20261031-node6-ot-chapter-continuity")
REFERENCE_CANDIDATE = (D_ROOT.parent / "dispatch-20261031-node5-ot-scene2-continuity"
                       / "candidate" / "game")

SCHEMA = "ot-bulk-run/1"
SCHEMA_MODULE = "ot-bulk-module/1"
SCHEMA_CATALOG = "ot-bulk-scene-catalog/1"
SCHEMA_GAPS = "ot-bulk-support-gaps/1"


class BulkError(Exception):
    def __init__(self, code: str, detail: str = ""):
        super().__init__(code + (":" + detail if detail else ""))
        self.code = code
        self.detail = detail


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def tjs_quote(value: str) -> str:
    out = ['"']
    for ch in value:
        code = ord(ch)
        if ch == '"':
            out.append('\\"')
        elif ch == "\\":
            out.append("\\\\")
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif 32 <= code <= 126:
            out.append(ch)
        elif code <= 0xFFFF:
            out.append("\\x%04x" % code)
        else:
            code -= 0x10000
            out.append("\\x%04x" % (0xD800 + (code >> 10)))
            out.append("\\x%04x" % (0xDC00 + (code & 0x3FF)))
    out.append('"')
    return "".join(out)


def name_hash(name: str) -> int:
    value = 0
    for ch in name:
        code = ord(ch)
        if 65 <= code <= 90:
            code += 32
        if 48 <= code <= 57 or 97 <= code <= 122:
            value = ((value * 131) + code) & 0xFFFFFFFF
    return value


def request_hash(text: str) -> int:
    value = 0
    for ch in text:
        value = ((value * 33) + ord(ch)) & 0xFFFFFFFF
    return value


def load_manifest() -> Dict[str, Any]:
    return read_json(PROFILE / "source_manifest.json")


def load_profile() -> Dict[str, Any]:
    return read_json(PROFILE / "version_profile.json")


def load_corpus_meta() -> Dict[str, Dict[str, Any]]:
    rows: Dict[str, Dict[str, Any]] = {}
    with CORPUS.open("r", encoding="utf-8") as stream:
        for index, line in enumerate(stream):
            row = json.loads(line)
            safe = {
                "scene_id": row.get("scene_id"),
                "source": row.get("source"),
                "script": row.get("script"),
                "source_kind": row.get("source_kind"),
                "text_source": row.get("text_source"),
                "phase": row.get("phase"),
                "route": row.get("route"),
                "next": row.get("next"),
                "next_kind": row.get("next_kind"),
                "line_count": row.get("line_count"),
                "voice_count": row.get("voice_count"),
                "source_order_index": index,
            }
            rows[str(row.get("script"))] = safe
    return rows


def classify(manifest: Dict[str, Any], corpus: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Classify the frozen 413 files without guessing routes.

    388 story modules = 367 corpus scripts + 21 s03c_* modules that are
    referenced by real source control requests but absent from the OT corpus
    (the corpus builder documents that OT s03c is covered by the OTR corpus).
    24 system modules = the remaining code containers.
    1 declaration = user_var.sob (SOB1), not a code container.
    """
    code = [e["module"] for e in manifest["code_containers"]]
    declarations = [e["module"] for e in manifest.get("declarations", [])]
    story: List[str] = []
    system: List[str] = []
    for module in code:
        stem = module[:-4] if module.lower().endswith(".sob") else module
        if stem in corpus or stem.startswith("s03c_"):
            story.append(module)
        else:
            system.append(module)
    return {
        "files": [e["module"] for e in manifest.get("files", [])] or code + declarations,
        "code_containers": code,
        "declarations": declarations,
        "story": story,
        "system": system,
        "counts": {
            "files": len(manifest.get("files", [])) or len(code) + len(declarations),
            "code_containers": len(code),
            "declarations": len(declarations),
            "story": len(story),
            "system": len(system),
            "corpus": len(corpus),
        },
    }


def module_role(module: str, classification: Dict[str, Any]) -> str:
    if module in classification["story"]:
        return "scene"
    if module.lower() == "func_lib.sob":
        return "library"
    return "system"


def module_format(profile: Dict[str, Any], module: str) -> str:
    for entry in profile.get("modules", []):
        if entry.get("module") == module:
            return str(entry.get("format"))
    return "unknown"


def load_converter():
    if not CONVERTER.is_file():
        raise BulkError("E_CONVERTER", str(CONVERTER))
    spec = importlib.util.spec_from_file_location("ot_bulk_existing_converter", str(CONVERTER))
    if spec is None or spec.loader is None:
        raise BulkError("E_CONVERTER_LOAD", str(CONVERTER))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def install_converter_shims(converter, corpus: Dict[str, Dict[str, Any]]) -> None:
    """Reuse the existing converter while avoiding its 28 MB corpus rescan.

    The returned metadata is byte-for-byte the same shape as the converter's
    own ``scene_metadata``; for modules absent from the OT corpus the metadata
    is explicitly marked source-derived and unknown fields stay null.
    """
    original_read_json = converter.read_json
    cache: Dict[str, Any] = {}

    def cached_read_json(path: Path):
        key = str(Path(path).resolve())
        if key not in cache:
            cache[key] = original_read_json(Path(path))
        return cache[key]

    def shim(path: Path, scene_id: str):
        stem = scene_id[3:] if scene_id.startswith("ot_") else scene_id
        if stem in corpus:
            return dict(corpus[stem])
        return {
            "scene_id": scene_id,
            "source": "ot",
            "script": stem,
            "source_kind": "ot",
            "text_source": "ot",
            "phase": None,
            "route": None,
            "next": None,
            "next_kind": None,
            "line_count": None,
            "voice_count": None,
            "source_order_index": None,
            "metadata_source": "source_derived_uncorpora",
        }

    converter.read_json = cached_read_json
    converter.scene_metadata = shim


def build_one(converter, module: str, out_dir: Path, workspace: Path,
              role: str, run_id: str, fmt: str = "unknown") -> Dict[str, Any]:
    scene = module[:-4] if module.lower().endswith(".sob") else module
    out_dir.mkdir(parents=True, exist_ok=False)
    args = argparse.Namespace(
        workspace=str(workspace),
        source_root=str(SOURCE),
        old_profile=str(PROFILE),
        old_ir=str(IR),
        loader=str(TOOLS / "lucifen_sob_loader.py"),
        exe=str(EXE),
        scene=scene,
        scene_corpus=str(CORPUS),
        out=str(out_dir),
        summary=str(out_dir / "build_summary.json"),
        contract=str(out_dir / "ot_contract.json"),
    )
    buffer = io.StringIO()
    started = time.time()
    with contextlib.redirect_stdout(buffer):
        code = converter.build(args)
    elapsed = time.time() - started
    if code != 0:
        raise BulkError("E_CONVERTER_RC", "%s:%d" % (module, code))
    try:
        stdout = json.loads(buffer.getvalue().strip().splitlines()[-1])
    except Exception:
        stdout = {"raw": buffer.getvalue()[:500]}
    bundle_path = out_dir / "ot_bundle.tjs"
    contract_path = out_dir / "ot_contract.json"
    summary_path = out_dir / "build_summary.json"
    if not bundle_path.is_file() or not contract_path.is_file():
        raise BulkError("E_CONVERTER_OUTPUT", module)
    contract = read_json(contract_path)
    source_sha = contract["source"]["rechecked"]["scene"]["sha256"]
    bundle_id = "%s-%s" % (scene, source_sha[:12])
    postprocess_bundle(bundle_path, module, source_sha, role, bundle_id, run_id)
    bundle_sha = sha_file(bundle_path)
    contract["bulk"] = {
        "schema": SCHEMA_MODULE,
        "run_id": run_id,
        "module": module,
        "role": role,
        "bundle_id": bundle_id,
        "bundle_path": str(bundle_path),
        "bundle_sha256": bundle_sha,
        "bundle_bytes": bundle_path.stat().st_size,
        "build_seconds": round(elapsed, 3),
        "metadata_source": contract.get("scene_selection", {}).get("metadata_source", "scene_ot.jsonl"),
        "converter": str(CONVERTER),
    }
    write_json(contract_path, contract)
    if summary_path.is_file():
        summary = read_json(summary_path)
        summary["bulk"] = contract["bulk"]
        write_json(summary_path, summary)
    return {
        "module": module,
        "module_stem": scene,
        "role": role,
        "format": fmt,
        "source_sha256": source_sha,
        "source_bytes": contract["source"]["rechecked"]["scene"]["bytes"],
        "bundle_id": bundle_id,
        "bundle_path": str(bundle_path),
        "bundle_sha256": bundle_sha,
        "bundle_bytes": bundle_path.stat().st_size,
        "contract_path": str(contract_path),
        "contract_sha256": sha_file(contract_path),
        "summary_path": str(summary_path),
        "metadata_source": contract["bulk"]["metadata_source"],
        "status": "built",
        "elapsed_seconds": round(elapsed, 3),
        "converter_stdout": stdout,
    }


def postprocess_bundle(path: Path, module: str, source_sha: str, role: str,
                       bundle_id: str, run_id: str) -> None:
    text = path.read_text(encoding="utf-8")
    if "var OTK10Bundle =" not in text:
        raise BulkError("E_BUNDLE_SHAPE", module)
    text = text.replace("var OTK10Bundle =", "var OTK10Bundle2 =", 1)
    text = text.replace("global.OTK10Bundle = OTK10Bundle;",
                        "global.OTK10Bundle2 = OTK10Bundle2;")
    text = text.replace("global.OTK10BundleReady = 1;",
                        "global.OTK10Bundle2Ready = 1;")
    header = (
        "// OT bulk bundle; module=%s; source_sha256=%s; role=%s; bundle_id=%s; run=%s\n"
        "// Generated by ot_bulk_adapter.py via the existing ot_version_adapter.py; data only.\n"
        % (module, source_sha, role, bundle_id, run_id)
    )
    trailer = (
        "\nglobal.OTK10BulkBundleId = %s;\n"
        "global.OTK10BulkBundleModule = %s;\n"
        "global.OTK10BulkBundleRole = %s;\n"
        % (tjs_quote(bundle_id), tjs_quote(module), tjs_quote(role))
    )
    path.write_text(header + text.rstrip("\n") + trailer, encoding="utf-8", newline="\n")


def read_ascii_string(data: bytes, header: int, offset: int, limit: int = 512) -> Optional[str]:
    start = header + offset
    if start < 0 or start >= len(data):
        return None
    end = data.find(b"\x00", start)
    if end < 0 or end - start > limit:
        return None
    raw = data[start:end]
    if not raw or not all(32 <= b < 127 for b in raw):
        return None
    return raw.decode("ascii")


def parse_text_header(text: str) -> Dict[str, Any]:
    """Parse only structural text metadata; never return the dialogue body."""
    tag = ""
    token = ""
    body_chars = None
    if text.startswith("#"):
        slash = text.find("\\")
        if slash > 1:
            tag = text[1:slash]
            rest = text[slash + 1:]
            end = rest.find("$")
            token = rest[:end] if end >= 0 else rest
            token = token.split("\\")[0].strip()
            if not re.fullmatch(r"[A-Za-z0-9_]{1,32}", token):
                token = ""
    if "$&" in text:
        body = text.split("$&", 1)[1]
        if body.endswith("$"):
            body = body[:-1]
        body_chars = len(body)
    return {
        "tag": tag,
        "voice_token": token or None,
        "body_chars": body_chars,
        "has_body": body_chars is not None,
    }


def load_handler_meta() -> Dict[int, Dict[str, Any]]:
    """Read the current (read-only) runtime's installed native handlers."""
    handlers: Dict[int, Dict[str, Any]] = {}
    sources = {
        "ot_scene_bridge.tjs": "control/vm bridge",
        "ot_resource_presentation.tjs": "resource/presentation",
        "ot_character_native.tjs": "character",
        "ot_scene_effects_native.tjs": "effects",
    }
    approximate = {
        4397184: ("host-equivalent fade; not the original 0x4BA320 effect", "approximate"),
        4385488: ("200 ms PIC alpha fade; not original UI object pixel/vertex effect", "approximate"),
        4352528: ("SE entry records a0/flag; does not open/play SE", "approximate"),
        4385072: ("UI text/effect entry records source args", "approximate"),
        4391488: ("UI start host approximation", "approximate"),
        4398240: ("host character slot 6 + CHR base; full UI manager table not copied", "approximate"),
        4352288: ("resource/presentation host layer; subset of CHR/PIC semantics", "approximate"),
        4389664: ("resource object host layer", "approximate"),
    }
    family = {
        4334032: "scene_control", 4334000: "scene_control", 4334064: "scene_control",
        4398752: "text_display",
        4298032: "string_ui", 4298064: "string_ui", 4298336: "string_ui",
        4299648: "string_ui", 4295168: "string_ui", 4298432: "string_ui",
        4297696: "string_ui",
        4397008: "audio", 4396736: "audio", 4352528: "audio",
        4398240: "character", 4395872: "character", 4352960: "character",
        4352992: "character", 4352784: "character", 4387216: "character",
        4385072: "character", 4391488: "character", 4394064: "character",
        4387648: "character", 4391424: "character", 4397328: "character",
        4352288: "resource_bitmap", 4389264: "resource_bitmap",
        4389520: "resource_bitmap", 4352752: "resource_bitmap",
        4385488: "resource_bitmap", 4389664: "resource_bitmap",
        4351776: "resource_bitmap", 4351360: "resource_bitmap",
        4351296: "resource_bitmap", 4351424: "resource_bitmap",
        4351520: "resource_bitmap", 4304048: "resource_bitmap",
        4304864: "resource_bitmap", 4304896: "resource_bitmap",
        4303856: "resource_bitmap", 4303888: "resource_bitmap",
        4305376: "resource_bitmap", 4304288: "resource_bitmap",
        4304112: "resource_bitmap", 4305360: "resource_bitmap",
        4305280: "resource_bitmap",
    }
    for name, label in sources.items():
        path = NODE6 / name
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r'OTK10NativeHandlers\["" \+ (\d+)\] = (\w+);', text):
            va = int(match.group(1))
            fn = match.group(2)
            handlers[va] = {
                "va": va,
                "function": fn,
                "file": name,
                "area": label,
                "family": family.get(va, "unknown_semantics"),
                "fidelity": approximate.get(va, ("handler installed", "implemented"))[1],
                "note": approximate.get(va, ("handler installed", "implemented"))[0],
                "patch_target": name,
            }
    # The current runtime has installed handlers whose business family was not
    # in the small explicit table above.  Keep them out of the unknown bucket:
    # they are installed, even when their fidelity is approximate.
    for va, row in handlers.items():
        if row["family"] != "unknown_semantics":
            continue
        if va == 4304768:
            row["family"] = "input_control"
        elif row["file"] == "ot_resource_presentation.tjs":
            row["family"] = "resource_presentation"
        elif row["file"] == "ot_scene_bridge.tjs":
            row["family"] = "vm_support"
    return handlers


def load_source_containers(modules: Sequence[str]) -> Dict[str, Dict[str, Any]]:
    sys.path.insert(0, str(TOOLS))
    import lucifen_sob_loader as loader
    containers: Dict[str, Dict[str, Any]] = {}
    for module in modules:
        path = SOURCE / module
        if not path.is_file():
            raise BulkError("E_SOURCE_MISSING", str(path))
        data = path.read_bytes()
        container = loader.parse_container(data, module)
        containers[module] = {"data": data, "header": container["header"],
                              "ss": container["ss"], "se": container["se"],
                              "container": container}
    return containers


def scan_ir(maps_dir: Path, manifest: Dict[str, Any], profile: Dict[str, Any],
            classification: Dict[str, Any], handlers: Dict[int, Dict[str, Any]]) -> Dict[str, Any]:
    """One pass over the existing source IR.

    Emits the lossless per-instruction source map, native call sites, text
    pointer sites and scene-control requests.  Unknown/dynamic targets are
    preserved, never zero-filled or guessed.
    """
    maps_dir.mkdir(parents=True, exist_ok=True)
    modules = classification["code_containers"]
    module_set = set(modules)
    containers = load_source_containers(modules)
    registration = read_json(IR / "registration.json")
    vector = [int(row["handler_va"]) for row in registration.get("vector", [])]
    module_sha = {e["module"]: e["source_ref"]["sha256"] for e in manifest["code_containers"]}
    format_by_module = {e["module"]: e.get("format") for e in profile.get("modules", [])}

    source_map_path = maps_dir / "source_map.jsonl"
    native_path = maps_dir / "native_sites.jsonl"
    text_path = maps_dir / "text_sites.jsonl"
    push_path = maps_dir / "push_sites.jsonl"
    control_path = maps_dir / "control_requests.json"
    index_path = maps_dir / "module_index.json"

    module_index: Dict[str, Dict[str, Any]] = {}
    opcode_census: Counter = Counter()
    native_by_index: Counter = Counter()
    native_by_va: Counter = Counter()
    text_sites_total = 0
    control_rows: List[Dict[str, Any]] = []
    line_no = 0
    started = time.time()

    with (source_map_path.open("w", encoding="utf-8", newline="\n") as sm,
          native_path.open("w", encoding="utf-8", newline="\n") as nt,
          text_path.open("w", encoding="utf-8", newline="\n") as tx,
          push_path.open("w", encoding="utf-8", newline="\n") as ps):
        last_push: Dict[Tuple[str, str], Tuple[int, int, int]] = {}
        push_window: Dict[Tuple[str, str], List[Tuple[int, int, int]]] = defaultdict(list)
        h57_source: Dict[Tuple[str, str], int] = {}
        current_module: Optional[str] = None
        with (IR / "instructions.jsonl").open("r", encoding="utf-8") as stream:
            for line in stream:
                if '"module":"' not in line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                module = row.get("module")
                if module not in module_set:
                    continue
                if module != current_module:
                    current_module = module
                    entry = module_index.setdefault(module, {
                        "module": module,
                        "sha256": module_sha.get(module),
                        "format": format_by_module.get(module),
                        "role": module_role(module, classification),
                        "instructions": 0,
                        "opcode_counts": Counter(),
                        "blocks": set(),
                        "procedures": set(),
                        "control_targets": 0,
                        "unresolved_targets": 0,
                        "native_sites": 0,
                        "text_sites": 0,
                        "h1_static": 0,
                        "h1_dynamic": 0,
                        "h0": 0,
                        "h2": 0,
                        "unknown_operands": 0,
                        "null_control_slots": 0,
                        "decode_status": Counter(),
                        "rows_sha256": hashlib.sha256(),
                        "first_line": line_no + 1,
                        "last_line": line_no,
                    })
                entry = module_index[module]
                codeoffset = row.get("codeoffset")
                fileoffset = row.get("fileoffset")
                op = row.get("op")
                block = row.get("block_id")
                line_no += 1
                entry["instructions"] += 1
                entry["opcode_counts"][str(op)] += 1
                opcode_census[str(op)] += 1
                entry["blocks"].add(block)
                for proc in (row.get("procedures") or []):
                    entry["procedures"].add(proc)
                entry["decode_status"][str(row.get("decode_status"))] += 1

                rels: List[List[int]] = []
                unknown: List[List[Any]] = []
                raw_operands = [int(v) for v in (row.get("raw_operands") or [])]
                for operand in (row.get("operands") or []):
                    class_status = operand.get("class_status")
                    class_unknown = bool(class_status and class_status != "spec_matches")
                    if class_unknown:
                        entry["unknown_operands"] += 1
                        if class_status == "unresolved_null_table_entry":
                            entry["null_control_slots"] += 1
                    operand_rels = operand.get("relocations") or []
                    for rel in operand_rels:
                        table = rel.get("table")
                        value = rel.get("value")
                        if isinstance(table, int) and isinstance(value, int):
                            rels.append([table, value])
                            if class_unknown:
                                unknown.append([table, value, class_status])
                    if class_unknown and not operand_rels:
                        unknown.append([None, None, class_status])

                targets = row.get("control_targets") or []
                compact_targets: List[List[Any]] = []
                if targets:
                    entry["control_targets"] += len(targets)
                    for target in targets:
                        tmod = target.get("module")
                        toff = target.get("codeoffset")
                        space = target.get("space")
                        compact_targets.append([tmod, toff, space, target.get("operand_index")])
                        if tmod not in module_set:
                            entry["unresolved_targets"] += 1

                native_index = None
                handler_va = None
                if op == 5:
                    native_index = next((v for t, v in rels if t == 1), None)
                    if native_index is not None and 0 <= native_index < len(vector):
                        handler_va = vector[native_index]
                    entry["native_sites"] += 1
                    if native_index is not None:
                        native_by_index[native_index] += 1
                    if handler_va is not None:
                        native_by_va[handler_va] += 1
                    meta = handlers.get(handler_va)
                    native_row = {
                        "m": module, "co": codeoffset, "fo": fileoffset,
                        "idx": native_index, "va": handler_va,
                        "fn": meta.get("function") if meta else None,
                        "st": meta.get("fidelity") if meta else "unknown",
                        "fam": meta.get("family") if meta else "unknown_semantics",
                        "args": raw_operands,
                        "push": list(last_push.get((module, block), ())),
                        "pushes": [list(item) for item in push_window.get((module, block), [])[-12:]],
                    }
                    nt.write(json.dumps(native_row, ensure_ascii=True) + "\n")

                if op == 8:
                    ptr = next((v for t, v in rels if t == 4), None)
                    raw = raw_operands[0] if raw_operands else None
                    item = (ptr if ptr is not None else -1, codeoffset,
                            raw if raw is not None else -1)
                    last_push[(module, block)] = item
                    window = push_window[(module, block)]
                    window.append(item)
                    if len(window) > 16:
                        del window[:-12]
                    if raw is not None:
                        ps.write(json.dumps({"m": module, "co": codeoffset, "fo": fileoffset,
                                             "raw": raw, "ptr": ptr}, ensure_ascii=True) + "\n")

                if op == 5 and native_index == 57:
                    push = last_push.get((module, block))
                    if push is not None and push[0] >= 0:
                        h57_source[(module, block)] = push[0]

                if op == 5 and native_index == 462:
                    entry["text_sites"] += 1
                    text_sites_total += 1
                    push = last_push.get((module, block))
                    text_row: Dict[str, Any] = {
                        "m": module, "co": codeoffset, "fo": fileoffset,
                        "push_co": push[1] if push else None,
                        "ptr": push[0] if push and push[0] >= 0 else None,
                        "status": "static" if push and push[0] >= 0 else "dynamic",
                    }
                    if push and push[0] >= 0:
                        data = containers[module]["data"]
                        header = containers[module]["header"]
                        start = header + push[0]
                        # SOB0 text slots carry a 3-byte prefix (markup, voice id)
                        # before the NUL-terminated CP932 body, exactly as the
                        # existing build_text_map() reads them.
                        end = data.find(b"\x00", start + 3)
                        if end > start + 3:
                            prefix = data[start:start + 3]
                            raw = data[start + 3:end]
                            text_row["bytes"] = len(raw)
                            text_row["markup"] = prefix[0]
                            text_row["voice_id"] = (prefix[1] << 8) | prefix[2]
                            try:
                                decoded = raw.decode("cp932")
                                text_row["chars"] = len(decoded)
                                meta_text = parse_text_header(decoded)
                                text_row["kind"] = "dialogue" if meta_text["has_body"] else "other"
                                text_row["voice_token"] = meta_text["voice_token"]
                                text_row["body_chars"] = meta_text["body_chars"]
                            except UnicodeDecodeError:
                                text_row["status"] = "decode_error"
                    tx.write(json.dumps(text_row, ensure_ascii=True) + "\n")

                if op == 5 and native_index in (0, 1, 2):
                    push = last_push.get((module, block))
                    request = None
                    source_off = None
                    status = "dynamic"
                    if native_index == 1:
                        source_off = h57_source.get((module, block))
                        if source_off is not None:
                            text = read_ascii_string(containers[module]["data"],
                                                     containers[module]["header"], source_off)
                            if text is not None:
                                request = text
                                status = "static"
                    control_row = {
                        "state": 2 if native_index == 0 else (1 if native_index == 1 else 3),
                        "module": module,
                        "codeoffset": codeoffset,
                        "fileoffset": fileoffset,
                        "handler_index": native_index,
                        "handler_va": handler_va,
                        "status": status,
                        "static_offset": source_off,
                        "request": request,
                        "request_hash": request_hash(request) if request else None,
                        "target_module": (request.lower() + ".sob") if request else None,
                        "push_offset": push[0] if push else None,
                    }
                    control_rows.append(control_row)
                    if native_index == 0:
                        entry["h0"] += 1
                    elif native_index == 1:
                        if request:
                            entry["h1_static"] += 1
                        else:
                            entry["h1_dynamic"] += 1
                    else:
                        entry["h2"] += 1

                sm_row = {
                    "m": module, "co": codeoffset, "fo": fileoffset,
                    "op": op, "b": block,
                }
                if compact_targets:
                    sm_row["ct"] = compact_targets
                if rels:
                    sm_row["rels"] = rels
                if unknown:
                    sm_row["u"] = unknown
                if native_index is not None:
                    sm_row["ni"] = native_index
                line = json.dumps(sm_row, ensure_ascii=True, separators=(",", ":"))
                sm.write(line + "\n")
                entry["rows_sha256"].update(line.encode("utf-8"))
                entry["last_line"] = line_no

    totals = {
        "modules": len(module_index),
        "instructions": sum(v["instructions"] for v in module_index.values()),
        "native_sites": sum(v["native_sites"] for v in module_index.values()),
        "text_sites": text_sites_total,
        "control_targets": sum(v["control_targets"] for v in module_index.values()),
        "unresolved_targets": sum(v["unresolved_targets"] for v in module_index.values()),
        "unknown_operands": sum(v["unknown_operands"] for v in module_index.values()),
        "null_control_slots": sum(v["null_control_slots"] for v in module_index.values()),
        "h1_static": sum(v["h1_static"] for v in module_index.values()),
        "h1_dynamic": sum(v["h1_dynamic"] for v in module_index.values()),
        "h0": sum(v["h0"] for v in module_index.values()),
        "h2": sum(v["h2"] for v in module_index.values()),
    }
    serialisable: Dict[str, Any] = {}
    for module, entry in module_index.items():
        row = dict(entry)
        row["blocks"] = sorted(row["blocks"])
        row["procedures"] = sorted(row["procedures"])
        row["opcode_counts"] = dict(sorted(row["opcode_counts"].items(), key=lambda kv: int(kv[0])))
        row["decode_status"] = dict(row["decode_status"])
        row["rows_sha256"] = row["rows_sha256"].hexdigest()
        serialisable[module] = row
    write_json(index_path, {
        "schema": "ot-bulk-module-index/1",
        "generated_at_unix": int(time.time()),
        "elapsed_seconds": round(time.time() - started, 3),
        "totals": totals,
        "opcode_census": dict(sorted(opcode_census.items(), key=lambda kv: int(kv[0]))),
        "native_by_index": {str(k): v for k, v in sorted(native_by_index.items(), key=lambda kv: (-kv[1], kv[0]))},
        "native_by_va": {str(k): v for k, v in sorted(native_by_va.items(), key=lambda kv: (-kv[1], kv[0]))},
        "modules": serialisable,
    })
    write_json(control_path, {
        "schema": "ot-bulk-control-requests/1",
        "counts": {
            "rows": len(control_rows),
            "state1": sum(1 for r in control_rows if r["state"] == 1),
            "state1_static": sum(1 for r in control_rows if r["state"] == 1 and r["status"] == "static"),
            "state1_dynamic": sum(1 for r in control_rows if r["state"] == 1 and r["status"] != "static"),
            "state2": sum(1 for r in control_rows if r["state"] == 2),
            "state3": sum(1 for r in control_rows if r["state"] == 3),
            "unique_requests": len({r["request"] for r in control_rows if r.get("request")}),
            "missing_targets": sorted({r["request"] for r in control_rows
                                       if r.get("request") and r.get("target_module") not in module_set}),
        },
        "rows": control_rows,
    })
    return {
        "totals": totals,
        "opcode_census": dict(opcode_census),
        "native_by_index": {str(k): v for k, v in native_by_index.items()},
        "native_by_va": {str(k): v for k, v in native_by_va.items()},
        "module_index": serialisable,
        "control_rows": control_rows,
        "paths": {
            "source_map": str(source_map_path),
            "native_sites": str(native_path),
            "text_sites": str(text_path),
            "push_sites": str(push_path),
            "control_requests": str(control_path),
            "module_index": str(index_path),
        },
    }


def build_catalog(run_dir: Path, classification: Dict[str, Any], scan: Dict[str, Any],
                  module_results: Dict[str, Dict[str, Any]], corpus: Dict[str, Dict[str, Any]],
                  run_id: str) -> Dict[str, Any]:
    module_set = set(classification["code_containers"])
    story = set(classification["story"])
    entries: Dict[str, Dict[str, Any]] = {}
    by_module: Dict[str, List[str]] = defaultdict(list)
    collisions: Dict[str, List[str]] = defaultdict(list)
    unresolved: List[Dict[str, Any]] = []
    request_sites: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for row in scan["control_rows"]:
        if row["state"] != 1:
            continue
        if row["status"] != "static" or not row.get("request"):
            unresolved.append({
                "module": row["module"], "codeoffset": row["codeoffset"],
                "handler_va": row["handler_va"], "status": "blocked_dynamic_target",
                "reason": "scene request argument is not a statically resolvable module string",
            })
            continue
        request = row["request"]
        request_sites[request].append({"module": row["module"], "codeoffset": row["codeoffset"],
                                       "fileoffset": row["fileoffset"]})
    for request, sites in sorted(request_sites.items()):
        h = request_hash(request)
        target = request.lower() + ".sob"
        if target not in module_set:
            unresolved.append({
                "request": request, "request_hash": h, "target_module": target,
                "status": "blocked_missing_module", "sites": sites,
            })
            continue
        if target not in story:
            unresolved.append({
                "request": request, "request_hash": h, "target_module": target,
                "status": "blocked_non_scene_module", "sites": sites,
            })
            continue
        collisions[str(h)].append(request)
        result = module_results.get(target)
        if result is None:
            unresolved.append({
                "request": request, "request_hash": h, "target_module": target,
                "status": "blocked_bundle_missing", "sites": sites,
            })
            continue
        entries[str(h)] = {
            "request": request,
            "request_hash": h,
            "module": target,
            "bundle": "bundles/%s/ot_bundle.tjs" % result["module_stem"],
            "bundle_id": result["bundle_id"],
            "role": "scene",
            "state": 1,
            "sites": sites,
            "corpus_present": result["module_stem"] in corpus,
        }
        by_module[target].append(str(h))
    # Opening is an explicit corpus/entry fact, not list order.
    entry_module = "s00_00.sob"
    if entry_module in module_results:
        entries["entry"] = {
            "request": None,
            "request_hash": None,
            "module": entry_module,
            "bundle": "bundles/%s/ot_bundle.tjs" % module_results[entry_module]["module_stem"],
            "bundle_id": module_results[entry_module]["bundle_id"],
            "role": "entry",
            "state": 1,
            "sites": [],
            "corpus_present": entry_module[:-4] in corpus,
        }
        by_module[entry_module].append("entry")
    # One observed state=2 request: EyeCatch, from the existing 40D run log.
    eyecatch = "eyecatch.sob"
    if eyecatch in module_results:
        entries["9548934"] = {
            "request": "EyeCatch",
            "request_hash": 9548934,
            "module": eyecatch,
            "bundle": "bundles/%s/ot_bundle.tjs" % module_results[eyecatch]["module_stem"],
            "bundle_id": module_results[eyecatch]["bundle_id"],
            "role": "system",
            "state": 2,
            "sites": [],
            "corpus_present": False,
            "evidence": "40D final_normal_s2b SCENE_REQUEST state=2 bytes=9 hash=9548934 first=69,121,101,67",
        }
        by_module[eyecatch].append("9548934")
    hash_collisions = {k: v for k, v in collisions.items() if len(set(v)) > 1}
    catalog = {
        "schema": SCHEMA_CATALOG,
        "run_id": run_id,
        "generated_at_unix": int(time.time()),
        "counts": {
            "entries": len(entries),
            "scene_requests": sum(1 for e in entries.values() if e["role"] == "scene"),
            "story_modules": len(story),
            "story_modules_with_bundle": sum(1 for m in story if m in module_results),
            "system_modules_with_bundle": sum(1 for m in classification["system"] if m in module_results),
            "by_module": len(by_module),
            "unresolved": len(unresolved),
            "hash_collisions": len(hash_collisions),
        },
        "entry": "entry",
        "entries": dict(sorted(entries.items(), key=lambda kv: (kv[1]["role"], kv[1]["request"] or ""))),
        "by_module": {k: sorted(v) for k, v in sorted(by_module.items())},
        "unresolved": unresolved,
        "hash_collisions": hash_collisions,
        "state_counts": {
            "state1_sites": scan["totals"]["h1_static"] + scan["totals"]["h1_dynamic"],
            "state1_static": scan["totals"]["h1_static"],
            "state1_dynamic": scan["totals"]["h1_dynamic"],
            "state2_sites": scan["totals"]["h0"],
            "state3_sites": scan["totals"]["h2"],
        },
        "policy": {
            "lookup": "by 32-bit source request hash or exact uppercase request id",
            "unknown": "no catch-all; unresolved requests remain blocked at the call site",
            "route": "derived from real h1 request strings via the preceding h57 copy; no filename/order stitching",
        },
    }
    catalog_path = run_dir / "ot_bulk_scene_catalog.json"
    write_json(catalog_path, catalog)
    write_text(run_dir / "ot_bulk_scene_catalog.tjs", catalog_tjs(catalog))
    return {"catalog": catalog, "catalog_path": str(catalog_path),
            "catalog_tjs": str(run_dir / "ot_bulk_scene_catalog.tjs")}


def catalog_tjs(catalog: Dict[str, Any]) -> str:
    lines = [
        "// Generated by ot_bulk_adapter.py; data-only OT scene catalog.",
        "// Keys are the real 32-bit source scene-request hashes (h1/h0).",
        "var OTK10BulkSceneCatalog = %[];",
        "var OTK10BulkSceneByModule = %[];",
        "var OTK10BulkSceneEntry = %[];",
        "var OTK10BulkSceneUnresolved = %[];",
        "var OTK10BulkSceneMeta = %[];",
    ]
    for key, entry in catalog["entries"].items():
        if key == "entry":
            lines.append("OTK10BulkSceneEntry = %%[module:%s,bundle:%s,bundle_id:%s,role:%s];" % (
                tjs_quote(entry["module"]), tjs_quote(entry["bundle"]),
                tjs_quote(entry["bundle_id"]), tjs_quote(entry["role"])))
            continue
        lines.append("OTK10BulkSceneCatalog[%s] = %%[request:%s,module:%s,bundle:%s,bundle_id:%s,role:%s,state:%d];" % (
            tjs_quote(key), tjs_quote(entry["request"] or ""), tjs_quote(entry["module"]),
            tjs_quote(entry["bundle"]), tjs_quote(entry["bundle_id"]),
            tjs_quote(entry["role"]), entry["state"]))
    for module, keys in catalog["by_module"].items():
        lines.append("OTK10BulkSceneByModule[%s] = [%s];" % (
            tjs_quote(module), ",".join(tjs_quote(k) for k in keys)))
    for index, row in enumerate(catalog["unresolved"]):
        parts = ["index:%d" % index, "status:%s" % tjs_quote(row.get("status", "unresolved"))]
        for name in ("request", "module", "codeoffset", "handler_va"):
            if row.get(name) is not None:
                parts.append("%s:%s" % (name, tjs_quote(str(row[name])) if isinstance(row[name], str) else str(row[name])))
        lines.append("OTK10BulkSceneUnresolved[%d] = %%[%s];" % (index, ",".join(parts)))
    lines.append("OTK10BulkSceneMeta = %%[schema:%s,run_id:%s,entries:%d,scene_requests:%d,story_modules:%d,unresolved:%d,hash_collisions:%d];" % (
        tjs_quote(catalog["schema"]), tjs_quote(catalog["run_id"]),
        catalog["counts"]["entries"], catalog["counts"]["scene_requests"],
        catalog["counts"]["story_modules"], catalog["counts"]["unresolved"],
        catalog["counts"]["hash_collisions"]))
    lines.append("global.OTK10BulkSceneCatalog = OTK10BulkSceneCatalog;")
    lines.append("global.OTK10BulkSceneByModule = OTK10BulkSceneByModule;")
    lines.append("global.OTK10BulkSceneEntry = OTK10BulkSceneEntry;")
    lines.append("global.OTK10BulkSceneUnresolved = OTK10BulkSceneUnresolved;")
    lines.append("global.OTK10BulkSceneMeta = OTK10BulkSceneMeta;")
    lines.append("")
    return "\n".join(lines)


def build_support_gaps(maps_dir: Path, scan: Dict[str, Any], handlers: Dict[int, Dict[str, Any]],
                       classification: Dict[str, Any]) -> Dict[str, Any]:
    modules = scan["module_index"]
    native_by_va = {int(k): v for k, v in scan["native_by_va"].items()}
    native_by_index = {int(k): v for k, v in scan["native_by_index"].items()}
    registration = read_json(IR / "registration.json")
    vector = [int(row["handler_va"]) for row in registration.get("vector", [])]
    index_to_va = {index: vector[index] for index in range(len(vector))}
    va_to_indices: Dict[int, List[int]] = defaultdict(list)
    for index, va in index_to_va.items():
        va_to_indices[va].append(index)
    # Collect per-VA modules and sample sites from the native site stream.
    va_modules: Dict[int, set] = defaultdict(set)
    va_samples: Dict[int, List[Dict[str, Any]]] = defaultdict(list)
    va_sites: Counter = Counter()
    unknown_rows: List[Dict[str, Any]] = []
    with (maps_dir / "native_sites.jsonl").open("r", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            va = row.get("va")
            va_sites[va] += 1
            if va is not None:
                va_modules[va].add(row.get("m"))
                if len(va_samples[va]) < 8:
                    va_samples[va].append({"module": row.get("m"), "codeoffset": row.get("co"),
                                           "fileoffset": row.get("fo"), "handler_index": row.get("idx")})
                if va not in handlers:
                    unknown_rows.append(row)
    implemented = []
    approximate = []
    unknown = []
    for va, count in sorted(va_sites.items(), key=lambda kv: (-kv[1], kv[0])):
        meta = handlers.get(va)
        row = {
            "handler_va": va,
            "handler_indices": sorted(va_to_indices.get(va, [])),
            "sites": count,
            "modules": sorted(va_modules.get(va, set())),
            "module_count": len(va_modules.get(va, set())),
            "samples": va_samples.get(va, []),
            "function": meta.get("function") if meta else None,
            "file": meta.get("file") if meta else None,
            "family": meta.get("family") if meta else "unknown_semantics",
            "fidelity": meta.get("fidelity") if meta else "unknown",
            "note": meta.get("note") if meta else "no installed handler in the current read-only runtime",
            "patch_target": meta.get("patch_target") if meta else "central native layer (39/40)",
        }
        if meta is None:
            unknown.append(row)
        elif meta.get("fidelity") == "approximate":
            approximate.append(row)
        else:
            implemented.append(row)
    family_totals: Dict[str, Dict[str, Any]] = {}
    for row in implemented + approximate + unknown:
        fam = row["family"]
        bucket = family_totals.setdefault(fam, {"family": fam, "sites": 0, "handlers": 0,
                                                "modules": set(), "implemented": 0,
                                                "approximate": 0, "unknown": 0,
                                                "patch_targets": set()})
        bucket["sites"] += row["sites"]
        bucket["handlers"] += 1
        bucket["modules"].update(row["modules"])
        bucket[row["fidelity"] if row["fidelity"] in ("implemented", "approximate", "unknown") else "unknown"] += 1
        if row["patch_target"]:
            bucket["patch_targets"].add(row["patch_target"])
    for bucket in family_totals.values():
        bucket["modules"] = sorted(bucket["modules"])
        bucket["module_count"] = len(bucket["modules"])
        bucket["patch_targets"] = sorted(bucket["patch_targets"])
    # Opcode census: all 47 specs are structurally decoded by the existing IR.
    opcode_census = scan.get("opcode_census", {})
    decode_status = Counter()
    for row in modules.values():
        for key, value in row.get("decode_status", {}).items():
            decode_status[key] += value
    gaps = {
        "schema": SCHEMA_GAPS,
        "run_id": maps_dir.name,
        "generated_at_unix": int(time.time()),
        "denominators": {
            "modules": len(modules),
            "story_modules": len(classification["story"]),
            "system_modules": len(classification["system"]),
            "native_sites": scan["totals"]["native_sites"],
            "distinct_handler_vas": len(va_sites),
            "installed_handler_vas": len(handlers),
            "unknown_handler_vas": len(unknown),
            "implemented_sites": sum(r["sites"] for r in implemented),
            "approximate_sites": sum(r["sites"] for r in approximate),
            "unknown_sites": sum(r["sites"] for r in unknown),
            "opcode_specs": 47,
            "decoded_instructions": scan["totals"]["instructions"],
            "decode_status": dict(decode_status),
            "unknown_operands": scan["totals"]["unknown_operands"],
            "null_control_slots": scan["totals"]["null_control_slots"],
            "dynamic_scene_requests": scan["totals"]["h1_dynamic"],
        },
        "opcode_policy": {
            "decoded": 47,
            "runtime_vm": "existing shared 47-opcode RVMStep (not reimplemented)",
            "note": "structural decode is not semantic execution; native handler coverage is reported separately",
            "census": dict(sorted(opcode_census.items(), key=lambda kv: int(kv[0]))),
        },
        "families": dict(sorted(family_totals.items())),
        "implemented_handlers": implemented,
        "approximate_handlers": approximate,
        "unknown_handlers": unknown,
        "unknown_site_rows": len(unknown_rows),
        "preserved_unknowns": {
            "unknown_operands": scan["totals"]["unknown_operands"],
            "null_control_slots": scan["totals"]["null_control_slots"],
            "unresolved_control_targets": scan["totals"]["unresolved_targets"],
            "dynamic_scene_request_sites": [
                {"module": r["module"], "codeoffset": r["codeoffset"], "handler_va": r["handler_va"]}
                for r in scan["control_rows"] if r["state"] == 1 and r["status"] != "static"
            ],
        },
        "patch_policy": {
            "consumer_owner": "39/40 central public layer",
            "do_not": ["no zero fill", "no fixed success", "no silent unit drop", "no route by filename/order"],
            "unknown_effect": "current runtime throws OTK10_NATIVE_UNRESOLVED at the real call site",
        },
    }
    return gaps


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="OT bulk adapter utilities")
    parser.add_argument("command", choices=["inspect", "build-one", "scan", "catalog", "gaps"])
    parser.add_argument("--run-dir", type=Path, required=False)
    parser.add_argument("--module", required=False)
    args = parser.parse_args(argv)
    manifest = load_manifest()
    profile = load_profile()
    corpus = load_corpus_meta()
    classification = classify(manifest, corpus)
    handlers = load_handler_meta()
    if args.command == "inspect":
        print(json.dumps({"counts": classification["counts"],
                          "story_first": classification["story"][:5],
                          "system": classification["system"]}, ensure_ascii=False))
        return 0
    if args.command == "build-one":
        if not args.run_dir or not args.module:
            raise SystemExit("build-one requires --run-dir and --module")
        converter = load_converter()
        install_converter_shims(converter, corpus)
        role = module_role(args.module, classification)
        result = build_one(converter, args.module, args.run_dir / "bundles" / args.module[:-4],
                           args.run_dir, role, args.run_dir.name,
                           module_format(profile, args.module))
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.command == "scan":
        if not args.run_dir:
            raise SystemExit("scan requires --run-dir")
        result = scan_ir(args.run_dir, manifest, profile, classification, handlers)
        print(json.dumps({"totals": result["totals"]}, ensure_ascii=False))
        return 0
    if args.command == "catalog":
        if not args.run_dir:
            raise SystemExit("catalog requires --run-dir")
        raise SystemExit("catalog is driven by ot_bulk_pipeline.py so bundle results are available")
    if args.command == "gaps":
        if not args.run_dir:
            raise SystemExit("gaps requires --run-dir")
        raise SystemExit("gaps is driven by ot_bulk_pipeline.py so the scan is available")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
