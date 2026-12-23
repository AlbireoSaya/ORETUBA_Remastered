"""从现有逐场解析和固定原件读出三源有位置的原指令。"""

from collections import defaultdict
from contextlib import redirect_stdout
from difflib import SequenceMatcher
import gzip
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import struct
import sys


HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parents[2]
PROJECT = SCRIPT.parent.parent
WORKSPACE = PROJECT.parents[1]
SHARED = Path(r"X:/E盘暂存/codex借用/临时/unified-semantics-20261114")
OTV_ROOT = WORKSPACE / "临时/ISSUE-20261011-02/four-source-preservation-20261025-01/OTV-original"
OTR_ROOT = WORKSPACE / "工程/我们没有翅膀R/语料/R版SCRIPT"
R_BUNDLES = WORKSPACE / "临时/r-full-scene-bundles-20261028-01/bundles"
NP_ROOT = WORKSPACE / "工程/涅布＊普拉斯/解包"
NP_ANALYSIS = SHARED / "np-source-semantics"
PSV_DISPLAY_NEWLINES = {("M01_03", "Task830"): 45, ("M06_03", "Task3460"): 233}


def sha(raw):
    return sha256(raw).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def jsonlines(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8-sig") as stream:
        yield from map(json.loads, stream)


def line_ref(source, body, line, match):
    return {
        "source": source, "scene": body["scene_id"], "script": body["script"],
        "seq": line["seq"], "lineno": line["lineno"], "index": line["index"], "kind": line["kind"],
        "jp_sha256": sha(line["jp"].encode("utf-8")), "cn_sha256": sha(line["cn"].encode("utf-8")),
        "cn_origin": line["cn_origin"], "match": match,
    }


def aligned(found, lines, from_key, to_key):
    left = [from_key(x) for x in found]
    right = [to_key(x) for x in lines]
    result = {}
    for start, first, length in SequenceMatcher(None, left, right, autojunk=False).get_matching_blocks():
        for offset in range(length):
            result[start + offset] = lines[first + offset]
    return result


class OTV:
    system = "PSV_CP932_BYTE"

    def __init__(self):
        sys.path.insert(0, str(PROJECT / "编程组/工具"))
        from otv_lossless_blocks import build_blocks
        from otv_scene_frontend_base import split_raw_value

        self.parse = build_blocks
        self.split = split_raw_value
        self.index = {
            row["scene"]: row["source_sha256"]
            for row in read(SHARED / "coverage/S2901-v1-r04/otv-sources.json")
        }

    def extract(self, scene, scope_sites, body):
        raw = (OTV_ROOT / scene).read_bytes()
        assert sha(raw) == self.index[scene], scene
        parsed = self.parse(raw)
        nodes, lines = parsed["nodes"], parsed["records"]
        allowed = {site["offset"] for site in scope_sites} if scope_sites is not None else None
        children = defaultdict(list)
        for node in nodes:
            children[node["parent"]].append(node)
        result = []
        flags = []
        for node in nodes:
            fields = self.fields(lines, node)
            props = {field["key"]: field["value"] for field in fields}
            command = props.get("Tasktype", "").strip('"')
            start, end = node["start"], node["end"]
            if allowed is not None and (not command or start not in allowed):
                continue
            if not command and node["name"] not in {"StartUp", "LoadTexture", "TaskList"}:
                continue
            nested = [
                {"name": child["name"], "start": child["start"], "end": child["end"],
                 "properties": self.fields(lines, child)}
                for child in children[node["id"]] if (child["name"] or "").startswith("Chara")
            ]
            n = node["header_line"] or node["open_line"]
            entry = {
                "start": start, "end": end, "site": f'{node["name"]}:L{n}',
                "command": command or node["name"], "task": node["name"], "line": n,
                "closing_line": node["close_line"] or n,
                "properties": fields, "parent": nodes[node["parent"]]["name"] if node["parent"] is not None else None,
                "children": nested,
                "unknown_lines": [{"line": line, "start": lines[line - 1]["start"],
                                   "sha256": sha(raw[lines[line - 1]["start"]:lines[line - 1]["end"]])}
                                  for line in node["unknowns"]],
            }
            # File ranges preserve the position and original property bytes. The
            # existing translated corpus supplies text when exact matches exist.
            if command == "Message":
                flags.append((entry, props.get("Message", "")))
            if command in {"NextScene", "Jump_Tag", "SceneJumpDialog", "FlagSwitch_Tag",
                           "GlobalFlagSwitch_Tag", "MessageSwitch_Tag", "End"}:
                entry["control"] = dict(props)
                entry["control"].pop("Text", None)
            result.append(entry)
        if body and flags:
            def normalized(item):
                record, message = item
                if (scene, record["task"]) in PSV_DISPLAY_NEWLINES:
                    assert message.count("\\n") == 1
                    return message.replace("\\n", "\n")
                return message

            refs = aligned(flags, body["lines"], normalized, lambda row: row["jp"])
            for idx, (record, message) in enumerate(flags):
                record["original_body_sha256"] = sha(message.encode("cp932"))
                if idx in refs:
                    method = "canonical_cp932_message_exact"
                    if expected := PSV_DISPLAY_NEWLINES.get((scene, record["task"])):
                        assert refs[idx]["seq"] == expected
                        assert refs[idx]["jp"] == normalized((record, message))
                        method = "canonical_cp932_display_newline_equivalent"
                    record["line_ref"] = line_ref("OTV", body, refs[idx], method)
        return raw, result, parsed["diagnostics"]

    def fields(self, lines, node):
        result = []
        for lineno in node["properties"]:
            r = lines[lineno - 1]
            key = r["key"]
            value = self.split(r["value_raw"])[0]
            if key in {"Message", "Text"}:
                result.append({"key": key, "value": value, "line": lineno, "start": r["start"], "end": r["end"]})
            else:
                result.append({"key": key, "value": value, "raw": r["value_raw"], "line": lineno,
                               "start": r["start"], "end": r["end"]})
        return result


class OTR:
    system = "TOB"

    def __init__(self):
        self.texts = defaultdict(dict)
        for line in read(OTR_ROOT.parent / "R版台词.json"):
            if line.get("offset") is not None:
                self.texts[line["file"]][line["offset"]] = line
        self.refs = read(SHARED / "otr-ai-control/crossing-r01/delivery-crossing-r01/splice-input.json")
        self.route = defaultdict(list)
        evidence = read(SHARED / "otr-20261121/route/r01/route-scope.json")
        for row in evidence["old_target_edge_link"]["rows"]:
            self.route[row["scene"]].append(row)

    def edges(self, scene, raw):
        stem = Path(scene).stem
        source = read(R_BUNDLES / stem / "records.json")
        anchors = {item["start"]: item for item in source["records"]}
        links = []
        for row in self.route[stem]:
            record = anchors[row["pc"]]
            assert row["source_sha256"] == sha(raw), scene
            assert row["record_sha256"] == record["raw_sha256"] == sha(raw[record["start"]:record["end"]]), scene
            if row["target"]:
                candidate = OTR_ROOT / (row["target"] + ".tob")
                assert candidate.is_file() and sha(candidate.read_bytes()) == row["target_sha256"], scene
            links.append({
                "site": f"{scene}@{row['pc']}", "start": row["pc"], "end": record["end"],
                "target": row["target"] + ".tob" if row["target"] else None,
                "record_sha256": row["record_sha256"], "condition": record["condition"],
                "items": record["items"], "source_evidence": row["source_evidence"],
            })
        return links

    def extract(self, scene, scope_sites, body):
        stem = Path(scene).stem
        raw = (OTR_ROOT / scene).read_bytes()
        root = R_BUNDLES / stem
        records = read(root / "records.json")
        partition = read(root / "partition.json")
        expressions = read(root / "standalone_expressions.json")
        digest = sha(raw)
        assert records["structural_complete"] and partition["coverage_ok"], scene
        assert records["source_sha256"] == partition["source_sha256"] == expressions["source_sha256"] == digest, scene
        source_records = {record["start"]: record for record in records["records"]}
        expression_records = {record["start"]: record for record in expressions["standalone_expressions"]}
        allowed = None if scope_sites is None else {row["offset"]: row for row in scope_sites}
        text_records = self.texts[scene]
        body_lines = {row["index"]: row for row in body["lines"]} if body else {}
        events = []
        for segment in partition["segments"]:
            start, end = segment["start"], segment["end"]
            assert sha(raw[start:end]) == segment["sha256"], (scene, start)
            if allowed is not None and start not in allowed:
                # The checked-in r02 receipt identifies this original line at
                # 2110 and its consuming op16 at 2140 after AI_5001.
                if scene != "s03c_01d2.tob" or 2077 not in allowed or start not in (2110, 2140):
                    continue
            category = segment["kind"]
            event = {
                "start": start, "end": end, "site": f"{scene}@{start}",
                "command": f"op{segment['opcode']}" if category == "record" else category,
                "category": category, "raw_sha256": segment["sha256"],
            }
            if start in source_records:
                original = source_records[start]
                assert original["raw_sha256"] == segment["sha256"], (scene, start)
                event["condition"] = original["condition"]
                event["items"] = original["items"]
            elif start in expression_records:
                event["expression"] = expression_records[start]
            if category == "literal" and start in text_records:
                original = text_records[start]
                event["original_body_sha256"] = sha(raw[start:end])
                event["speaker"] = original["speaker"]
                event["voice_literal"] = original["voice"]
                compare = body_lines.get(original["index"])
                if compare is not None and compare["jp"] == original["text"]:
                    event["line_ref"] = line_ref("OTR", body, compare, "source_table_index_and_exact_text")
            if allowed is not None and start in allowed:
                site = allowed[start]
                if expected := site["details"].get("record_sha256"):
                    assert expected == segment["sha256"], (scene, start)
            events.append(event)
        if allowed is not None:
            assert set(allowed) <= {row["start"] for row in events}, scene
        else:
            for index, event in enumerate(events):
                if "line_ref" not in event:
                    continue
                marker, wait = events[index + 1:index + 3]
                assert event["end"] == marker["start"] and marker["end"] == wait["start"], (scene, event["start"])
                assert (marker["command"], wait["command"]) == ("op12", "op16"), (scene, event["start"])
                assert marker["condition"]["kind"] == wait["condition"]["kind"] == "always", scene
                assert len(marker["items"]) == 1 and marker["items"][0]["value"] == event["line_ref"]["index"], scene
                wait["body_slot"] = {
                    "literal_start": event["start"], "marker_start": marker["start"],
                    "marker_slot": marker["items"][0]["value"], "line_ref": event["line_ref"],
                    "voice_literal": event["voice_literal"],
                }
        return raw, events, []


class NP:
    system = "CODE"

    def __init__(self):
        self.instructions = defaultdict(list)
        for row in jsonlines(NP_ANALYSIS / "decoded-r01/bcs-instructions.jsonl.gz"):
            self.instructions[row["source_id"].removeprefix("np_")].append(row)
        self.call_arguments = defaultdict(dict)
        for row in jsonlines(NP_ANALYSIS / "argument-map-r02/bcs-call-arguments-r02.jsonl.gz"):
            self.call_arguments[row["source_id"].removeprefix("np_")][row["code_offset"]] = row
        self.text = read(SHARED / "np-20261121-original-text/r01/source-use-r01.json")["scenes"]
        self.frozen = SHARED / "np-asuka-product-2922"
        self.fallback = WORKSPACE / "工具/_bgi_ref/bgi_asdis/src"
        self.program_map = read(self.frozen / "scene-decisions-r01.json")
        self.control = read(self.frozen / "control-contract-r01.json")

    def extract(self, scene, scope_sites, body):
        _, archive, name = scene.split(":", 2)
        raw = (NP_ROOT / archive / name).read_bytes()
        instructions = self.instructions.get(name)
        if instructions is None:
            return self.other(scene, archive, name, raw, scope_sites)
        assert scope_sites is None, scene
        digest = sha(raw)
        header = instructions[0]["file_offset"] - instructions[0]["code_offset"]
        lookup = {row["CODE"]: row for row in self.text[name]["body_sites"]}
        assert self.text[name]["raw_sha256"] == digest, scene
        messages = []
        result = []
        calls = self.call_arguments[name]
        previous = None
        for row in instructions:
            code, at, op = row["code_offset"], row["file_offset"], row["opcode"]
            end = at + row["encoded_bytes"]
            assert row["source_sha256"] == digest and at - code == header, scene
            assert struct.unpack_from("<I", raw, at)[0] == op and end <= len(raw), (scene, code)
            entry = {
                "start": code, "end": code + row["encoded_bytes"], "file": at, "file_end": end,
                "site": {"CODE": code, "FILE": at, "coordinate": "CODE", "offset": code},
                "command": f"opcode_{op:03x}", "opcode": op, "operands": row["raw_operand_values"],
                "raw_hex": raw[at:end].hex(),
            }
            if previous is not None and op in (0x18, 0x19, 0x1a) and previous["opcode"] == 1:
                entry["control"] = {"guard_opcode": op, "target_code": previous["operands"][0]}
            if code in calls:
                call = calls[code]
                assert call["source_sha256"] == digest, (scene, code)
                entry["command"] = call["export_name"]
                entry["call"] = call
            if code in lookup:
                ref = lookup[code]
                assert ref["FILE"] == at and op == 0x140, (scene, code)
                entry["original_body_sha256"] = ref["text_sha256"]
                messages.append(entry)
            result.append(entry)
            previous = entry
        if body and messages:
            matches = aligned(messages, body["lines"], lambda row: row["original_body_sha256"],
                              lambda line: hash_cp932(line["jp"]))
            for index, record in enumerate(messages):
                if index in matches:
                    record["line_ref"] = line_ref("NP", body, matches[index], "np_original_body_sha256_exact")
        return raw, result, []

    def other(self, scene, archive, name, raw, scope_sites):
        allowed = None if scope_sites is None else {site["offset"] for site in scope_sites}
        if allowed == set():
            return raw, [], []
        digest = sha(raw)
        if name == "framework":
            for prefix in ("common", "v1"):
                sys.path.insert(0, str(self.fallback / prefix))
            import bgidis

            header = 0x1c + struct.unpack_from("<I", raw, 0x1c)[0]
            with redirect_stdout(StringIO()):
                asm = bgidis.parse(raw[header:], raw[:header], "shift_jis", "gbk")[0]
            rows = [{"code_offset": code, "file_offset": code + header, "text": value}
                    for code, value in sorted(asm.items())]
        else:
            doc = read(self.frozen / f"{Path(name).stem}.decoded.json")
            assert doc["sha256"] == digest, scene
            rows = doc["instructions"]
        records = []
        for i, row in enumerate(rows):
            code, at = row["code_offset"], row["file_offset"]
            if allowed is not None and code not in allowed:
                continue
            next_at = rows[i + 1]["file_offset"] if i + 1 < len(rows) else min(len(raw), at + 4)
            records.append({
                "start": code, "end": code + next_at - at,
                "file": at, "file_end": next_at,
                "site": {"CODE": code, "FILE": at, "coordinate": "CODE", "offset": code},
                "command": row["text"].split("(")[0], "decoded": row["text"],
                "raw_hex": raw[at:next_at].hex(),
            })
        if allowed is not None:
            assert set(allowed) == {item["start"] for item in records}, scene
        return raw, records, []


def hash_cp932(text):
    try:
        return sha(text.encode("cp932"))
    except UnicodeEncodeError:
        return None
