"""Strict, evidence-only Lucifen source IR. No runtime or performance inference."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct
import sys

SCHEMA = "lucifen-source-ir/1"
ROOT = Path(__file__).resolve().parents[4]
WIDTHS = [1,1,2,2,2,4,2,None,2,2,2,2,2,4,4,4,4,4,4,4,4,4,3,3,4,4,2,2,2,2,3,3,3,3,3,3,3,3,3,3,3,4,4,4,4,4,4]
SPACES = ["user_variable_record", "native_vector", "named_symbol_record", "func_lib_buffer", "module_buffer", "unsupported_table5"]
SPEC = {2:"I",3:"R",4:"C",5:"HIR",6:"C",8:"V",9:"R",10:"R",11:"I",12:"I",
        **{i:"IIR" for i in range(13,22)},22:"IR",23:"IR",24:"IIR",25:"IIR",
        26:"R",27:"R",28:"I",29:"I",30:"IC",31:"VR",32:"RR",33:"VR",34:"VI",
        35:"IR",36:"RI",37:"II",38:"IR",39:"RR",40:"IR",**{i:"IIR" for i in range(41,47)}}
EVIDENCE = {"container":"decode_sob0.py:670-704", "widths":"xops.py:29-69; 执行模型.md §4.4",
            "control_flow":"xvseg.py:11-28,239+", "relocation":"执行模型.md §2", "registration":"xreg.py enum_registry; 本次 EXE 字节匹配"}


class InvalidSource(ValueError):
    pass


class NonContainer(InvalidSource):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2)+"\n", encoding="utf-8")


def workspace_path(path):
    p = Path(path).resolve()
    if not p.is_relative_to(ROOT):
        raise InvalidSource("output outside fixed workspace")
    return p


def parse_container(data, name="fixture.sob"):
    """Six relocation tables store replacement values, NOT disk-word equality."""
    def u32(off, limit=None):
        if off < 0 or off+4 > (len(data) if limit is None else limit):
            raise InvalidSource(f"{name}: truncated u32 at {off}")
        return struct.unpack_from("<I", data, off)[0]
    magic = data[:4]
    if magic == b"SOB1":
        raise NonContainer(f"{name}: SOB1 variable declarations, not a code container")
    if magic not in (b"SOB0", b"SOB2"):
        raise InvalidSource(f"{name}: unsupported magic {magic!r}")
    table_end = 8+u32(4)
    if table_end+8 > len(data):
        raise InvalidSource(f"{name}: table boundary outside file")
    cursor, maps = 8, []
    for ti in range(6):
        count = u32(cursor, table_end); cursor += 4
        if count > (table_end-cursor)//8:
            raise InvalidSource(f"{name}: truncated table {ti}")
        table = {}
        for _ in range(count):
            key, value = u32(cursor, table_end), u32(cursor+4, table_end); cursor += 8
            if key in table:
                raise InvalidSource(f"{name}: duplicate relocation site {key} in table {ti}")
            table[key] = value
        maps.append(table)
    if cursor != table_end:
        raise InvalidSource(f"{name}: six-table length mismatch")
    ss, se = u32(table_end), u32(table_end+4)
    header = table_end+8
    if ss % 4 or ss > se or header+se != len(data):
        raise InvalidSource(f"{name}: invalid code/data/file boundaries")
    if maps[5]:
        raise InvalidSource(f"{name}: nonempty table5 (loader rejects)")
    used = set()
    for ti, table in enumerate(maps):
        for key in table:
            if (key < ss and key % 4) or key+4 > se or key in used:
                raise InvalidSource(f"{name}: unaligned/outside/ambiguous relocation key {key}")
            used.add(key)
    return {"name":name, "magic":magic.decode(), "hash":sha(data), "bytes":len(data),
            "header":header, "ss":ss, "se":se, "maps":maps,
            "cells":list(struct.unpack_from(f"<{ss//4}I",data,header)), "data":data}


def decode(module):
    cells, limit, items = module["cells"], module["ss"]//4, []
    i = 0
    while i < limit:
        op = cells[i]
        if op >= len(WIDTHS):
            raise InvalidSource(f'{module["name"]}: unknown opcode 0x{op:X} at {i*4}')
        if op == 7:
            j = i+2
            if j >= limit:
                raise InvalidSource(f'{module["name"]}: truncated jump table at {i*4}')
            while j < limit and cells[j] != 0xFFFFFFFF:
                j += 1
            if j == limit:
                raise InvalidSource(f'{module["name"]}: jump table missing sentinel at {i*4}')
            end = j+1
        else:
            end = i+WIDTHS[op]
            if end > limit:
                raise InvalidSource(f'{module["name"]}: truncated opcode {op} at {i*4}')
        operands = []
        for wi in range(i+1,end):
            hits = [{"table":ti,"space":SPACES[ti],"value":m[wi*4]} for ti,m in enumerate(module["maps"]) if wi*4 in m]
            operands.append({"codeoffset":wi*4,"fileoffset":module["header"]+wi*4,"raw":cells[wi],"relocations":hits})
        if any(i*4 in m for m in module["maps"]):
            raise InvalidSource(f'{module["name"]}: opcode is relocation site {i*4}')
        kinds = SPEC.get(op, "") if op != 7 else "I"+"C"*(len(operands)-2)+"I"
        for oi,(operand, kind) in enumerate(zip(operands,kinds)):
            tables = [h["table"] for h in operand["relocations"]]
            allowed = {"I":set(),"R":{0,3,4},"C":{3,4},"H":{1},"V":set(range(5))}[kind]
            matches = (not tables or set(tables)<=allowed) and (kind not in "RCH" or bool(tables))
            operand["expected_class"]=kind
            operand["class_status"]="spec_matches" if matches else "unresolved_dynamic_or_unclassified"
            null_slot=op==7 and 1<=oi<len(operands)-1 and not tables and operand["raw"]==0
            if null_slot:
                operand["class_status"]="unresolved_null_table_entry"
                operand["evidence"]="OT EXE VA 0x433720/433722/433726: table entry directly assigned to PC; no zero guard or module base addition"
            if kind in "CH" and not matches and not null_slot:
                raise InvalidSource(f'{module["name"]}: wrong relocation map for op {op} operand at {operand["codeoffset"]}: {tables}, expected {kind}')
        items.append({"codeoffset":i*4,"fileoffset":module["header"]+i*4,"end_codeoffset":end*4,
                      "op":op,"raw_operands":[x["raw"] for x in operands],"operands":operands,
                      "decode_status":"decoded", "semantic_status":"vm_spec_only_performance_unresolved",
                      "evidence":EVIDENCE["widths"]})
        i = end
    module["items"] = items
    module["starts"] = {x["codeoffset"]:x for x in items}
    return items


def registration(exe):
    """Build-specific static CALL signatures; inferred vector order, not runtime proof."""
    data = Path(exe).read_bytes()
    def u32(o): return struct.unpack_from("<I",data,o)[0]
    try:
        pe = u32(0x3C)
        if data[:2] != b"MZ" or data[pe:pe+4] != b"PE\0\0" or struct.unpack_from("<H",data,pe+4)[0] != 0x14C:
            raise InvalidSource("expected PE32 x86 EXE")
        n, optsz = struct.unpack_from("<H",data,pe+6)[0], struct.unpack_from("<H",data,pe+20)[0]
        opt = pe+24
        if struct.unpack_from("<H",data,opt)[0] != 0x10B: raise InvalidSource("not PE32")
        base = u32(opt+28)
        sections = []
        for k in range(n):
            s=opt+optsz+k*40
            sections.append((data[s:s+8].rstrip(b"\0"),u32(s+12),u32(s+16),u32(s+20)))
        _,rva,size,raw = next(s for s in sections if s[0]==b".text")
        if raw+size>len(data): raise InvalidSource("truncated PE text")
    except (struct.error,StopIteration) as exc:
        raise InvalidSource("invalid PE layout") from exc
    text=data[raw:raw+size]; va0=base+rva
    rows=[]
    for off in range(len(text)-4):
        if text[off]!=0xE8: continue
        dest=va0+off+5+struct.unpack_from("<i",text,off+1)[0]
        if dest!=0x422730: continue
        for po in range(off-7,max(-1,off-65),-1):
            if text[po]==0x68 and text[po+5:po+7]==b"\x8B\xCE":
                handler=struct.unpack_from("<I",text,po+1)[0]
                if va0<=handler<va0+size:
                    rows.append({"call_va":va0+off,"push_va":va0+po,"handler_va":handler,"call_fileoffset":raw+off})
                    break
    child={0x422382:0x4221D0,0x42238E:0x4221B0,0x42239A:0x4221F0}
    indexed={r["call_va"]:r for r in rows}
    if base!=0x400000 or any(c not in indexed or indexed[c]["handler_va"]!=h for c,h in child.items()):
        raise InvalidSource("registration ordering evidence does not match supported ot build")
    # Verify parent calls child ctor before registrations. Do not merely prepend guessed handlers.
    co=0x4154F2-va0
    if co<0 or text[co]!=0xE8 or va0+co+5+struct.unpack_from("<i",text,co+1)[0]!=0x422200:
        raise InvalidSource("parent->child constructor order evidence absent")
    main=[r for r in rows if r["call_va"] not in child]
    if any(not 0x4154F2<r["call_va"]<0x422200 for r in main):
        raise InvalidSource("registration signature outside established constructors")
    ordered=[indexed[c] for c in sorted(child)]+sorted(main,key=lambda r:r["call_va"])
    vector=[dict(r,vec_index=i) for i,r in enumerate(ordered)]
    return {"exe_sha256":sha(data),"exe_bytes":len(data),"image_base":base,
            "evidence_level":"static_signature_and_constructor_order_not_runtime_vector",
            "registration_count":len(vector),"unique_handlers":len({r["handler_va"] for r in vector}),
            "main_constructor_count":len(main),"child_constructor_count":len(child),
            "deduplication":"registration callsite only; repeated handler registrations retained",
            "historical_801_delta":len(vector)-801,"legacy_prepend_duplicate_callsites":sorted(child),
            "parent_child_call_va":0x4154F2,"registration_target_va":0x422730,"vector":vector}


def link(modules, registry):
    vector=registry["vector"]
    roots=defaultdict(set)
    edges={}
    for name,m in modules.items():
        if name.lower()!="func_lib.sob" and m["items"]: roots[name].add(0)
        for item in m["items"]:
            op=item["op"]; operands=item["operands"]
            targets=[];unresolved=[]
            positions={4:[0],6:[0],30:[1]}.get(op, list(range(1,len(operands)-1)) if op==7 else [])
            for oi in positions:
                if operands[oi]["class_status"]=="unresolved_null_table_entry":
                    unresolved.append({"operand_index":oi,"codeoffset":operands[oi]["codeoffset"],
                                       "fileoffset":operands[oi]["fileoffset"],"raw":0,
                                       "status":"unresolved_null_table_entry","evidence":operands[oi]["evidence"]})
                    continue
                hit=operands[oi]["relocations"][0]
                target_module="func_lib.sob" if hit["table"]==3 else name
                target=hit["value"]
                if target_module not in modules or target not in modules[target_module]["starts"]:
                    raise InvalidSource(f'{name}:{item["codeoffset"]}: control target outside/alignment invalid: {target_module}:{target}')
                targets.append({"module":target_module,"codeoffset":target,"space":hit["space"],"operand_index":oi})
            item["control_targets"]=targets
            item["unresolved_control_slots"]=unresolved
            if op==4:
                item["call"]={"kind":"CALL","target":targets[0],"argument_status":"unresolved"}
                roots[targets[0]["module"]].add(targets[0]["codeoffset"])
            elif op==5:
                idx=operands[0]["relocations"][0]["value"]
                if idx>=len(vector): raise InvalidSource(f'{name}:{item["codeoffset"]}: native index {idx} beyond calibrated vector')
                item["call"]={"kind":"CALLNATIVE","native_index":idx,"handler_va":vector[idx]["handler_va"],
                              "registration_call_va":vector[idx]["call_va"],"evidence_level":registry["evidence_level"],
                              "argument_status":"unresolved","handler_semantic_status":"unresolved"}
            successors=[]
            if op in (6,7,30): successors=[(t["module"],t["codeoffset"]) for t in targets]
            if op not in (0,1,2,6,7) and item["end_codeoffset"]<m["ss"]:
                successors.append((name,item["end_codeoffset"]))
            edges[(name,item["codeoffset"])]=successors
            item["procedures"]=[]
    procedures=[]
    for name in sorted(roots):
        for start in sorted(roots[name]):
            pid=f"{name}@{start:08X}"
            seen=set(); stack=[(name,start)]
            while stack:
                node=stack.pop()
                if node in seen: continue
                seen.add(node); stack.extend(edges[node])
            for mn,pos in sorted(seen): modules[mn]["starts"][pos]["procedures"].append(pid)
            unknown_slots=sum(len(modules[mn]["starts"][pos]["unresolved_control_slots"]) for mn,pos in seen)
            procedures.append({"id":pid,"module":name,"codeoffset":start,"instruction_count":len(seen),
                               "unresolved_control_slots":unknown_slots,
                               "closure_status":"explicit_edges_only_unresolved_control" if unknown_slots else "explicit_static_edges",
                               "evidence_level":"static_intraprocedural_closure_calls_not_expanded"})
    for m in modules.values():
        for item in m["items"]:
            item["reachability_bucket"]="static_reachable" if item["procedures"] else "static_unreachable"
    return procedures


def basic_blocks(modules):
    """Conventional leaders, including conditional branch fallthrough boundaries."""
    leaders={name:({0} if m["items"] else set()) for name,m in modules.items()}
    for name,m in modules.items():
        for item in m["items"]:
            for t in item.get("control_targets",[]):leaders[t["module"]].add(t["codeoffset"])
            if item["op"] in (0,1,2,6,7,30) and item["end_codeoffset"]<m["ss"]:
                leaders[name].add(item["end_codeoffset"])
    blocks=[]
    for name,m in sorted(modules.items()):
        current=None
        for item in m["items"]:
            if item["codeoffset"] in leaders[name]:
                current={"id":f'{name}:block@{item["codeoffset"]:08X}',"module":name,"codeoffset":item["codeoffset"],
                         "instruction_count":0,"procedures":item.get("procedures",[]),
                         "reachability_bucket":item.get("reachability_bucket","not_linked")}
                blocks.append(current)
            item["block_id"]=current["id"]
            current["end_codeoffset"]=item["end_codeoffset"];current["instruction_count"]+=1
    return blocks


def generate(source, script_dir, exe, out):
    if source != "ot": raise InvalidSource("B0 supports ot only; ota/otv require separate build evidence")
    out=workspace_path(out)
    if out.exists(): raise InvalidSource("output directory already exists; preserve historical products")
    out.mkdir(parents=True)
    registry=registration(exe); modules={}; manifest=[]; exceptions=[]; noncontainers=[]
    paths=sorted(Path(script_dir).rglob("*"),key=lambda p:p.relative_to(script_dir).as_posix())
    for path in paths:
        if not path.is_file(): continue
        data=path.read_bytes(); name=path.relative_to(script_dir).as_posix()
        entry={"module":name,"sha256":sha(data),"bytes":len(data),"magic_hex":data[:4].hex(),"source_path":str(path.resolve())}
        manifest.append(entry)
        try:
            m=parse_container(data,name); decode(m); modules[name]=m
            entry.update(status="container_decoded",code_bytes=m["ss"],data_bytes=m["se"],header_bytes=m["header"],table_counts=[len(t) for t in m["maps"]])
        except NonContainer as exc:
            entry["status"]="noncontainer_SOB1"; noncontainers.append({"module":name,"reason":str(exc),"bytes":len(data),"included_in_file_denominator":True,"code_denominator":"not_applicable_noncontainer"})
        except InvalidSource as exc:
            entry["status"]="failed"; exceptions.append({"module":name,"error":str(exc)})
    procedures=[]
    if not exceptions:
        try: procedures=link(modules,registry)
        except InvalidSource as exc: exceptions.append({"phase":"link","error":str(exc)})
    blocks=basic_blocks(modules)
    dump(out/"blocks.json",{"schema":SCHEMA,"partition_rule":"control targets and after branch/terminal; calls not expanded","blocks":blocks})
    dump(out/"manifest.json",{"schema":SCHEMA,"source":source,"files":manifest})
    dump(out/"registration.json",registry)
    dump(out/"procedures.json",{"schema":SCHEMA,"procedures":procedures})
    dump(out/"exceptions.json",{"exceptions":exceptions,"noncontainers":noncontainers,"filtered":[]})
    metadata={"schema":SCHEMA,"source":source,"exe_path":str(Path(exe).resolve()),"exe_sha256":registry["exe_sha256"],
              "status":"failed" if exceptions else "decoded_static_only","spec_opcode_count":len(WIDTHS),
              "opcode_specs":[{"op":i,"words":w,"evidence":EVIDENCE["widths"]} for i,w in enumerate(WIDTHS)],"evidence":EVIDENCE,
              "control_flow_status":"explicit_edges_only; unrelocated null jump slots preserved unresolved, never mapped to offset0",
              "semantic_boundary":"VM structure only; all performance semantics and call arguments unresolved"}
    dump(out/"metadata.json",metadata)
    with (out/"relocations.jsonl").open("w",encoding="utf-8",newline="\n") as stream:
        for name,m in sorted(modules.items()):
            for ti,table in enumerate(m["maps"]):
                for key,value in sorted(table.items()):
                    row={"module":name,"module_sha256":m["hash"],"table":ti,"space":SPACES[ti],
                         "buffer_offset":key,"fileoffset":m["header"]+key,"value":value,
                         "raw":struct.unpack_from("<I",m["data"],m["header"]+key)[0],
                         "region":"code" if key<m["ss"] else "string_data"}
                    stream.write(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n")
    with (out/"instructions.jsonl").open("w",encoding="utf-8",newline="\n") as stream:
        for name,m in sorted(modules.items()):
            for item in m["items"]:
                row=dict(item,schema=SCHEMA,source=source,exe_sha256=registry["exe_sha256"],module_sha256=m["hash"],module=name)
                stream.write(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n")
    return 1 if exceptions else 0


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source",required=True,choices=["ot"]);ap.add_argument("--script-dir",type=Path,required=True)
    ap.add_argument("--exe",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    try: return generate(a.source,a.script_dir,a.exe,a.out)
    except (InvalidSource,OSError) as exc:
        print(f"source_ir failed: {exc}",file=sys.stderr);return 2


if __name__=="__main__":
    raise SystemExit(main())
