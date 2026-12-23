#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OT image resource identity closure (thread 154).

Thin, repeatable CLI for the 47 remaining OT image requests left by thread 149
after 1311/1311 archive-only materialization.  It reuses the canonical G tools
and the frozen OT source maps; it does not run the original EXE/DLL, the game,
GUI, TVP, ffmpeg, or any materializer.

What it proves
--------------
* The H139/H146 scanner assumed ``PIC\\BG%d%s.ELG`` (no zero padding, naive
  letter suffix).  The original ``func_lib.sob`` helper at 42448 is a generated
  switch over (id, variant) whose cases store literal names from the module
  string table.  This CLI decodes that switch and symbolically executes every
  case for variant 0..7 and sub-index 0..7.
* ``func_lib.sob:108336`` is a six-argument wrapper that reads only its first
  argument (the id) and calls 42448 with ``(id, 0, 1)``; the scanner's second
  numeric value is not read by 108336.  Only a direct 42448 call proves a
  letter/underscore variant.
* Cases 6 and 7 read a sub-index from ``CALLNATIVE`` handler 82, a timer-based
  modulo-8 function (EXE VA 0x419c70).  Their exact file is runtime-dependent;
  the CLI keeps the family domain and does not bind a default image.
* ``id <= 0`` bypasses the static switch and takes the dynamic table path at
  42576; BG0 is therefore not proven to be BG01.

Outputs (all under ``--out``, default the thread 154 H root)
-----------------------------------------------------------
  binding-delta.json              exact/unknown delta with per-row evidence
  alias-map.json                  original request -> actual request/hash
  materialization-plan-154.json   32 exact rows for the canonical 149 CLI
  materialization-plan-siblings.json  2 id76/id77/id78 cycle corrections
  capability-delta.json           structure/capability/resource/runtime layers
  current-readiness-154.json      derived 388-scene readiness with identity layer
  47-rows.tsv                     one line per gap request
  evidence/format-proofs.json     per-exact-row code/string/archive proof
  evidence/arg-verification.json  immediate-argument check for all 438 sites
  self-check.json                 fail-closed checks
  source_manifest.json            input references and hashes
  freeze.json                     frozen inputs/outputs/counts
  indexdelta.json                 Galgame.md delta (no change)
  receipt.json                    delivery receipt

The CLI never writes the shared OT TJS files, the 149 tools, the candidate
assets, or the original source.  It only writes its own output directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

ROOT = Path(r"E:\ZCode Workspace\Galgame")
G = ROOT / "工程" / "我们没有翅膀——格雷塔迦露德与柳木原" / "编程组"
OT = G / "原作忠实层" / "OT"
SEM = G / "原作语义"
TOOLS = G / "工具"
READINESS = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
             / "dispatch-20261103-thread130-ot-handler491501-public"
             / "readiness-after" / "current-readiness.json")
SOURCE_DIR = ROOT / "临时" / "ISSUE-20261011-02" / "four-source-preservation-20261025-01" / "OT-roundtrip"
MAPS = Path(r"D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node6-ot-bulk\maps\ot-bulk-20261101-01")
H149 = ROOT / "子代理工作区" / "ISSUE-20261011-02" / "dispatch-20261103-thread149-ot-image-materialization"
H_DEFAULT = (ROOT / "子代理工作区" / "ISSUE-20261011-02"
             / "dispatch-20261103-thread154-ot-resource-identity-closure")
CANDIDATE = Path(r"D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59\candidate\ot\game")
PIC_LPK = Path(r"D:\Gal\[Navel]我们没有翅膀\PIC.LPK")
SYS_LPK = Path(r"D:\Gal\[Navel]我们没有翅膀\SYS.LPK")
CHR_LPK = Path(r"D:\Gal\[Navel]我们没有翅膀\CHR.LPK")
FUNC_LIB = SOURCE_DIR / "func_lib.sob"
FUNC_LIB_SHA = "cf164153e49b20668dd365c054ecc3af2e22b28f4c2ebe9ef0f06dc31a55338c"
SWITCH_OFFSET = 42980
COMMON_END = 53908
STRING_LO = 0x2A000
STRING_HI = 0x2C000
CST = timezone(timedelta(hours=8))
SCHEMA_DELTA = "apeiria.ot-resource-identity-closure/1"
SCHEMA_CAPABILITY = "apeiria.ot-resource-identity-capability-delta/1"
SCHEMA_READINESS = "apeiria.ot-resource-identity-readiness/1"
SCHEMA_CHECK = "apeiria.ot-resource-identity-check/1"
SCHEMA_MANIFEST = "apeiria.ot-resource-identity-source-manifest/1"
SCHEMA_FREEZE = "apeiria.ot-resource-identity-freeze/1"
SCHEMA_RECEIPT = "apeiria.ot-resource-identity-receipt/1"

sys.path.insert(0, str(SEM))
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(TOOLS / "ot_ota_readiness"))
import source_ir  # noqa: E402
import resource_lookahead as lookahead  # noqa: E402
import ot_cached_resource_binding as binding  # noqa: E402


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------

def now() -> str:
    return datetime.now(CST).strftime("%Y-%m-%dT%H:%M:%S+0800")


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")


def name_hash(name: str) -> int:
    return binding.name_hash(name)


def png_dims(path: Path):
    return binding.png_dims(path) if path.is_file() else None


def scene_modules(readiness: dict) -> List[str]:
    out = []
    for scene in readiness.get("scenes") or []:
        structural = scene.get("structural") or {}
        ref = (structural.get("evidence") or {}).get("source_ref")
        out.append(ref or scene.get("module"))
    return out


# ---------------------------------------------------------------------------
# formatter reconstruction (func_lib.sob:42448)
# ---------------------------------------------------------------------------

def build_formatter_map() -> dict:
    if not FUNC_LIB.is_file():
        raise SystemExit("missing func_lib.sob: %s" % FUNC_LIB)
    data = FUNC_LIB.read_bytes()
    digest = sha_bytes(data)
    if digest != FUNC_LIB_SHA:
        raise SystemExit("func_lib.sob SHA changed: %s != %s; refusing to reuse "
                         "the build-specific switch offsets" % (digest, FUNC_LIB_SHA))
    container = source_ir.parse_container(data, FUNC_LIB.name)
    items = source_ir.decode(container)
    byoff = {item["codeoffset"]: item for item in items}
    header = container["header"]

    def string_at(buffer_offset: int) -> str:
        start = header + buffer_offset
        end = data.find(b"\x00", start)
        return data[start:end].decode("ascii", "replace") if end >= 0 else ""

    def reloc(item: dict, index: int, table: Optional[int] = None) -> Optional[int]:
        for rel in item["operands"][index].get("relocations") or []:
            if table is None or rel.get("table") == table:
                return rel.get("value")
        return None

    def norm(pc: Optional[int]) -> Optional[int]:
        if pc is None:
            return None
        if pc in byoff:
            return pc
        if pc - 4 in byoff:
            return pc - 4
        return pc

    switch = byoff[SWITCH_OFFSET]
    if switch["op"] != 0x07:
        raise SystemExit("func_lib switch offset is not op 0x07")
    targets = [reloc(switch, i, 4) for i in range(1, len(switch["operands"]) - 1)]
    if len(targets) != 79 or any(t is None for t in targets):
        raise SystemExit("unexpected func_lib switch shape: %d targets" % len(targets))

    def run_case(target: int, variant: int, sub: int):
        slots = {96: variant, 4: sub}
        acc = None
        pc = target
        last = None
        last_evidence = None
        for _ in range(300):
            item = byoff.get(pc)
            if item is None:
                return None
            op, raw, nxt = item["op"], item["raw_operands"], item["end_codeoffset"]
            if op == 0x23:
                acc = slots.get(raw[0])
                pc = nxt
            elif op == 0x2D:
                tgt = norm(reloc(item, 2, 4))
                if acc == raw[1]:
                    acc, pc = 1, nxt
                else:
                    acc, pc = 0, tgt
            elif op == 0x1E:
                tgt = norm(reloc(item, 1, 4))
                pc = tgt if acc == 0 else nxt
            elif op == 0x07:
                idx = raw[0]
                entries = [reloc(item, i, 4) for i in range(1, len(item["operands"]) - 1)]
                if not isinstance(acc, int) or not 0 <= acc - idx < len(entries):
                    return None
                pc = entries[acc - idx]
            elif op == 0x22:
                slot = raw[1]
                buf = reloc(item, 0, 4)
                if buf is not None and STRING_LO <= buf <= STRING_HI:
                    last = string_at(buf)
                    last_evidence = {"name": last, "stsp_codeoffset": pc,
                                     "buffer_offset": buf, "file_offset": header + buf}
                    slots[slot] = last
                else:
                    slots[slot] = raw[0]
                pc = nxt
            elif op == 0x06:
                pc = reloc(item, 0, 4)
            elif op == 0x08:
                pc = nxt
            elif op == 0x05:
                acc = sub if reloc(item, 0, 1) == 82 else None
                pc = nxt
            elif op in (0x0C, 0x03, 0x28, 0x13, 0x0B, 0x0D, 0x0E, 0x0F,
                        0x10, 0x11, 0x12, 0x14, 0x15, 0x18, 0x19, 0x29, 0x2A,
                        0x2B, 0x2C, 0x2E):
                pc = nxt
            elif op in (0x01, 0x02):
                return last, last_evidence
            else:
                return None, None
            if pc == COMMON_END:
                return last, last_evidence
        return None, None

    cases = {}
    for index, target in enumerate(targets):
        rules = {}
        all_names = set()
        string_evidence = {}
        for variant in range(8):
            names = []
            for sub in range(8):
                value, evid = run_case(target, variant, sub)
                if value and value not in names:
                    names.append(value)
                if value and evid and value not in string_evidence:
                    string_evidence[value] = evid
            rules[variant] = names
            all_names.update(names)
        cases[index] = {
            "case_index": index,
            "target_codeoffset": target,
            "rules": rules,
            "all_names": sorted(all_names),
            "string_evidence": string_evidence,
            "dynamic_sub_index": index in (6, 7),
        }
    return {
        "source": {"path": str(FUNC_LIB), "bytes": len(data), "sha256": digest,
                   "header": header, "code_size": container["ss"]},
        "switch_codeoffset": SWITCH_OFFSET,
        "common_end": COMMON_END,
        "cases": cases,
    }


# ---------------------------------------------------------------------------
# one-pass scene scan
# ---------------------------------------------------------------------------

def scan_closure(modules: Sequence[str], source_map: Path,
                 refs_path: Path) -> Tuple[List[dict], dict]:
    module_set = set(modules)
    call_targets: Dict[str, Dict[int, Any]] = {}
    with source_map.open("r", encoding="utf-8") as stream:
        for line in stream:
            if '"m":"s' not in line:
                continue
            item = json.loads(line)
            module = item.get("m")
            if module in module_set and item.get("ct"):
                call_targets.setdefault(module, {})[item["co"]] = item["ct"]

    requests: Dict[str, dict] = {}
    errors: List[dict] = []
    for module in modules:
        try:
            data = (SOURCE_DIR / module).read_bytes()
            container = source_ir.parse_container(data, module)
            items = source_ir.decode(container)
            lookahead.SCENE_MODULE = module
            scene_requests = lookahead.Requests()
            rows = [{"co": co, "ct": ct} for co, ct in call_targets.get(module, {}).items()]
            static_paths, _events = lookahead.scan_scene(
                items, data, container["header"], scene_requests, rows)
            lookahead.add_static_paths(scene_requests, static_paths)
            for (kind, name), row in scene_requests.rows.items():
                if kind != "image":
                    continue
                key = name.upper()
                entry = requests.setdefault(key, {
                    "request": key, "hash": name_hash(name),
                    "sources": [], "modules": set(), "evidence": set(),
                })
                entry["modules"].add(module)
                entry["evidence"].update(row.get("evidence") or [])
                entry["sources"].extend(dict(s) for s in (row.get("sources") or []))
        except Exception as exc:  # noqa: BLE001
            errors.append({"module": module, "error": str(exc)[:300]})

    refs = read_json(refs_path)
    for ref in refs.get("static_refs") or []:
        path = (ref.get("path") or "").upper()
        if "%" not in path or not path.startswith(("PIC\\", "CHR\\", "SYS\\")):
            continue
        if path in requests:
            continue
        requests[path] = {
            "request": path, "hash": name_hash(path), "sources": [],
            "modules": set(), "evidence": {"static_printf_template"},
            "template": ref.get("path"),
            "template_modules": ref.get("modules") or {},
            "template_occurrences": ref.get("occurrences"),
            "template_first_offset": ref.get("first_offset"),
            "expected_archive": ref.get("expected_archive"),
        }

    rows = []
    for name, row in sorted(requests.items()):
        sources = sorted(row["sources"], key=lambda s: (
            s.get("module") or "", s.get("codeoffset") if s.get("codeoffset") is not None else -1))
        rows.append({
            "request": name, "hash": row["hash"],
            "modules": sorted(row["modules"]), "module_count": len(row["modules"]),
            "occurrences": len(row["modules"]), "source_sites": len(sources),
            "evidence": sorted(row["evidence"]), "sources": sources,
            "template": row.get("template"),
            "template_modules": row.get("template_modules"),
            "template_occurrences": row.get("template_occurrences"),
            "template_first_offset": row.get("template_first_offset"),
            "expected_archive": row.get("expected_archive"),
        })
    summary = {
        "scenes": len(modules),
        "unique_images": len(rows),
        "occurrences": sum(r["occurrences"] for r in rows),
        "source_sites": sum(r["source_sites"] for r in rows),
        "errors": errors,
    }
    return rows, summary


# ---------------------------------------------------------------------------
# resolution
# ---------------------------------------------------------------------------

def resolve_rows(scan_rows: Sequence[dict], gap_rows: Sequence[dict], formatter: dict, h149_delta: dict) -> dict:
    status_by_request = {r["request"].upper(): r for r in h149_delta["images"]}
    cases = formatter["cases"]
    pic = binding.archive_for("PIC.LPK")
    sys_archive = binding.archive_for("SYS.LPK")
    chr_archive = binding.archive_for("CHR.LPK")
    catalog_text = (OT / "ot_resource_assets.tjs").read_text(encoding="utf-8", errors="replace")
    catalog_hashes = {int(m.group(1)) for m in re.finditer(
        r'OTK10AssetCatalog\["(\d+)"\]\s*=', catalog_text)}

    def entry_info(name: str) -> dict:
        leaf = name.lower() + ".elg"
        found = pic.by_lower.get(leaf)
        info = pic.info(found) if found else None
        dims = pic.dims(found) if found else None
        return {
            "archive": "PIC.LPK", "entry": found or "",
            "entry_offset": (info or {}).get("off"),
            "entry_stored_bytes": (info or {}).get("sc"),
            "entry_plain_bytes": (info or {}).get("so"),
            "width": dims[0] if dims else None,
            "height": dims[1] if dims else None,
            "exists": bool(found),
        }

    def cache_state(actual_request: str) -> dict:
        digest = name_hash(actual_request)
        path = CANDIDATE / "assets" / ("asset_%d.png" % digest)
        return {
            "hash": digest, "target_path": "assets/asset_%d.png" % digest,
            "cache_present": path.is_file(),
            "cache_dims": list(png_dims(path) or []) or None,
            "catalog_present": digest in catalog_hashes,
        }

    exact_rows, dynamic_rows, template_rows = [], [], []
    alias_rows, proofs, plan_rows = [], [], []

    for row in gap_rows:
        request = row["request"]
        status = status_by_request.get(request, {}).get("status", "unknown")
        srcs = row["sources"]
        numeric = sorted({(s.get("numeric_id"), s.get("variant"))
                          for s in srcs if s.get("numeric_id") is not None})
        base = {
            "original_request": request, "original_hash": row["hash"],
            "status_before": status,
            "reason_before": status_by_request.get(request, {}).get("reason", ""),
            "module_count": row["module_count"],
            "source_site_count": row["source_sites"],
            "affected_scenes": row["modules"],
            "sites": [{
                "module": s.get("module"), "codeoffset": s.get("codeoffset"),
                "fileoffset": s.get("fileoffset"), "call_target": s.get("call_target"),
                "helper_role": s.get("helper_role"), "numeric_id": s.get("numeric_id"),
                "variant": s.get("variant"), "push_codeoffset": s.get("push_codeoffset"),
                "push_fileoffset": s.get("push_fileoffset"),
            } for s in srcs],
            "numeric_args": [{"id": n, "variant": v} for n, v in numeric],
        }

        if status == "dynamic":
            template = row.get("template") or request
            if template.upper().startswith("SYS\\RULE%03D"):
                entries = sorted(n for n in sys_archive.names if re.fullmatch(r"rule\d+\.elg", n.lower()))
                domain = {"kind": "archive_bounded", "archive": "SYS.LPK",
                          "count": len(entries), "first": entries[:3], "last": entries[-3:]}
            elif template.upper().startswith("SYS\\MC_BGM%02D"):
                entries = sorted(n for n in sys_archive.names if re.fullmatch(r"mc_bgm\d+\.elg", n.lower()))
                domain = {"kind": "archive_bounded", "archive": "SYS.LPK",
                          "count": len(entries), "first": entries[:3], "last": entries[-3:]}
            elif template.upper().startswith("SYS\\SS_BG%D"):
                entries = sorted(n for n in sys_archive.names if re.fullmatch(r"ss_bg\d+\.elg", n.lower()))
                domain = {"kind": "archive_bounded", "archive": "SYS.LPK",
                          "count": len(entries), "first": entries, "last": entries[-3:]}
            elif template.upper().startswith("SYS\\SS_NAME%D"):
                entries = sorted(n for n in sys_archive.names if re.fullmatch(r"ss_name\d+\.elg", n.lower()))
                domain = {"kind": "archive_bounded", "archive": "SYS.LPK",
                          "count": len(entries), "first": entries, "last": entries[-3:]}
            elif template.upper().startswith("SYS\\SS_%D"):
                entries = sorted(n for n in sys_archive.names if re.fullmatch(r"ss_\d+\.elg", n.lower()))
                domain = {"kind": "archive_bounded", "archive": "SYS.LPK",
                          "count": len(entries), "first": entries[:3], "last": entries[-3:]}
            elif template.upper().startswith("PIC\\%S"):
                domain = {"kind": "concrete_scene_requests_already_bound",
                          "archive": "PIC.LPK", "count": len(pic.names)}
            elif template.upper().startswith("CHR\\%S"):
                domain = {"kind": "concrete_scene_requests_already_bound",
                          "archive": "CHR.LPK", "count": len(chr_archive.names)}
            else:
                domain = {"kind": "system_only_template", "archive": "SYS.LPK",
                          "count": len(sys_archive.names)}
            template_rows.append(dict(
                base, classification="formatter_template", template=template,
                evidence_ref="47-rows.tsv#" + request,
                formatter_source_sha256=formatter["source"]["sha256"],
                template_modules=row.get("template_modules") or {},
                template_first_offset=row.get("template_first_offset"),
                template_occurrences=row.get("template_occurrences"),
                expected_archive=row.get("expected_archive"),
                legal_domain=domain,
                reason="template_is_not_a_concrete_request",
                rootcause=("H149 kept printf-style string-table templates as named "
                           "dynamic unknowns so they would not be counted as missing; "
                           "they have no concrete scene request and no modules in "
                           "the 388-scene closure"),
                minimal_proof_point=("for PIC/CHR templates the concrete names are "
                                     "already present in the 1440 bound requests; for "
                                     "SYS templates the only remaining question is "
                                     "whether a story-scene helper reaches them, which "
                                     "needs a helper call-site trace, not an image binding")))
            continue

        if not numeric:
            raise SystemExit("gap row without numeric args: " + request)
        ids = {n for n, _ in numeric}
        variants = {v for _, v in numeric}
        if len(ids) != 1 or len(variants) != 1:
            raise SystemExit("inconsistent numeric args for %s: %r" % (request, numeric))
        case_index = next(iter(ids))
        direct_42448 = [s for s in srcs if s.get("call_target") == "func_lib.sob:42448"]
        if direct_42448:
            direct_variants = {s.get("variant") for s in direct_42448}
            if len(direct_variants) != 1:
                raise SystemExit("inconsistent direct 42448 variants for " + request)
            effective_variant = next(iter(direct_variants))
            variant_basis = "direct_42448_variant"
        else:
            effective_variant = 0
            variant_basis = "108336_second_arg_unused_base_variant_0"

        if case_index == 0:
            dynamic_rows.append(dict(
                base, classification="unknown_special_path",
                evidence_ref="evidence/format-proofs.json#" + request,
                formatter_source_sha256=formatter["source"]["sha256"],
                formatter={"helper": "func_lib.sob:42448", "case_index": 0,
                           "case_target_codeoffset": cases[0]["target_codeoffset"],
                           "prologue_branch_codeoffsets": [42536, 42548, 42564],
                           "id_le_zero_path_codeoffsets": [42576, 42876, 42904],
                           "switch_case_0_reachable_for_id_zero": False},
                legal_domain={"kind": "unresolved_runtime_table",
                              "table_global": 762, "range": "not statically bounded"},
                reason="id_zero_bypasses_static_switch",
                rootcause=("42448 compares id<=0 and branches to the dynamic table "
                           "lookup at 42576; the 79-entry static switch at 42980 is "
                           "only reached for id>0, so case 0's BG01 literal is not "
                           "the id=0 runtime path"),
                minimal_proof_point=("resolve the 42448 id<=0 table lookup / helper "
                                     "39816 with global 762, or capture the actual "
                                     "id=0 name at runtime; until then do not bind "
                                     "BG0 to BG01 or any default image")))
            continue

        if case_index in (6, 7):
            family = effective_variant
            if family not in (0, 1, 2):
                raise SystemExit("unexpected BG6/7 family %s for %s" % (family, request))
            prefix = "BG%02d%s_" % (case_index, "" if family == 0 else chr(64 + family))
            domain_names = sorted(n for n in pic.names
                                  if re.fullmatch(re.escape(prefix.lower()) + r"[0-7]\.elg", n.lower()))
            candidates = []
            for leaf in domain_names:
                name = leaf[:-4].upper()
                info = entry_info(name)
                st = cache_state("PIC\\%s.ELG" % name)
                candidates.append(dict(name=name, request="PIC\\%s.ELG" % name, **info, **st))
            dynamic_rows.append(dict(
                base, classification="dynamic_family",
                evidence_ref="evidence/format-proofs.json#" + request,
                formatter_source_sha256=formatter["source"]["sha256"],
                formatter={"helper": "func_lib.sob:42448", "case_index": case_index,
                           "case_target_codeoffset": cases[case_index]["target_codeoffset"],
                           "family_selector_arg": effective_variant,
                           "variant_basis": variant_basis,
                           "sub_index_source": "CALLNATIVE handler 82 (timer modulo 8)",
                           "case_block_codeoffsets": ([44224, 44244, 44332]
                                                      if case_index == 6 else
                                                      [45068, 45088, 45176]),
                           "handler_82_va": "0x419c70"},
                legal_domain={"kind": "runtime_sub_index", "count": len(candidates),
                              "range": "0..7", "archive": "PIC.LPK",
                              "candidates": candidates},
                reason="runtime_sub_index_not_statically_provable",
                rootcause=("case 6/7 of func_lib.sob:42448 reads a sub-index from "
                           "CALLNATIVE handler 82, which returns timer_state mod arg "
                           "(arg=8); the static switch has eight literal outputs "
                           "(BG%02d%s_0..7), so no single exact file is proven"),
                minimal_proof_point=("capture the handler-82 return at the concrete "
                                     "scene/site runtime, or prove the timer state is "
                                     "constant for that scene; until then bind the "
                                     "family domain, not a default image"),
                candidates_exist=all(c["exists"] for c in candidates)))
            continue

        names = cases[case_index]["rules"].get(effective_variant) or []
        if len(names) != 1:
            raise SystemExit("no unique formatter name for %s (%s,%s): %r"
                             % (request, case_index, effective_variant, names))
        actual_name = names[0]
        actual_request = "PIC\\%s.ELG" % actual_name
        info = entry_info(actual_name)
        if not info["exists"]:
            raise SystemExit("formatter target missing from PIC.LPK: %s" % actual_name)
        st = cache_state(actual_request)
        alias_kind = ("zero_padding"
                      if re.fullmatch(r"BG0\d+[A-Z]*", actual_name) else
                      "formatter_naming_rule")
        exact_rows.append(dict(
            base, classification="exact", alias_kind=alias_kind,
            actual_request=actual_request, actual_hash=st["hash"],
            actual_name=actual_name, archive=info["archive"], entry=info["entry"],
            entry_offset=info["entry_offset"],
            entry_stored_bytes=info["entry_stored_bytes"],
            entry_plain_bytes=info["entry_plain_bytes"],
            width=info["width"], height=info["height"],
            transform={"formatter": "func_lib.sob:42448", "case_index": case_index,
                       "variant": effective_variant, "variant_basis": variant_basis,
                       "case_target_codeoffset": cases[case_index]["target_codeoffset"],
                       "string_evidence": cases[case_index]["string_evidence"].get(actual_name),
                       "rule": "id/variant -> literal string table entry"},
            evidence_ref="evidence/format-proofs.json#" + request,
            formatter_source_sha256=formatter["source"]["sha256"],
            target_path=st["target_path"], cache_present=st["cache_present"],
            cache_dims=st["cache_dims"], catalog_present=st["catalog_present"],
            reason="formatter_proven_exact",
            rootcause=("scanner constructed PIC\\BG%d%s.ELG without zero padding / "
                       "with a naive letter suffix; the original helper uses a literal "
                       "lookup table")))
        alias_rows.append({"original_request": request, "original_hash": row["hash"],
                           "actual_request": actual_request, "actual_hash": st["hash"],
                           "actual_name": actual_name, "alias_kind": alias_kind,
                           "case_index": case_index, "variant": effective_variant,
                           "variant_basis": variant_basis})
        proofs.append({"original_request": request, "original_hash": row["hash"],
                       "actual_request": actual_request, "actual_hash": st["hash"],
                       "formatter": "func_lib.sob:42448", "case_index": case_index,
                       "case_target_codeoffset": cases[case_index]["target_codeoffset"],
                       "variant": effective_variant, "variant_basis": variant_basis,
                       "string_evidence": cases[case_index]["string_evidence"].get(actual_name),
                       "archive_evidence": info, "sources": base["sites"],
                       "modules": row["modules"]})
        plan_rows.append({"request": actual_request, "hash": st["hash"],
                          "archive": info["archive"], "entry": info["entry"],
                          "entry_offset": info["entry_offset"],
                          "entry_stored_bytes": info["entry_stored_bytes"],
                          "entry_plain_bytes": info["entry_plain_bytes"],
                          "width": info["width"], "height": info["height"],
                          "target_path": st["target_path"],
                          "already_cached": st["cache_present"],
                          "catalog_present": st["catalog_present"]})

    # A scanner name can be a false letter variant of the same base image
    # (e.g. BG2 and BG2A both resolve to BG02).  Keep both alias rows but
    # deduplicate the materialization plan by actual request.
    seen_plan = set()
    dedup_plan = []
    for row in plan_rows:
        if row["request"] in seen_plan:
            continue
        seen_plan.add(row["request"])
        dedup_plan.append(row)
    plan_rows = dedup_plan

    # Optional domain plan for the 6 runtime-selected BG6/BG7 families.  This
    # is not an identity binding; it is the legal 0..7 output set, so a consumer
    # can pre-materialize the whole domain without guessing a default.
    domain_rows = []
    seen_domain = set()
    for row in dynamic_rows:
        if row.get("classification") != "dynamic_family":
            continue
        for candidate in row["legal_domain"]["candidates"]:
            if candidate["request"] in seen_domain:
                continue
            seen_domain.add(candidate["request"])
            domain_rows.append({
                "request": candidate["request"], "hash": candidate["hash"],
                "archive": candidate["archive"], "entry": candidate["entry"],
                "entry_offset": candidate["entry_offset"],
                "entry_stored_bytes": candidate["entry_stored_bytes"],
                "entry_plain_bytes": candidate["entry_plain_bytes"],
                "width": candidate["width"], "height": candidate["height"],
                "target_path": candidate["target_path"],
                "already_cached": candidate["cache_present"],
                "catalog_present": candidate["catalog_present"],
                "identity_status": "domain_only_runtime_selected",
                "source_request": row["original_request"],
            })

    # sibling corrections: id76/id77/id78 formatter cycle
    sibling_rows, sibling_plan = [], []
    for request in ("PIC\\BG76.ELG", "PIC\\BG77.ELG"):
        row = next((r for r in scan_rows if r["request"] == request), None)
        if not row:
            continue
        numeric = sorted({(s.get("numeric_id"), s.get("variant"))
                          for s in row["sources"] if s.get("numeric_id") is not None})
        if len(numeric) != 1:
            continue
        case_index, variant = numeric[0]
        names = cases[case_index]["rules"].get(variant) or []
        if len(names) != 1:
            continue
        actual_name = names[0]
        actual_request = "PIC\\%s.ELG" % actual_name
        info = entry_info(actual_name)
        if not info["exists"]:
            continue
        st = cache_state(actual_request)
        sibling_rows.append({
            "original_request": request, "original_hash": row["hash"],
            "status_before": status_by_request.get(request, {}).get("status", "cache_bound"),
            "classification": "exact_sibling_correction", "outside_gap_47": True,
            "sibling_family": "id76-id77-id78-cycle",
            "actual_request": actual_request, "actual_hash": st["hash"],
            "actual_name": actual_name, "archive": info["archive"], "entry": info["entry"],
            "entry_offset": info["entry_offset"],
            "entry_stored_bytes": info["entry_stored_bytes"],
            "entry_plain_bytes": info["entry_plain_bytes"],
            "width": info["width"], "height": info["height"],
            "target_path": st["target_path"], "cache_present": st["cache_present"],
            "catalog_present": st["catalog_present"],
            "affected_scenes": row["modules"], "module_count": row["module_count"],
            "source_site_count": row["source_sites"],
            "sites": base_sites(row["sources"]),
            "formatter": {"helper": "func_lib.sob:42448", "case_index": case_index,
                          "variant": variant,
                          "case_target_codeoffset": cases[case_index]["target_codeoffset"]},
            "reason": "formatter_proven_exact_sibling",
            "rootcause": ("the scanner's id76/id77 names are shifted by the same "
                          "formatter table that proves the 47's BG78->BG77; the "
                          "archive contains both names, so cache_bound alone did "
                          "not expose the wrong identity"),
        })
        sibling_plan.append({"request": actual_request, "hash": st["hash"],
                             "archive": info["archive"], "entry": info["entry"],
                             "entry_offset": info["entry_offset"],
                             "entry_stored_bytes": info["entry_stored_bytes"],
                             "entry_plain_bytes": info["entry_plain_bytes"],
                             "width": info["width"], "height": info["height"],
                             "target_path": st["target_path"],
                             "already_cached": st["cache_present"],
                             "catalog_present": st["catalog_present"]})

    # per-scene view
    scene_rows = defaultdict(lambda: {"scene": "", "original_gaps": [], "exact": [],
                                      "dynamic": [], "templates": []})
    for r in exact_rows:
        for m in r["affected_scenes"]:
            scene_rows[m]["scene"] = m
            scene_rows[m]["original_gaps"].append(r["original_request"])
            scene_rows[m]["exact"].append({"original_request": r["original_request"],
                                           "actual_request": r["actual_request"],
                                           "actual_hash": r["actual_hash"],
                                           "alias_kind": r["alias_kind"]})
    for r in dynamic_rows:
        for m in r["affected_scenes"]:
            scene_rows[m]["scene"] = m
            scene_rows[m]["original_gaps"].append(r["original_request"])
            scene_rows[m]["dynamic"].append({
                "original_request": r["original_request"],
                "domain": [c["request"] for c in (r["legal_domain"].get("candidates") or [])],
                "range": r["legal_domain"].get("range", ""),
                "classification": r["classification"]})
    for r in template_rows:
        for m in r["affected_scenes"]:
            scene_rows[m]["scene"] = m
            scene_rows[m]["original_gaps"].append(r["original_request"])
            scene_rows[m]["templates"].append(r["template"])

    return {"exact": exact_rows, "dynamic": dynamic_rows, "templates": template_rows,
            "aliases": alias_rows, "proofs": proofs, "plan": plan_rows,
            "siblings": sibling_rows, "sibling_plan": sibling_plan,
            "domain_plan": domain_rows,
            "per_scene": [scene_rows[k] for k in sorted(scene_rows)]}


def base_sites(sources: Sequence[dict]) -> List[dict]:
    return [{"module": s.get("module"), "codeoffset": s.get("codeoffset"),
             "fileoffset": s.get("fileoffset"), "call_target": s.get("call_target"),
             "helper_role": s.get("helper_role"), "numeric_id": s.get("numeric_id"),
             "variant": s.get("variant")} for s in sources]


# ---------------------------------------------------------------------------
# reports
# ---------------------------------------------------------------------------

def build_binding_delta(scan_rows, scan_summary, resolved, formatter, h149_sha) -> dict:
    exact, dynamic, templates = resolved["exact"], resolved["dynamic"], resolved["templates"]
    summary = {
        "gap_requests": len(exact) + len(dynamic) + len(templates),
        "exact": len(exact),
        "dynamic_family": sum(1 for r in dynamic if r["classification"] == "dynamic_family"),
        "unknown_special_path": sum(1 for r in dynamic if r["classification"] == "unknown_special_path"),
        "formatter_template": len(templates),
        "true_missing": 0, "unreachable": 0,
        "unknown": len(dynamic) + len(templates),
        "exact_affected_modules": len({m for r in exact for m in r["affected_scenes"]}),
        "exact_source_sites": sum(r["source_site_count"] for r in exact),
        "dynamic_affected_modules": len({m for r in dynamic for m in r["affected_scenes"]}),
        "dynamic_source_sites": sum(r["source_site_count"] for r in dynamic),
        "plan_rows": len(resolved["plan"]),
        "plan_rows_already_cached": sum(1 for r in resolved["plan"] if r["already_cached"]),
        "sibling_corrections": len(resolved["siblings"]),
        "sibling_plan_rows": len(resolved["sibling_plan"]),
        "dynamic_domain_rows": len(resolved["domain_plan"]),
    }
    return {
        "schema": SCHEMA_DELTA, "thread": "Apeiria thread 154",
        "issue": "ISSUE-20261011-02", "generated_at": now(),
        "scope": ("47 remaining OT image identities after H149 1311/1311 "
                  "archive-only materialization; one-pass 388-scene source-site scan; "
                  "formatter reconstructed from func_lib.sob, not filename guessing"),
        "denominators": {"scenes": scan_summary["scenes"],
                         "unique_image_requests": scan_summary["unique_images"],
                         "image_request_occurrences": scan_summary["occurrences"],
                         "gap_requests": summary["gap_requests"],
                         "format_candidate": 28, "missing_archive": 11,
                         "dynamic_template": 8},
        "summary": summary,
        "exact_resolutions": exact, "unknowns": dynamic + templates,
        "per_scene": resolved["per_scene"],
        "materialization_plan": {
            "schema": "apeiria.ot-resource-materialization-plan/1",
            "thread": "Apeiria thread 154",
            "scope": "H154 exact aliases for the 149 CLI",
            "target_root": str(CANDIDATE), "row_count": len(resolved["plan"]),
            "rows": resolved["plan"],
            "minimal_extension": ("ot_materialize_resource_batch.py currently rejects a plan "
                                  "whose row count is not 1311; add a --plan-count/row-count "
                                  "guard relaxation or pass this plan through a thin caller. "
                                  "Do not edit the canonical 149 tool or assets from this thread."),
        },
        "sibling_corrections": resolved["siblings"],
        "sibling_materialization_plan": {
            "schema": "apeiria.ot-resource-materialization-plan/1",
            "thread": "Apeiria thread 154",
            "scope": ("sibling corrections for the id76/id77/id78 formatter cycle; "
                      "outside the 47 gap but proven by the same formatter"),
            "target_root": str(CANDIDATE), "row_count": len(resolved["sibling_plan"]),
            "rows": resolved["sibling_plan"],
        },
        "dynamic_domain_materialization_plan": {
            "schema": "apeiria.ot-resource-materialization-plan/1",
            "thread": "Apeiria thread 154",
            "scope": ("legal 0..7 output domain of the 6 BG6/BG7 dynamic families; "
                      "domain-only, not a single identity binding"),
            "target_root": str(CANDIDATE), "row_count": len(resolved["domain_plan"]),
            "rows": resolved["domain_plan"],
        },
        "evidence": {
            "func_lib_sobject": formatter["source"],
            "PIC_LPK": {"path": str(PIC_LPK),
                        "sha256": h149_sha["archives"]["PIC.LPK"]["sha256"],
                        "bytes": h149_sha["archives"]["PIC.LPK"]["bytes"]},
            "ot_cached_resource_binding": {
                "path": str(TOOLS / "ot_cached_resource_binding.py"),
                "sha256": h149_sha["tools"]["ot_cached_resource_binding.py"]["sha256"]},
        },
        "not_claimed": ["OT 388 scenes runtime pass", "image decode / AV playback",
                        "the 6 BG6/BG7 runtime sub-index values",
                        "system-only printf templates as story-scene requests"],
    }


def build_capability(delta: dict) -> dict:
    s = delta["summary"]
    return {
        "schema": SCHEMA_CAPABILITY, "thread": "Apeiria thread 154",
        "issue": "ISSUE-20261011-02", "generated_at": now(),
        "denominator": delta["denominators"],
        "layers": {
            "structure": {"classified": s["gap_requests"], "total": 47,
                          "status": "closed_with_evidence",
                          "exact": s["exact"], "dynamic_family": s["dynamic_family"],
                          "unknown_special_path": s["unknown_special_path"],
                          "formatter_template": s["formatter_template"]},
            "capability": {"formatter_proof": "func_lib.sob:42448 + 108336 arg model",
                           "new_exact_aliases": s["exact"],
                           "new_dynamic_domains": s["dynamic_family"],
                           "special_unknown": s["unknown_special_path"],
                           "template_classified": s["formatter_template"]},
            "resource": {"exact_plan_rows": s["plan_rows"],
                         "already_cached": s["plan_rows_already_cached"],
                         "new_materialization_needed": s["plan_rows"] - s["plan_rows_already_cached"],
                         "sibling_corrections": s["sibling_corrections"],
                         "sibling_new_materialization_needed": sum(
                             1 for r in delta["sibling_materialization_plan"]["rows"]
                             if not r["already_cached"]),
                         "true_missing": 0, "runtime_usable": 0},
            "runtime": {"status": "not_run", "reason": "no scene/AV execution in this thread"},
        },
        "not_claimed": delta["not_claimed"],
    }


def build_readiness(base: dict, delta: dict, resolved: dict) -> dict:
    s = delta["summary"]
    scenes = []
    for scene in base.get("scenes") or []:
        module = ((scene.get("structural") or {}).get("evidence") or {}).get("source_ref") or scene.get("module")
        gap = next((r for r in delta["per_scene"] if r["scene"] == module), None)
        dyn = gap["dynamic"] if gap else []
        scenes.append({
            "scene_id": scene.get("scene_id"), "module": module,
            "identity": {"exact": len(gap["exact"]) if gap else 0,
                         "dynamic_family": sum(1 for x in dyn
                                               if x.get("classification") == "dynamic_family"),
                         "special": sum(1 for x in dyn
                                        if x.get("classification") == "unknown_special_path"),
                         "templates": len(gap["templates"]) if gap else 0},
            "structural": scene.get("structural"), "capability": scene.get("capability"),
            "resource": scene.get("resource"), "runtime": scene.get("runtime"),
        })
    return {
        "schema": SCHEMA_READINESS, "thread": "Apeiria thread 154",
        "issue": "ISSUE-20261011-02", "generated_at": now(),
        "denominators": delta["denominators"], "summary": s,
        "layers": {
            "identity_exact": s["exact"], "identity_dynamic": s["dynamic_family"],
            "identity_special": s["unknown_special_path"],
            "identity_template": s["formatter_template"],
            "identity_true_missing": 0, "runtime_usable": 0,
        },
        "scenes": scenes,
        "not_claimed": delta["not_claimed"],
    }


def build_self_check(delta: dict, scan_summary: dict, formatter: dict,
                     resolved: dict, arg_check: dict) -> dict:
    exact, dynamic, templates = resolved["exact"], resolved["dynamic"], resolved["templates"]
    checks = []

    def check(name, passed, detail=None):
        checks.append({"name": name, "passed": bool(passed), "detail": detail or {}})

    check("scenes_388", scan_summary["scenes"] == 388, {"scenes": scan_summary["scenes"]})
    check("unique_images_1487", scan_summary["unique_images"] == 1487,
          {"unique_images": scan_summary["unique_images"]})
    check("occurrences_7460", scan_summary["occurrences"] == 7460,
          {"occurrences": scan_summary["occurrences"]})
    check("gap_47", len(exact) + len(dynamic) + len(templates) == 47,
          {"gap": len(exact) + len(dynamic) + len(templates)})
    check("gap_split_28_11_8", (len(exact) + len(dynamic) + len(templates) == 47 and
                                sum(1 for r in exact if r["status_before"] == "format_candidate") +
                                sum(1 for r in dynamic if r["status_before"] == "format_candidate") == 28 and
                                sum(1 for r in exact if r["status_before"] == "missing_archive") +
                                sum(1 for r in dynamic if r["status_before"] == "missing_archive") == 11 and
                                len(templates) == 8),
          {"format_candidate": sum(1 for r in exact if r["status_before"] == "format_candidate") +
           sum(1 for r in dynamic if r["status_before"] == "format_candidate"),
           "missing_archive": sum(1 for r in exact if r["status_before"] == "missing_archive") +
           sum(1 for r in dynamic if r["status_before"] == "missing_archive"),
           "dynamic": len(templates)})
    check("exact_32_dynamic_6_special_1_template_8",
          len(exact) == 32 and sum(1 for r in dynamic if r["classification"] == "dynamic_family") == 6
          and sum(1 for r in dynamic if r["classification"] == "unknown_special_path") == 1
          and len(templates) == 8,
          {"exact": len(exact),
           "dynamic": sum(1 for r in dynamic if r["classification"] == "dynamic_family"),
           "special": sum(1 for r in dynamic if r["classification"] == "unknown_special_path"),
           "templates": len(templates)})
    check("exact_targets_have_dims",
          all(r["width"] and r["height"] for r in exact),
          {"bad": [r["original_request"] for r in exact if not (r["width"] and r["height"])]})
    check("exact_target_hashes_match_names",
          all(r["actual_hash"] == name_hash(r["actual_request"]) for r in exact),
          {"bad": [r["original_request"] for r in exact
                   if r["actual_hash"] != name_hash(r["actual_request"])]})
    check("plan_rows_deduplicated",
          len({r["request"] for r in resolved["plan"]}) == len(resolved["plan"]),
          {"plan_rows": len(resolved["plan"]),
           "unique": len({r["request"] for r in resolved["plan"]})})
    check("plan_targets_are_exact_actual_targets",
          all(r["request"] in {x["actual_request"] for x in exact}
              for r in resolved["plan"]),
          {"bad": [r["request"] for r in resolved["plan"]
                   if r["request"] not in {x["actual_request"] for x in exact}]})
    check("dynamic_families_8_candidates",
          all(r["legal_domain"]["count"] == 8 and r["candidates_exist"] for r in dynamic
              if r["classification"] == "dynamic_family"),
          {"bad": [r["original_request"] for r in dynamic
                   if r["classification"] == "dynamic_family"
                   and not (r["legal_domain"]["count"] == 8 and r["candidates_exist"])]})
    check("templates_have_no_scene_modules",
          all(not r["affected_scenes"] for r in templates),
          {"bad": [r["original_request"] for r in templates if r["affected_scenes"]]})
    check("sibling_targets_exist",
          all(r["entry"] for r in resolved["siblings"]),
          {"rows": len(resolved["siblings"])})
    check("dynamic_domain_rows_exist",
          all(r["entry"] for r in resolved["domain_plan"]),
          {"rows": len(resolved["domain_plan"]),
           "bad": [r["request"] for r in resolved["domain_plan"] if not r["entry"]]})
    check("formatter_all_cases_have_names",
          all(c["all_names"] for c in formatter["cases"].values()),
          {"bad": [k for k, c in formatter["cases"].items() if not c["all_names"]]})
    check("formatter_dynamic_cases_6_7",
          formatter["cases"][6]["target_codeoffset"] == 44224
          and formatter["cases"][7]["target_codeoffset"] == 45068,
          {"case6_target": formatter["cases"][6]["target_codeoffset"],
           "case7_target": formatter["cases"][7]["target_codeoffset"],
           "case6_names": formatter["cases"][6]["all_names"][:3],
           "case7_names": formatter["cases"][7]["all_names"][:3]})
    check("arg_sites_immediate",
          arg_check["summary"]["all_args_immediate"] == arg_check["summary"]["requests"],
          arg_check["summary"])
    check("func_lib_sha_pinned", formatter["source"]["sha256"] == FUNC_LIB_SHA,
          {"sha256": formatter["source"]["sha256"]})
    return {"schema": SCHEMA_CHECK, "generated_at": now(),
            "passed": all(c["passed"] for c in checks), "checks": checks}


def verify_args(scan_rows: Sequence[dict]) -> dict:
    modules = {}
    for row in scan_rows:
        for site in row["sources"]:
            modules.setdefault(site["module"], None)
    for module in modules:
        data = (SOURCE_DIR / module).read_bytes()
        container = source_ir.parse_container(data, module)
        items = source_ir.decode(container)
        modules[module] = (items, {i["codeoffset"]: i for i in items})
    requests = []
    for row in scan_rows:
        site_rows = []
        for site in row["sources"]:
            items, byoff = modules[site["module"]]
            seq, pc = [], site.get("push_codeoffset")
            while pc is not None and pc <= site["codeoffset"]:
                item = byoff.get(pc)
                if item is None:
                    break
                seq.append(item)
                if pc == site["codeoffset"]:
                    break
                pc = item["end_codeoffset"]
            pushes = [i for i in seq if i["op"] == 8]
            values = [i["raw_operands"][0] for i in pushes[:2]]
            expected = 6 if site.get("helper_role") == "bg_numeric" else (
                3 if site.get("helper_role") == "bg_variant_numeric" else None)
            site_rows.append({
                "module": site["module"], "call_codeoffset": site["codeoffset"],
                "helper_role": site.get("helper_role"),
                "numeric_id": site.get("numeric_id"), "variant": site.get("variant"),
                "push_values": values, "push_count": len(pushes),
                "args_immediate": (expected is not None and len(pushes) == expected
                                   and len(values) == 2
                                   and values[0] == site.get("numeric_id")
                                   and values[1] == site.get("variant")),
            })
        requests.append({"request": row["request"],
                         "all_args_immediate": all(s["args_immediate"] for s in site_rows),
                         "sites": site_rows})
    summary = {"requests": len(requests),
               "sites": sum(len(r["sites"]) for r in requests),
               "all_args_immediate": sum(1 for r in requests if r["all_args_immediate"]),
               "not_immediate": [r["request"] for r in requests if not r["all_args_immediate"]]}
    return {"summary": summary, "requests": requests}


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def change_fingerprint(readiness_path: Path, h149: Path, source_map: Path,
                       refs: Path) -> dict:
    """Cheap input fingerprint for --changed; no 108 MB source-map rehash."""
    sm = source_map.stat()
    return {
        "cli": {"path": str(Path(__file__).resolve()),
                "sha256": sha_file(Path(__file__).resolve())},
        "readiness": {"path": str(readiness_path), "sha256": sha_file(readiness_path)},
        "func_lib": {"path": str(FUNC_LIB), "sha256": FUNC_LIB_SHA},
        "source_map": {"path": str(source_map), "bytes": sm.st_size,
                       "mtime_ns": sm.st_mtime_ns},
        "resource_refs": {"path": str(refs), "sha256": sha_file(refs)},
        "h149_delta": {"path": str(h149 / "resource-binding-delta.json"),
                       "sha256": sha_file(h149 / "resource-binding-delta.json")},
    }


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="OT 47 remaining image identity closure (thread 154)")
    parser.add_argument("--out", default=str(H_DEFAULT),
                        help="output directory (default thread 154 H root)")
    parser.add_argument("--readiness", default=str(READINESS),
                        help="canonical 139 current-readiness.json")
    parser.add_argument("--source-map", default=str(MAPS / "source_map.jsonl"))
    parser.add_argument("--refs", default=str(MAPS / "resource_refs.json"))
    parser.add_argument("--h149", default=str(H149))
    parser.add_argument("--check", action="store_true",
                        help="recompute and compare with the existing binding-delta.json")
    parser.add_argument("--changed", action="store_true",
                        help="skip when source_manifest.json matches all inputs")
    parser.add_argument("--json", action="store_true", help="print summary JSON")
    args = parser.parse_args(argv)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    readiness = read_json(Path(args.readiness))
    h149 = Path(args.h149)
    h149_delta = read_json(h149 / "resource-binding-delta.json")
    h149_sha = read_json(h149 / "source-sha.json")
    modules = scene_modules(readiness)
    if len(modules) != 388:
        raise SystemExit("expected 388 scenes, got %d" % len(modules))

    fingerprint = change_fingerprint(Path(args.readiness), h149,
                                     Path(args.source_map), Path(args.refs))
    if args.changed:
        manifest_path = out / "source_manifest.json"
        if manifest_path.is_file():
            old = read_json(manifest_path)
            if old.get("change_fingerprint") == fingerprint and (out / "binding-delta.json").is_file():
                print("unchanged: inputs match %s" % manifest_path)
                return 0

    formatter = build_formatter_map()
    scan_rows, scan_summary = scan_closure(modules, Path(args.source_map), Path(args.refs))
    if scan_summary["errors"]:
        raise SystemExit("scene scan errors: %r" % scan_summary["errors"][:3])
    gap_names = {r["request"].upper() for r in h149_delta["images"]
                 if r["status"] in ("format_candidate", "missing_archive", "dynamic")}
    gap_rows = [r for r in scan_rows if r["request"].upper() in gap_names]
    if len(gap_rows) != 47:
        raise SystemExit("expected 47 gap rows, got %d" % len(gap_rows))

    resolved = resolve_rows(scan_rows, gap_rows, formatter, h149_delta)
    delta = build_binding_delta(scan_rows, scan_summary, resolved, formatter, h149_sha)
    arg_check = verify_args(gap_rows)
    capability = build_capability(delta)
    readiness_out = build_readiness(readiness, delta, resolved)
    check = build_self_check(delta, scan_summary, formatter, resolved, arg_check)

    if args.check:
        if not check["passed"]:
            print("CHECK FAIL: self-check failed: %r"
                  % [c["name"] for c in check["checks"] if not c["passed"]])
            return 1
        existing = out / "binding-delta.json"
        if not existing.is_file():
            print("CHECK FAIL: missing %s" % existing)
            return 1
        old = read_json(existing)
        keys = ("denominators", "summary", "exact_resolutions", "unknowns",
                "sibling_corrections")
        same = all(old.get(k) == delta.get(k) for k in keys)
        print("CHECK %s" % ("PASS" if same else "FAIL"))
        if not same:
            for k in keys:
                if old.get(k) != delta.get(k):
                    print("  differs:", k)
        return 0 if same else 1

    write_json(out / "binding-delta.json", delta)
    write_json(out / "capability-delta.json", capability)
    write_json(out / "current-readiness-154.json", readiness_out)
    write_json(out / "alias-map.json",
               {"schema": "apeiria.ot-resource-alias-map/1",
                "thread": "Apeiria thread 154", "generated_at": now(),
                "aliases": resolved["aliases"]})
    write_json(out / "materialization-plan-154.json", delta["materialization_plan"])
    write_json(out / "materialization-plan-siblings.json",
               delta["sibling_materialization_plan"])
    write_json(out / "materialization-plan-dynamic-domain.json",
               delta["dynamic_domain_materialization_plan"])
    write_json(out / "evidence" / "format-proofs.json",
               {"schema": "apeiria.ot-format-proofs/1",
                "thread": "Apeiria thread 154", "generated_at": now(),
                "proofs": resolved["proofs"]})
    write_json(out / "evidence" / "arg-verification.json",
               {"schema": "apeiria.ot-arg-verification/1",
                "thread": "Apeiria thread 154", "summary": arg_check["summary"],
                "requests": arg_check["requests"]})
    write_json(out / "self-check.json", check)

    # one-line TSV for review
    lines = ["original_request\tstatus_before\tclassification\tactual_request\tactual_hash\tarchive\tentry\twidth\theight\tmodule_count\taffected_scenes\treason"]
    for r in delta["exact_resolutions"]:
        lines.append("\t".join([r["original_request"], r["status_before"], r["classification"],
                                r["actual_request"], str(r["actual_hash"]), r["archive"],
                                r["entry"], str(r["width"]), str(r["height"]),
                                str(r["module_count"]), ";".join(r["affected_scenes"]),
                                r["reason"]]))
    for r in delta["unknowns"]:
        actual = (r.get("actual_request") or r.get("template") or "")
        domain = r.get("legal_domain") or {}
        lines.append("\t".join([r["original_request"], r["status_before"], r["classification"],
                                actual, "", domain.get("archive", ""), "", "", "",
                                str(r["module_count"]), ";".join(r["affected_scenes"]),
                                r["reason"]]))
    (out / "47-rows.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")

    source_manifest = {
        "schema": SCHEMA_MANIFEST, "thread": "Apeiria thread 154", "generated_at": now(),
        "change_fingerprint": fingerprint,
        "inputs": {
            "readiness": {"path": str(Path(args.readiness)),
                          "sha256": sha_file(Path(args.readiness)),
                          "bytes": Path(args.readiness).stat().st_size},
            "func_lib_sobject": {"path": str(FUNC_LIB), "sha256": FUNC_LIB_SHA,
                                 "bytes": FUNC_LIB.stat().st_size},
            "source_ir": {"path": str(SEM / "source_ir.py"),
                          "sha256": sha_file(SEM / "source_ir.py")},
            "resource_lookahead": {"path": str(TOOLS / "ot_ota_readiness" / "resource_lookahead.py"),
                                   "sha256": sha_file(TOOLS / "ot_ota_readiness" / "resource_lookahead.py")},
            "ot_cached_resource_binding": {
                "path": str(TOOLS / "ot_cached_resource_binding.py"),
                "sha256": h149_sha["tools"]["ot_cached_resource_binding.py"]["sha256"]},
            "PIC_LPK": {"path": str(PIC_LPK),
                        "sha256": h149_sha["archives"]["PIC.LPK"]["sha256"],
                        "bytes": h149_sha["archives"]["PIC.LPK"]["bytes"]},
            "source_map": {"path": args.source_map, "bytes": Path(args.source_map).stat().st_size,
                           "note": "frozen map; not rehashed (108 MB)"},
            "resource_refs": {"path": args.refs, "sha256": sha_file(Path(args.refs))},
            "H149_resource_binding_delta": {
                "path": str(h149 / "resource-binding-delta.json"),
                "sha256": h149_sha["data"]["resource-binding-delta.json"]["sha256"]},
        },
        "outputs": {},
    }
    for name in ("binding-delta.json", "capability-delta.json", "current-readiness-154.json",
                 "alias-map.json", "materialization-plan-154.json",
                 "materialization-plan-siblings.json", "materialization-plan-dynamic-domain.json",
                 "47-rows.tsv", "self-check.json",
                 "evidence/format-proofs.json", "evidence/arg-verification.json"):
        p = out / name
        if p.is_file():
            source_manifest["outputs"][name] = {"sha256": sha_file(p), "bytes": p.stat().st_size}
    write_json(out / "source_manifest.json", source_manifest)

    freeze = {
        "schema": SCHEMA_FREEZE, "thread": "Apeiria thread 154", "frozen_at": now(),
        "scope": "identity closure only; no shared TJS, no 149 tools, no assets, no game run",
        "inputs": source_manifest["inputs"],
        "outputs": source_manifest["outputs"],
        "counts": delta["summary"],
        "apply": False,
        "not_claimed": delta["not_claimed"],
    }
    write_json(out / "freeze.json", freeze)

    indexdelta = {
        "schema": "galgame-index-delta/1", "thread": "Apeiria thread 154",
        "issue": "ISSUE-20261011-02", "index": "Galgame.md", "status": "no_change",
        "reason": "thread 154 is an OT identity-closure module; Galgame.md is outside this dispatch's write scope",
        "related_record": "2026-11-03_对于OT剩余资源身份全批闭包154的修改-02.md",
    }
    write_json(out / "indexdelta.json", indexdelta)

    record_path = (ROOT / "工程记录"
                   / "2026-11-03_对于OT剩余资源身份全批闭包154的修改-02.md")
    handoff_path = out / "handoff-to-153.md"
    extra_artifacts = {}
    if record_path.is_file():
        extra_artifacts["engineering_record"] = {
            "path": str(record_path), "sha256": sha_file(record_path),
            "bytes": record_path.stat().st_size}
    if handoff_path.is_file():
        extra_artifacts["handoff_to_153"] = {
            "path": str(handoff_path), "sha256": sha_file(handoff_path),
            "bytes": handoff_path.stat().st_size}
    receipt = {
        "schema": SCHEMA_RECEIPT, "thread": "Apeiria thread 154",
        "issue": "ISSUE-20261011-02", "generated_at": now(),
        "status": "delivered_identity_delta" if check["passed"] else "self_check_failed",
        "scope": delta["scope"],
        "counts": delta["summary"],
        "denominators": delta["denominators"],
        "layers": capability["layers"],
        "verification": {"self_check_passed": check["passed"],
                         "checks": len(check["checks"]),
                         "failed": [c["name"] for c in check["checks"] if not c["passed"]]},
        "git": {"action": "none", "note": "read-only; no stage/commit/merge"},
        "artifacts": sorted(source_manifest["outputs"]),
        "extra_artifacts": extra_artifacts,
        "not_claimed": delta["not_claimed"],
    }
    write_json(out / "receipt.json", receipt)

    if args.json:
        print(json.dumps({"summary": delta["summary"],
                          "self_check": check["passed"],
                          "out": str(out)}, ensure_ascii=False, indent=2))
    else:
        print("out=%s self_check=%s" % (out, "PASS" if check["passed"] else "FAIL"))
        print(json.dumps(delta["summary"], ensure_ascii=False, indent=1))
    return 0 if check["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
