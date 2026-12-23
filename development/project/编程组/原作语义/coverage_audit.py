"""Audit finite source-IR denominators; never claims runtime/performance coverage."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import struct

from source_ir import SCHEMA, WIDTHS, InvalidSource, dump, workspace_path


def audit(input_dir, out):
    src=Path(input_dir)
    out=workspace_path(out)
    if out.exists(): raise InvalidSource("audit output already exists")
    out.mkdir(parents=True)
    meta=json.loads((src/"metadata.json").read_text(encoding="utf-8"))
    manifest=json.loads((src/"manifest.json").read_text(encoding="utf-8"))["files"]
    exception=json.loads((src/"exceptions.json").read_text(encoding="utf-8"))
    registry=json.loads((src/"registration.json").read_text(encoding="utf-8"))
    files={f["module"]:f for f in manifest}
    ops=Counter(); buckets=Counter(); statuses=Counter(); calls=Counter(); per_module={}
    errors=list(exception["exceptions"]); mismatches=Counter(); unclassified=0;control_unresolved=[]
    source_data={}
    for entry in manifest:
        data=Path(entry["source_path"]).read_bytes()
        if hashlib.sha256(data).hexdigest()!=entry["sha256"] or len(data)!=entry["bytes"]:
            errors.append({"module":entry["module"],"error":"source corpus hash/length changed"})
        if entry["status"]=="container_decoded":source_data[entry["module"]]=data
    digest=hashlib.sha256(); instruction_words=0
    with (out/"unresolved.jsonl").open("w",encoding="utf-8",newline="\n") as unresolved:
        with (src/"instructions.jsonl").open("rb") as stream:
            for lineno,raw in enumerate(stream,1):
                digest.update(raw)
                row=json.loads(raw)
                name=row["module"]; entry=files.get(name)
                if not entry or row.get("schema")!=SCHEMA or row.get("module_sha256")!=entry["sha256"] or row.get("exe_sha256")!=meta["exe_sha256"]:
                    errors.append({"line":lineno,"error":"identity/schema mismatch"});continue
                p=per_module.setdefault(name,{"next":0,"instructions":0,"words":0,"calls":Counter()})
                start,end=row["codeoffset"],row["end_codeoffset"]
                op=row["op"]; width=end-start
                if start!=p["next"] or width!=4*(len(row["raw_operands"])+1) or row["fileoffset"]!=entry["header_bytes"]+start:
                    errors.append({"line":lineno,"error":"noncontiguous or malformed instruction"})
                if not 0<=op<47 or (op!=7 and width!=WIDTHS[op]*4):
                    errors.append({"line":lineno,"error":"opcode width mismatch"})
                disk=source_data.get(name,b"")
                if width<4 or width%4 or row["fileoffset"]+width>len(disk) or tuple([op]+row["raw_operands"])!=struct.unpack_from(f"<{width//4}I",disk,row["fileoffset"]):
                    errors.append({"line":lineno,"error":"source instruction/raw operand bytes mismatch"})
                if op==7 and (len(row["raw_operands"])<2 or row["raw_operands"][-1]!=0xFFFFFFFF):
                    errors.append({"line":lineno,"error":"jump table sentinel mismatch"})
                p["next"]=end;p["instructions"]+=1;p["words"]+=width//4
                ops[op]+=1;instruction_words+=width//4
                buckets[row.get("reachability_bucket","not_linked")]+=1
                statuses[row["semantic_status"]]+=1
                for slot in row.get("unresolved_control_slots",[]):
                    control_unresolved.append(dict(slot,module=name,instruction_codeoffset=start))
                expected={4:"CALL",5:"CALLNATIVE"}.get(op)
                call=row.get("call")
                if expected and (not call or call["kind"]!=expected):
                    errors.append({"line":lineno,"error":"lost call record"})
                elif call:
                    if not expected: errors.append({"line":lineno,"error":"spurious call record"})
                    calls[call["kind"]]+=1;p["calls"][call["kind"]]+=1
                    if call.get("argument_status")!="unresolved": errors.append({"line":lineno,"error":"argument inferred"})
                    if call["kind"]=="CALLNATIVE" and not 0<=call["native_index"]<registry["registration_count"]:
                        errors.append({"line":lineno,"error":"native index outside derived vector"})
                    elif call["kind"]=="CALLNATIVE" and call["handler_va"]!=registry["vector"][call["native_index"]]["handler_va"]:
                        errors.append({"line":lineno,"error":"native VA disagrees with calibrated vector"})
                    unresolved.write(json.dumps({"module":name,"codeoffset":start,"fileoffset":row["fileoffset"],"op":op,
                                                "reason":"call_arguments_and_performance_semantics_unresolved","call":call},ensure_ascii=False,sort_keys=True)+"\n")
                for operand in row["operands"]:
                    if operand.get("class_status")!="spec_matches":
                        mismatches[name]+=1;unclassified+=1
                        unresolved.write(json.dumps({"module":name,"codeoffset":start,"operand":operand,
                                                    "reason":"operand_class_unresolved"},ensure_ascii=False,sort_keys=True)+"\n")
    for name,entry in files.items():
        if entry["status"]!="container_decoded":continue
        p=per_module.get(name,{"next":0})
        if p["next"]!=entry["code_bytes"]: errors.append({"module":name,"error":"code bytes not fully preserved"})
    relocations=Counter()
    if (src/"relocations.jsonl").exists():
        with (src/"relocations.jsonl").open(encoding="utf-8") as stream:
            for raw in stream:
                row=json.loads(raw);relocations[(row["module"],row["table"])]+=1
        for name,entry in files.items():
            for ti,count in enumerate(entry.get("table_counts",[])):
                if relocations[(name,ti)]!=count:errors.append({"module":name,"table":ti,"error":"relocation records lost"})
    else: errors.append({"error":"missing complete relocation stream"})
    report={"schema":"lucifen-coverage-audit/1","source":meta["source"],"exe_sha256":meta["exe_sha256"],
            "status":"failed" if errors or meta["status"]=="failed" else "source_preservation_audited_static_only",
            "instructions_sha256":digest.hexdigest(),"corpus_files":len(files),"corpus_bytes":sum(e["bytes"] for e in manifest),
            "container_files":sum(e["status"]=="container_decoded" for e in manifest),
            "noncontainers":exception["noncontainers"],"filtered":exception["filtered"],"exceptions":errors,
            "code_bytes":sum(e.get("code_bytes",0) for e in manifest),"instruction_words":instruction_words,
            "relocation_table_entries":{str(t):sum(v for (n,ti),v in relocations.items() if ti==t) for t in range(6)},
            "instructions":sum(ops.values()),"opcode_denominators":{"specifications":len(WIDTHS),"observed_kinds":len(ops),
                 "absent_from_corpus":[i for i in range(47) if not ops[i]],"counts":{f"0x{i:02X}":ops[i] for i in range(47)}},
            "calls":dict(calls),"reachability":dict(buckets),"semantic_status":dict(statuses),
            "interpreted_performance_semantics":0,"performance_semantics_unresolved":sum(ops.values()),
            "operand_class_unresolved":unclassified,"operand_class_unresolved_by_module":dict(mismatches),
            "unresolved_control_slots":control_unresolved,"structure_preservation":"failed" if errors else "pass",
            "performance_semantics":"unresolved; no runtime or original-performance acceptance",
            "native_registration":{"count":registry["registration_count"],"unique_handlers":registry["unique_handlers"],
                 "historical_801_delta":registry["historical_801_delta"],"evidence_level":registry["evidence_level"]},
            "module_counts":per_module,
            "limits":["Static source preservation is not dynamic execution coverage or 100% original performance.",
                      "Procedure reachability uses explicit CALL roots and intraprocedural edges; unreachable instructions remain in denominator.",
                      "Native vector order is statically inferred from this EXE, pending runtime observer confirmation."]}
    dump(out/"audit.json",report)
    dump(out/"exceptions.json",{"exceptions":errors,"filtered":exception["filtered"],"noncontainers":exception["noncontainers"]})
    return 1 if report["status"]=="failed" else 0


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument("--input",type=Path,required=True);ap.add_argument("--out",type=Path,required=True)
    a=ap.parse_args()
    try:return audit(a.input,a.out)
    except (ValueError,OSError,KeyError) as exc:print(f"coverage_audit failed: {exc}",file=sys.stderr);return 2


if __name__=="__main__":raise SystemExit(main())
