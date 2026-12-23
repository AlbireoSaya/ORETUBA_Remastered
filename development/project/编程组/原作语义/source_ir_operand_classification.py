"""Derived OT operand classification for the frozen Lucifen source IR.

This module is additive.  It consumes the existing ``lucifen-source-ir/1``
instruction rows and never re-decodes, re-relocates or rewrites the raw layer.
The raw word, code/file offset, relocation hits, module hash and instruction
identity are copied into every output row.

Background
----------
``source_ir.decode()`` classifies an operand from the six load-time relocation
tables.  It reports ``unresolved_dynamic_or_unclassified`` when an operand that
the opcode expects to be a reference has no matching relocation.  The OT
scripts also write module-buffer operand words at runtime (the compiler uses
this for branch conditions and destination slots), so the load-time view alone
cannot separate:

  * operand words that are written by a statically evaluable store;
  * operand words written by a store whose value is genuinely dynamic;
  * operand words in blocks that no statically decidable branch can reach;
  * the documented null jump-table entries;
  * the named-symbol relocation space.

The classifier below models direct stores into module-buffer words inside a
basic block, propagates only constants that are not tainted by another store,
folds a JZ only when its condition word has such a constant, and recomputes
reachability from the same roots as ``source_ir.link()`` (offset 0 for
non-library modules, CALL targets for ``func_lib.sob``).  Everything else stays
dynamic.  No target value is guessed.

Classification names
--------------------
``constant_local_store``          written by a provably constant local store
``resolved_module_buffer_pointer`` written by a local chain whose root is a
                                  table-3/4 relocation (module-buffer offset;
                                  not an absolute runtime address)
``dynamic_local_store``           written by a local store with a dynamic root
``statically_unreachable``        instruction not on the constant-pruned CFG
``null_jump_table_entry``         documented null op-7 table slot
``named_symbol_relocation``       table-2 named-symbol relocation (R spec excludes it)
``unresolved_no_local_store``     no direct local store found

Resolution buckets
-------------------
``resolved_static``     constant_local_store + resolved_module_buffer_pointer
                        + statically_unreachable
``remaining_dynamic``   dynamic_local_store + unresolved_no_local_store
``unchanged_known``     null_jump_table_entry
``unsupported``         named_symbol_relocation
"""
from __future__ import annotations

from collections import Counter, defaultdict

SCHEMA = "lucifen-source-ir-operand-class/1"
VERSION = 1

# Operand index written through the operand value (direct module-buffer store).
# Double-indirect stores (0x1A/0x1B/0x21) and stack-slot stores (0x22/0x24/0x25)
# are deliberately absent: they do not write the operand word itself.
DIRECT_DEST = {
    0x03: 0, 0x05: 2, 0x0A: 0,
    0x0D: 2, 0x0E: 2, 0x0F: 2, 0x10: 2, 0x11: 2, 0x12: 2, 0x13: 2,
    0x14: 2, 0x15: 2, 0x18: 2, 0x19: 2,
    0x16: 1, 0x17: 1,
    0x1F: 1, 0x20: 1, 0x23: 1, 0x26: 1, 0x27: 1, 0x28: 1,
    0x29: 2, 0x2A: 2, 0x2B: 2, 0x2C: 2, 0x2D: 2, 0x2E: 2,
}

# Store values that are always runtime memory/stack/native values.
DYNAMIC_STORE_OPS = {
    0x03, 0x05, 0x0A, 0x1A, 0x1B, 0x20, 0x21, 0x23, 0x24, 0x26, 0x27, 0x28,
}

ARITH_OPS = {
    0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x18, 0x19,
    0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E,
}

FOLD_OPS = {0x16, 0x17, 0x1F} | ARITH_OPS

SOURCE_INDICES = {
    0x16: (0,), 0x17: (0,), 0x1F: (0,),
    **{op: (0, 1) for op in ARITH_OPS},
}

MEMORY_ROOT = {
    0x03: "retval",
    0x05: "native_return",
    0x0A: "stack_pop",
    0x1A: "memory_update",
    0x1B: "memory_update",
    0x20: "memory_read",
    0x21: "memory_read",
    0x23: "stack_read",
    0x24: "memory_read",
    0x26: "memory_read",
    0x27: "memory_read",
    0x28: "stack_address",
}

MASK = 0xFFFFFFFF


def _tables(operand):
    return [r.get("table") for r in operand.get("relocations") or []]


def _is_immediate(operand):
    return (not operand.get("relocations")
            and operand.get("expected_class") in ("I", "V"))


def _sym_operand(operand, cmap, all_stores):
    """Symbolic value of an operand word.

    Returns one of:
      ("const", v)                 known 32-bit constant
      ("module_buffer", off)       module_base + off (table-4 relocation)
      ("func_lib_buffer", off)     func_lib_base + off (table-3 relocation)
      None                         dynamic / not statically known
    """
    relocations = operand.get("relocations") or []
    if relocations:
        if len(relocations) == 1 and relocations[0].get("table") in (3, 4):
            value = relocations[0].get("value")
            if isinstance(value, int):
                space = "module_buffer" if relocations[0]["table"] == 4 else "func_lib_buffer"
                return (space, value)
        return None
    site = operand.get("codeoffset")
    if site in cmap:
        return cmap[site]
    if site in all_stores:
        return None
    if _is_immediate(operand):
        return ("const", int(operand.get("raw", 0)) & MASK)
    return None


def _fold(op, a, b):
    """32-bit fold of two non-negative immediates.  Returns None if unsafe."""
    if a >= 0x80000000 or b >= 0x80000000:
        return None
    if op == 0x0D:
        return (a + b) & MASK
    if op == 0x0E:
        return (a - b) & MASK
    if op == 0x0F:
        return (a * b) & MASK
    if op == 0x10:
        return None if b == 0 else (a // b) & MASK
    if op in (0x11, 0x12):
        return None if b == 0 else (a % b) & MASK
    if op == 0x13:
        return a & b
    if op == 0x14:
        return a | b
    if op == 0x15:
        return a ^ b
    if op == 0x18:
        return (a >> b) & MASK
    if op == 0x19:
        return (a << b) & MASK
    if op == 0x29:
        return 1 if a < b else 0
    if op == 0x2A:
        return 1 if a <= b else 0
    if op == 0x2B:
        return 1 if a > b else 0
    if op == 0x2C:
        return 1 if a >= b else 0
    if op == 0x2D:
        return 1 if a == b else 0
    if op == 0x2E:
        return 1 if a != b else 0
    return None


def _sym_store(item, cmap, all_stores):
    """Symbolic value written by a direct store, plus a reason string."""
    if item.get("codeoffset") in all_stores:
        return None, "opcode_word_address_taken"
    op = item["op"]
    ops = item.get("operands") or []
    if op in DYNAMIC_STORE_OPS:
        return None, "memory_or_stack_source"
    if op in (0x16, 0x17):
        value = _sym_operand(ops[0], cmap, all_stores)
        if value is None:
            return None, "dynamic_operand0"
        if value[0] == "const":
            return (("const", (~value[1]) & MASK) if op == 0x16
                    else ("const", 1 if value[1] == 0 else 0)), "folded_immediates"
        if op == 0x17:
            return ("const", 0), "pointer_nonzero"
        return None, "non_foldable"
    if op == 0x1F:
        value = _sym_operand(ops[0], cmap, all_stores)
        return value, "copy" if value is not None else "dynamic_operand0"
    if op in ARITH_OPS:
        left = _sym_operand(ops[0], cmap, all_stores)
        right = _sym_operand(ops[1], cmap, all_stores)
        if left is None:
            return None, "dynamic_operand0"
        if right is None:
            return None, "dynamic_operand1"
        if op == 0x0D:
            if left[0] == "const" and right[0] == "const":
                return ("const", (left[1] + right[1]) & MASK), "folded_immediates"
            if left[0] in ("module_buffer", "func_lib_buffer") and right[0] == "const":
                return (left[0], left[1] + right[1]), "pointer_plus_const"
            if right[0] in ("module_buffer", "func_lib_buffer") and left[0] == "const":
                return (right[0], right[1] + left[1]), "pointer_plus_const"
            return None, "non_foldable"
        if op == 0x0E:
            if left[0] == "const" and right[0] == "const":
                return ("const", (left[1] - right[1]) & MASK), "folded_immediates"
            if left[0] in ("module_buffer", "func_lib_buffer") and right[0] == "const":
                return (left[0], left[1] - right[1]), "pointer_minus_const"
            return None, "non_foldable"
        if left[0] == "const" and right[0] == "const":
            folded = _fold(op, left[1], right[1])
            return (("const", folded), "folded_immediates") if folded is not None else (None, "non_foldable")
        return None, "non_foldable"
    return None, "op_not_direct_store"


def _trace_root(site, last_store, all_stores, depth=0):
    """Follow the local store chain to its runtime root.

    The result is evidence for why the value is dynamic, not an inferred
    value.  Cycles and long chains are cut off explicitly.
    """
    if depth > 16:
        return {"kind": "chain_depth_limit", "site": site}
    store = last_store.get(site)
    if not store:
        return {"kind": "cross_block_store" if site in all_stores else "no_store",
                "site": site}
    op = store.get("op")
    root = MEMORY_ROOT.get(op)
    if root:
        return {"kind": root, "store_site": store.get("codeoffset"), "site": site}
    for source in store.get("sources") or []:
        if source.get("tables"):
            return {"kind": "relocated_operand", "tables": source["tables"],
                    "values": source.get("values"),
                    "source_site": source.get("codeoffset"),
                    "store_site": store.get("codeoffset")}
        src_site = source.get("codeoffset")
        if src_site in last_store and last_store[src_site].get("value") is None:
            return _trace_root(src_site, last_store, all_stores, depth + 1)
        if src_site in all_stores and src_site not in last_store:
            return {"kind": "cross_block_store", "source_site": src_site,
                    "store_site": store.get("codeoffset")}
    return {"kind": "unknown_chain", "store_site": store.get("codeoffset"), "site": site}


def _pointer_origin(site, last_store, depth=0):
    """Find the first table-3/4 relocation that supplies a pointer chain."""
    if depth > 16:
        return None
    store = last_store.get(site)
    if not store:
        return None
    for source in store.get("sources") or []:
        tables = source.get("tables") or []
        if len(tables) == 1 and tables[0] in (3, 4):
            return {
                "codeoffset": source.get("codeoffset"),
                "table": tables[0],
                "value": (source.get("values") or [None])[0],
            }
        src_site = source.get("codeoffset")
        if src_site in last_store:
            found = _pointer_origin(src_site, last_store, depth + 1)
            if found:
                return found
    return None


def _public_store(store, root=None):
    if not store:
        return None
    out = {key: value for key, value in store.items() if key != "sources"}
    if root is not None:
        out["root"] = root
    return out


def _block_of(item):
    block = item.get("block_id")
    if block:
        return block
    return f'{item.get("module", "?")}:block@{int(item.get("codeoffset", 0)):08X}'


def classify_module(module, items, call_roots=(), role="unknown", module_data_bytes=None):
    """Classify every unresolved operand of one decoded source_ir module.

    ``items`` are source_ir instruction dicts for one module in code order.
    ``call_roots`` are code offsets in this module that are CALL targets (used
    as reachability roots, matching ``source_ir.link()``).  The return value is
    JSON-serialisable and contains per-operand rows plus proof counters.
    """
    items = sorted(items, key=lambda r: int(r["codeoffset"]))
    if not items:
        return {"module": module, "role": role, "module_sha256": None,
                "instruction_count": 0, "operands": [], "stats": {},
                "folded_jz": [], "reachable_instruction_count": 0,
                "unreachable_instruction_count": 0, "roots": []}

    by = {int(r["codeoffset"]): r for r in items}
    code_end = max(int(r.get("end_codeoffset", 0)) for r in items)

    all_stores = set()
    all_values = set()
    for item in items:
        for operand in item.get("operands") or []:
            for rel in operand.get("relocations") or []:
                if rel.get("table") in (3, 4) and isinstance(rel.get("value"), int):
                    all_values.add(rel["value"])
        oi = DIRECT_DEST.get(item["op"])
        if oi is not None and oi < len(item.get("operands") or []):
            for rel in item["operands"][oi].get("relocations") or []:
                if rel.get("table") in (3, 4) and isinstance(rel.get("value"), int):
                    all_stores.add(rel["value"])

    # Local store propagation and JZ folding, one basic block at a time.
    block_maps = defaultdict(dict)
    last_store = {}
    snapshots = {}
    folded_jz = {}
    total_jz = 0
    for item in items:
        co = int(item["codeoffset"])
        block = _block_of(item)
        cmap = block_maps[block]
        snapshots[co] = dict(cmap)

        if item["op"] == 0x1E and len(item.get("operands") or []) >= 2:
            total_jz += 1
            condition = item["operands"][0]
            symbolic = _sym_operand(condition, cmap, all_stores)
            if symbolic is None:
                folded_jz[co] = None
            elif symbolic[0] == "const":
                value = symbolic[1]
                folded_jz[co] = {
                    "codeoffset": co,
                    "condition_site": condition.get("codeoffset"),
                    "condition_value": value,
                    "chosen": "target" if value == 0 else "fallthrough",
                    "condition_source": "local_constant",
                    "store": _public_store(last_store.get(condition.get("codeoffset")),
                                           {"kind": "local_constant"}),
                }
            elif symbolic[0] in ("module_buffer", "func_lib_buffer"):
                folded_jz[co] = {
                    "codeoffset": co,
                    "condition_site": condition.get("codeoffset"),
                    "condition_value": 1,
                    "condition_source": "pointer_nonzero",
                    "chosen": "fallthrough",
                    "store": _public_store(last_store.get(condition.get("codeoffset")),
                                           {"kind": symbolic[0], "offset": symbolic[1]}),
                }
            else:
                folded_jz[co] = None

        oi = DIRECT_DEST.get(item["op"])
        if oi is not None and oi < len(item.get("operands") or []):
            dest = item["operands"][oi]
            for rel in dest.get("relocations") or []:
                if rel.get("table") not in (3, 4):
                    continue
                site = rel.get("value")
                if not isinstance(site, int):
                    continue
                symbolic, reason = _sym_store(item, cmap, all_stores)
                cmap[site] = symbolic
                sources = []
                for index in SOURCE_INDICES.get(item["op"], ()):
                    if index < len(item.get("operands") or []):
                        source = item["operands"][index]
                        sources.append({
                            "codeoffset": source.get("codeoffset"),
                            "tables": _tables(source),
                            "values": [r.get("value") for r in source.get("relocations") or []],
                            "raw": source.get("raw"),
                        })
                if symbolic is None:
                    kind, value = "dynamic", None
                elif symbolic[0] == "const":
                    kind, value = "constant", symbolic[1]
                else:
                    kind, value = symbolic[0] + "_pointer", symbolic[1]
                last_store[site] = {
                    "codeoffset": co,
                    "op": item["op"],
                    "value": value,
                    "value_kind": kind,
                    "reason": reason,
                    "sources": sources,
                }

    # CFG with only constant-folded JZ edges.
    succ = {}
    for item in items:
        co = int(item["codeoffset"])
        op = item["op"]
        if op in (0x00, 0x01, 0x02):
            succ[co] = []
        elif op in (0x06, 0x07):
            succ[co] = [t["codeoffset"] for t in item.get("control_targets") or []
                        if t.get("module") == module]
        elif op == 0x1E:
            targets = [t["codeoffset"] for t in item.get("control_targets") or []
                       if t.get("module") == module]
            fold = folded_jz.get(co)
            if fold is None:
                fallthrough = [int(item["end_codeoffset"])] if int(item["end_codeoffset"]) < code_end else []
                succ[co] = targets + fallthrough
            elif fold["chosen"] == "target":
                succ[co] = targets
            else:
                succ[co] = [int(item["end_codeoffset"])] if int(item["end_codeoffset"]) < code_end else []
        else:
            succ[co] = [int(item["end_codeoffset"])] if int(item["end_codeoffset"]) < code_end else []

    roots = {int(x) for x in call_roots}
    if module != "func_lib.sob":
        roots.add(0)
    reach = set()
    stack = [r for r in roots if r in by]
    while stack:
        u = stack.pop()
        if u in reach:
            continue
        reach.add(u)
        for v in succ.get(u, []):
            if v not in reach and v in by:
                stack.append(v)

    rows = []
    stats = Counter()
    for item in items:
        co = int(item["codeoffset"])
        reachable = co in reach
        for operand_index, operand in enumerate(item.get("operands") or []):
            status = operand.get("class_status")
            if status in (None, "spec_matches"):
                continue
            site = operand.get("codeoffset")
            row = {
                "schema": SCHEMA,
                "module": module,
                "module_sha256": item.get("module_sha256"),
                "role": role,
                "scene_id": module[:-4] if module.endswith(".sob") else module,
                "op": item["op"],
                "operand_index": operand_index,
                "expected_class": operand.get("expected_class"),
                "class_status": status,
                "codeoffset": co,
                "operand_codeoffset": site,
                "fileoffset": operand.get("fileoffset"),
                "operand_fileoffset": operand.get("fileoffset"),
                "raw": operand.get("raw"),
                "relocations": operand.get("relocations") or [],
                "block_id": item.get("block_id"),
                "procedures": item.get("procedures") or [],
                "ir_reachability": item.get("reachability_bucket"),
            }

            if not reachable:
                row.update({
                    "classification": "statically_unreachable",
                    "resolution": "resolved_static",
                    "value": None,
                    "store": _public_store(last_store.get(site), {"kind": "not_executed"}),
                    "reachability": {
                        "basis": "constant_branch_pruned_cfg",
                        "ir_bucket": item.get("reachability_bucket"),
                    },
                    "evidence": {
                        "module_folded_jz": len([v for v in folded_jz.values() if v]),
                        "module_total_jz": total_jz,
                    },
                })
            elif item["op"] == 7 and status == "unresolved_null_table_entry":
                row.update({
                    "classification": "null_jump_table_entry",
                    "resolution": "unchanged_known",
                    "value": None,
                    "store": None,
                    "reachability": {"basis": "constant_branch_pruned_cfg"},
                    "evidence": {
                        "status": status,
                        "note": "documented null op-7 table slot; VM writes PC directly, no base addition and no zero guard",
                    },
                })
            elif any(rel.get("table") == 2 for rel in operand.get("relocations") or []):
                symbol_values = [rel.get("value") for rel in operand.get("relocations") or []
                                 if rel.get("table") == 2]
                row.update({
                    "classification": "named_symbol_relocation",
                    "resolution": "unsupported",
                    "value": None,
                    "store": None,
                    "reachability": {"basis": "constant_branch_pruned_cfg"},
                    "evidence": {
                        "space": "named_symbol_record",
                        "symbol_index": symbol_values[0] if len(symbol_values) == 1 else symbol_values,
                        "loader": "0x424E6C -> [mgr+0x48][value].f0",
                        "note": "R-class spec allows tables 0/3/4; table 2 is the named-symbol space",
                    },
                })
            else:
                snap = snapshots.get(co, {})
                store = last_store.get(site)
                symbolic = snap.get(site) if site in snap else None
                if symbolic is not None and symbolic[0] == "const":
                    row.update({
                        "classification": "constant_local_store",
                        "resolution": "resolved_static",
                        "value": symbolic[1],
                        "value_kind": "constant",
                        "reference_status": "constant_nonpointer",
                        "store": _public_store(store, {"kind": "constant", "value": symbolic[1]}),
                        "reachability": {"basis": "constant_branch_pruned_cfg"},
                        "evidence": {"value_source": "local_store"},
                    })
                elif symbolic is not None and symbolic[0] in ("module_buffer", "func_lib_buffer"):
                    row.update({
                        "classification": "resolved_module_buffer_pointer",
                        "resolution": "resolved_static",
                        "value": symbolic[1],
                        "value_kind": symbolic[0] + "_offset",
                        "pointer_space": symbolic[0],
                        "buffer_offset": symbolic[1],
                        "in_buffer_range": (module_data_bytes is None
                                            or 0 <= symbolic[1] < module_data_bytes),
                        "reference_status": "module_buffer_pointer",
                        "store": _public_store(store, {
                            "kind": "pointer_chain",
                            "space": symbolic[0],
                            "offset": symbolic[1],
                            "origin": _pointer_origin(site, last_store),
                        }),
                        "reachability": {"basis": "constant_branch_pruned_cfg"},
                        "evidence": {"value_source": "local_store_pointer"},
                    })
                elif site in snap:
                    row.update({
                        "classification": "dynamic_local_store",
                        "resolution": "remaining_dynamic",
                        "value": None,
                        "store": _public_store(store, _trace_root(site, last_store, all_stores)),
                        "reachability": {"basis": "constant_branch_pruned_cfg"},
                        "evidence": {"value_source": "local_store_dynamic"},
                    })
                else:
                    row.update({
                        "classification": "unresolved_no_local_store",
                        "resolution": "remaining_dynamic",
                        "value": None,
                        "store": _public_store(store, {"kind": "no_local_store"}),
                        "reachability": {"basis": "constant_branch_pruned_cfg"},
                        "evidence": {"value_source": "no_local_store"},
                    })

            stats["operands_total"] += 1
            stats[f"classification:{row['classification']}"] += 1
            stats[f"resolution:{row['resolution']}"] += 1
            stats[f"op:{item['op']}:pos:{operand_index}"] += 1
            rows.append(row)

    folded_rows = [v for v in folded_jz.values() if v]
    return {
        "module": module,
        "role": role,
        "module_sha256": items[0].get("module_sha256"),
        "instruction_count": len(items),
        "operands": rows,
        "stats": dict(stats),
        "folded_jz": sorted(folded_rows, key=lambda r: r["codeoffset"]),
        "total_jz": total_jz,
        "folded_jz_count": len(folded_rows),
        "dynamic_jz_count": total_jz - len(folded_rows),
        "reachable_instruction_count": len(reach),
        "unreachable_instruction_count": len(items) - len(reach),
        "roots": sorted(roots),
        "store_sites": len(all_stores),
        "address_taken_sites": len(all_values),
    }
