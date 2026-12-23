"""Read admitted PSV character data from the formal OTV scenes and catalog r05."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from copy import deepcopy
from hashlib import file_digest, sha256
import json
from pathlib import Path
import re
import sqlite3
import sys


HERE = Path(__file__).resolve().parent
FORMAL = HERE.parents[1]
RESOURCE = FORMAL.parents[1]
WORK = RESOURCE.parent
WORKSPACE = next(p for p in WORK.parents if (p / "AGENTS.md").is_file())
OTV = FORMAL / "逐场演出/OTV"
AUDIT = OTV / "原作核验-r03/build16宿主与素材对照-r01.json"
LIBRARY = RESOURCE / "游戏资源库/五源定稿候选/r05"
TOOLS = WORK / "编程组/工具"
TJS = WORK / "编程组/统一运行底座/adapters/otv"
CURVE_DATA = TJS / "otv_character_semantics_2920_action_data_r03.tjs"
CURVE_CONSUMER = TJS / "otv_character_semantics_2920_curves_r02.tjs"
ACTION_655 = Path("X:/E盘暂存/codex借用/临时/unified-semantics-20261114/otv-misaki-product-2920/action655-r02/otv_character_semantics_2920_action655_r04_data.tjs")
FROZEN = HERE / "角色绑定.json"

sys.path.insert(0, str(TOOLS))
from otv_lossless_blocks import build_blocks
from otv_scene_frontend_base import split_raw_value, tail_comment_name

PINS = {
    LIBRARY / "catalog.sqlite3": "42ff4111be163ff405ac681f357e6800e953048e90f96c2c33812961622aaf93",
    AUDIT: "33cbdf5e27cb42d782931ef06a2d5f4c5ff64b30329f12c880ed18b402fc7482",
    CURVE_DATA: "19a5b12f3bbb09419b0efe1d978d1cc2a51ea8f378a819041c435250af1024a4",
    CURVE_CONSUMER: "a0fcd26aa9d11cd556d6a5d211ec121056f1d2e31d667f4e9764999ce2170154",
    ACTION_655: "730c460c70909c5ed12cc17efd862586fc2eb626277a146b9e6d70e9ddb4d25b",
    TOOLS / "otv_lossless_blocks.py": "c62b69757fd920485ca6592a72a98cc467045dcca421973784472821b173f0d1",
    TOOLS / "otv_lossless_lines.py": "f0f45ad8660bfed5d1fed7abb627fe24cbf771b3e1ccc32ea24458a31d3de217",
    TOOLS / "otv_scene_frontend_base.py": "1423066e198b7f7d7af50767e7b3c11e39a077a35362f3399e32b746ac953e99",
}
ROLE_TO_HANDLER = {
    "character_pose_catalog": "open_pose",
    "character_action_definition": "active_owner_action",
}
OPEN_TO_IMAGE = {"CharacterOpen": "character_pose", "CharacterOpenBS": "character_staged_pose"}
NUMERIC = re.compile(r"-?[0-9]+(?:\.[0-9]+)?(?:\s*,\s*-?[0-9]+(?:\.[0-9]+)?)*")
LITERAL_STRUCTURE = re.compile(r'("(?:[^"\\]|\\.)*"|%\[|\[|\]|=>)')


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def relative(path):
    return path.relative_to(WORKSPACE).as_posix() if path.is_relative_to(WORKSPACE) else str(path.as_posix())


def pinned_bytes(path, fingerprint):
    data = path.read_bytes()
    if sha256(data).hexdigest() != fingerprint:
        raise ValueError(f"Input SHA-256 changed: {path}")
    return data


def collection_value(values):
    return values[0] if len(values) == 1 else values


class OriginalTable:
    """Keep the existing lossless parser, retain source spans beside typed numbers."""

    def __init__(self, data):
        self.data = data
        parsed = build_blocks(data)
        if parsed["diagnostics"] or parsed["root_properties"]:
            raise ValueError(f"Unexpected table syntax: {parsed['diagnostics']}")
        self.lines = parsed["records"]
        self.children = defaultdict(list)
        for node in parsed["nodes"]:
            self.children[node["parent"]].append(node)
        self.root, = self.children[None]

    def fields(self, node):
        result = {}
        for line in node["properties"]:
            prop = self.lines[line - 1]
            key, raw = prop["key"], prop["value_raw"]
            value, *_ = split_raw_value(raw)
            if key in result or not NUMERIC.fullmatch(value.strip()):
                raise ValueError(f"Unproven field {node['name']}/{key} at {line}: {raw}")
            values = [float(s) if "." in s else int(s) for s in value.split(",")]
            result[key] = {"value": collection_value(values), "line": line,
                           "range": [prop["start"], prop["end"]], "source_value": raw}
        return result

    def node(self, node, fields):
        start, end = node["start"], node["end"]
        return {"name": node["name"], "line": node["header_line"], "range": [start, end],
                "sha256": sha256(self.data[start:end]).hexdigest(), "fields": fields}

    def poses(self, number):
        root_fields = self.fields(self.root)
        assert self.root["name"] == "Character" and root_fields["CharacterNumber"]["value"] == number
        nodes = self.children[self.root["id"]]
        assert root_fields["SpriteMax"]["value"] == len(nodes)
        poses = defaultdict(list)
        for node in nodes:
            assert re.fullmatch(r"Sprite\d+", node["name"])
            fields = self.fields(node)
            selector = tuple(fields["Character"]["value"])
            assert len(selector) == 4 and len(fields["Texture"]["value"]) == 2
            poses[selector].append(self.node(node, fields))
        return self.node(self.root, root_fields), poses


def read_existing_tjs_data(data):
    """Decode only the existing reviewed dictionary literal, without running TJS."""
    assignment = data.decode("utf-8-sig").split("=", 1)[1].strip().removesuffix(";")
    closers, tokens = [], []
    for token in LITERAL_STRUCTURE.split(assignment):
        if token == "%[":
            closers.append("}")
            token = "{"
        elif token == "[":
            closers.append("]")
        elif token == "]":
            token = closers.pop()
        elif token == "=>":
            token = ":"
        tokens.append(token)
    assert not closers
    text = re.sub(r"(?<=[{,])(\d+)(?=:)", r'"\1"', "".join(tokens))
    return json.loads(text)


def action_definitions(table, renderer):
    assert table.root["name"] == "Action" and len(renderer) == 76
    by_id = defaultdict(list)
    for node in table.children[table.root["id"]]:
        by_id[int(node["name"].removeprefix("Action"))].append(node)
    result = {}
    for selector, consumed in sorted(renderer.items(), key=lambda item: int(item[0])):
        action_id = int(selector)
        node, = by_id[action_id]
        header = table.fields(node)
        assert {name: item["value"] for name, item in header.items()} == consumed["header"]
        source_frames = []
        seen = {}
        for frame in table.children[node["id"]]:
            number = int(frame["name"].removeprefix("Frame"))
            fields = table.fields(frame)
            values = {name: item["value"] for name, item in fields.items()}
            row = {**table.node(frame, fields), "frame": number, "used_by_consumer": number not in seen}
            source_frames.append(row)
            if number in seen:
                # Action655 is the only duplicate among the admitted actions.
                # Its reviewed R04 data resolves the actual complete Frame17.
                assert action_id == 655 and number == 17 and values.keys() == seen[number]["values"].keys()
            else:
                seen[number] = {"frame": number, "values": values}
        assert [seen[n] for n in sorted(seen)] == consumed["frames"], action_id
        result[selector] = {
            "definition": table.node(node, header),
            "source_frames": source_frames,
            "renderer_data": consumed,
            "renderer_source": "2920-Action655-r04" if action_id == 655 else "2920-action-data-r03",
        }
    return table.node(table.root, table.fields(table.root)), result


def load_catalog():
    path = LIBRARY / "catalog.sqlite3"
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        db.row_factory = sqlite3.Row
        relevant = db.execute(
            "SELECT c.*,a.raw_sha256,p.part,o.object_id,o.relative_path,o.byte_sha256,o.bytes "
            "FROM asset_call c JOIN asset_alias a ON a.source=c.source AND a.asset_key=c.asset_key "
            "JOIN asset_part p USING(canonical_id) JOIN media_object o USING(object_id) "
            "WHERE c.source='OTV' AND c.scope_status='selected' AND c.use_id IS NOT NULL "
            "AND (c.selection_status='selected_source_data' OR c.role IN ('character_pose','character_staged_pose'))"
        )
        bindings = defaultdict(list)
        for row in relevant:
            bindings[row["use_id"]].append(dict(row))
    return bindings


def asset_ref(binding):
    first = binding[0]
    return {"asset_key": first["asset_key"], "canonical_id": first["canonical_id"],
            "geometry": json.loads(first["geometry_json"]), "objects": [
                {k: row[k] for k in ("part", "object_id", "relative_path", "byte_sha256")} for row in
                sorted(binding, key=lambda row: row["part"])
            ]}


def assert_ref(scene, coordinate, use, rows):
    for row in rows:
        expected = (scene, coordinate["site"], use["asset_key"], use["role"], use["status"])
        recorded = (row["scene"], json.loads(row["site_json"]), row["asset_key"], row["role"], row["original_status"])
        assert recorded == expected, (use["use_id"], recorded, expected)
        assert json.loads(row["original_ref_json"]) == use["binding"], use["use_id"]


def read_table_files(bindings, audited):
    files = {}
    tables = {}
    data_refs = {key for key, rows in bindings.items() if rows[0]["selection_status"] == "selected_source_data"}
    assert data_refs == audited.keys() and len(data_refs) == 1137
    for use_id in sorted(data_refs):
        row, = bindings[use_id]
        ref = asset_ref([row])
        approved = audited[use_id]["frozen_catalog_r05"]
        assert ref["canonical_id"] == approved["canonical_id"] and ref["objects"] == approved["objects"]
        key = row["asset_key"]
        assert row["raw_sha256"] == row["byte_sha256"] and row["part"] == "main"
        if key in files:
            assert files[key]["asset"] == ref
            continue
        path = LIBRARY / row["relative_path"]
        data = pinned_bytes(path, row["byte_sha256"])
        assert len(data) == row["bytes"]
        files[key] = {"asset": ref, "name": key.split("::")[1], "source_encoding": "CP932", "bytes": len(data)}
        tables[key] = OriginalTable(data)
    assert len(files) == 13
    return files, tables


def open_binding(scene, call, use, member, files, poses, bindings):
    native = call["operation"]["native"]
    coord = call["coordinate"]
    values = member["values"]
    number = values["Number"]
    selector = tuple(number[1:])
    key = use["asset_key"]
    assert key == f"SCRIPT.cpk::chr{number[0]:03}.txt"
    condition = use["condition"]
    assert condition["source_number"] == number and condition["copy"] == values.get("Copy", 0)
    assert condition["owner"] == number[0] + 1000 * condition["copy"]
    pose, = poses[key][selector]
    image, = (image for image in call["resources"] if image["role"] == OPEN_TO_IMAGE[native]
              and image["condition"]["slot"] == member["name"])
    assert image["condition"] == condition
    via = image["binding"]["via"][-1]
    texture_field = pose["fields"]["Texture"]
    texture_pair = texture_field["value"]
    _, texture_comment, _ = split_raw_value(texture_field["source_value"])
    texture_name = tail_comment_name(texture_comment)
    assert image["asset_key"].casefold() == f"CHR.cpk::{texture_name}.png".casefold(), (image["use_id"], texture_name)
    assert via["pose"] == list(selector) and via["member"] == files[key]["name"]
    actual_texture = (via["line"], via["texture_id"], via["part"])
    assert actual_texture == (texture_field["line"], texture_pair[0], 0), (use["use_id"], actual_texture)
    assert via["native_request_group"] == texture_pair[0] + 1 and via["cache_key"] == via["native_request_group"] * 100000
    condition_key = "stage_preparation" if native == "CharacterOpenBS" else "ordinary_load"
    image_rows = bindings[image["use_id"]]
    assert_ref(scene, coord, image, image_rows)
    selected = asset_ref(image_rows)
    for item in selected["objects"]:
        if not (LIBRARY / item["relative_path"]).is_file():
            raise FileNotFoundError(item["relative_path"])
    return {
        "definition": f'{key}#{pose["name"]}', "selector": number,
        "resource": {"use_id": image["use_id"], **selected},
        "texture_pair": texture_pair, "raw_texture_name": texture_name, "native_cache_identity": via,
        "request_kind": condition_key,
        "open_parameters": {
            "requested_position": values["Position"],
            "rgba": values.get("Color", [255, 255, 255, 255]),
            "center": values.get("Center", [0, -1]),
            "priority_request": values.get("Priority", -1),
            "explicit_priority": "Priority" in values,
            "grayscale": values.get("Grayscale", 0),
            "gamma": values.get("Gamma"),
            "gamma_when_absent": 1,
            "native_stage_reference": call["geometry"]["native_stage_reference"],
        },
        "wait": {"fade_raw": call["parameters"]["values"].get("Fade"),
                 "fade_wait_raw": call["parameters"]["values"].get("FadeWait"),
                 "resource_ready_needed_for_adoption": True, "read_result_is_resource_ready": False},
        "pose_source": pose,
    }


def slot_record(scene, call, use, member, files, poses, actions, bindings):
    assert_ref(scene, call["coordinate"], use, bindings[use["use_id"]])
    values = member["values"]
    condition = use["condition"]
    assert condition["within_tag"] == "NoJump" and condition["trigger"] == "original task reached"
    handler = ROLE_TO_HANDLER[use["role"]]
    record = {"use_id": use["use_id"], "raw_asset_key": use["asset_key"], "kind": handler,
              "source_member": member, "condition": condition}
    if handler == "open_pose":
        record.update(open_binding(scene, call, use, member, files, poses, bindings))
    else:
        action_id = values["Action"]
        assert condition["owner"] == values["Number"][0]
        original = use["binding"]["via"][-1]
        definition = actions[str(action_id)]
        assert original["action_id"] == action_id
        selected, = original["definitions"]
        fields = definition["renderer_data"]["header"]
        assert selected["line"] == definition["definition"]["line"]
        assert (selected["fields"]["Frame"], selected["loop"], selected["end_set"]) == (
            fields["Frame"], fields.get("Loop", 0), fields.get("EndSet"),
        )
        record.update({
            "definition": str(action_id), "target_uses_active_owner": True,
            "action_replaces_pose": False, "base_state": "inherit_from_current_owner",
            "wait": {"end_wait_raw": call["parameters"]["values"].get("EndWait"),
                     "gate_if_waiting": "all_finite_actions",
                     "do_not_wait_for_loop_only": True},
        })
    return record


def build_data():
    pinned = {path: pinned_bytes(path, fingerprint) for path, fingerprint in PINS.items()
              if path != LIBRARY / "catalog.sqlite3"}
    # SQLite reads the original file in place. Hash it separately without a memory copy.
    with (LIBRARY / "catalog.sqlite3").open("rb") as catalog_file:
        if file_digest(catalog_file, "sha256").hexdigest() != PINS[LIBRARY / "catalog.sqlite3"]:
            raise ValueError("Unexpected frozen r05 asset catalog checksum")
    audit = json.loads(pinned[AUDIT])
    audited = {row["use_id"]: row for row in audit["media"]["differences"]
               if row["classification"] == "source_data_requires_adapter"}
    bindings = load_catalog()
    files, tables = read_table_files(bindings, audited)
    poses = {}
    chract_key = "SCRIPT.cpk::chract"
    renderer = read_existing_tjs_data(pinned[CURVE_DATA])
    assert len(renderer) == 75 and "655" not in renderer
    renderer["655"] = read_existing_tjs_data(pinned[ACTION_655])
    root, actions = action_definitions(tables.pop(chract_key), renderer)
    files[chract_key]["root"] = root
    for key, table in tables.items():
        number = int(re.fullmatch(r"chr(\d+).txt", files[key]["name"])[1])
        files[key]["root"], poses[key] = table.poses(number)

    scenes = {}
    seen, usage, counts, pose_index = set(), Counter(), Counter(), {}
    for scene_note in audit["media"]["source_scene_files"]:
        scene = scene_note["scene"]
        ref = scene_note["source_geometry"]
        doc = json.loads(pinned_bytes(WORKSPACE / ref["path"], ref["sha256"]))
        assert doc["scene"] == scene and doc["source"] == "OTV"
        calls = {}
        for call in doc["calls"]:
            coordinate = call["coordinate"]
            cursor = coordinate["start"]
            chosen = [u for u in call["resources"] if u["role"] in ROLE_TO_HANDLER]
            if not chosen:
                continue
            assert coordinate["parent"] == "TaskList" and coordinate["system"] == "PSV_CP932_BYTE"
            members = {row["name"]: row for row in call["parameters"]["members"]}
            used = []
            for use in chosen:
                slot = use["condition"]["slot"]
                use_id = use["use_id"]
                assert use_id in audited and use_id not in seen
                assert audited[use_id]["step_id"] == f"native-{cursor}"
                record = slot_record(scene, call, use, members[slot], files, poses, actions, bindings)
                if "pose_source" in record:
                    pose = record.pop("pose_source")
                    assert pose_index.setdefault(record["definition"], pose) == pose
                seen.add(use_id)
                usage[use["asset_key"]] += 1
                counts[call["operation"]["native"]] += 1
                used.append(record)
            calls[str(cursor)] = {
                "coordinate": coordinate, "geometry": call["geometry"],
                "command": call["operation"]["command"], "native_task_type": call["operation"]["native"],
                "parameters": call["parameters"]["values"], "source_gate": call["condition"]["host_gate"],
                "timing": call["timing"], "members": used,
            }
        if calls:
            scenes[scene] = calls
    assert seen == audited.keys() and len(scenes) == 24
    assert len(pose_index) == 231
    assert counts == {"CharacterOpen": 913, "CharacterOpenBS": 59, "CharacterAction": 165}
    used_actions = {member["definition"] for scene in scenes.values() for call in scene.values()
                    for member in call["members"] if member["kind"] == "active_owner_action"}
    assert used_actions == actions.keys()
    return {
        "schema": "otv-character-source-data/1",
        "pinned_inputs": {relative(path): pin for path, pin in PINS.items()},
        "catalog_root": relative(LIBRARY), "source_files": files,
        "counts": {"targets": sum(counts.values()), "task_sites": sum(map(len, scenes.values())),
                   "raw_files": len(files), "raw_bytes": sum(row["bytes"] for row in files.values()),
                   "scenes": len(scenes),
                   "native_task_counts": dict(counts), "source_asset_uses": dict(usage),
                   "pose_definitions": len(pose_index), "action_definitions": len(actions)},
        "renderer_contract": {
            "action_shape": "header + frames compatible with otvC2920CurveBuild",
            "native_curve_unit": "source values; the existing renderer owns native conversion and interpolation",
            "channel_defaults": {"X": 0, "Y": 0, "Roll": 0, "Scale": 1, "Alpha": -1, "Priority": -1},
            "negative_alpha_or_priority": "retain the corresponding value from the live base owner",
            "lifecycle": "Loop=1 wraps; nonloop finishes; EndSet=1 can commit on finite completion",
            "task_gate": "action waits with EndWait=1 for finite actions; open has a separate resource gate",
        },
        "poses": pose_index, "actions": actions, "scenes": scenes,
    }


class CharacterDataReader:
    """Consume a frozen binding given a live caller's original scene cursor and owner state."""

    def __init__(self, document):
        self.document = document
        if document["schema"] != "otv-character-source-data/1":
            raise ValueError("Unrecognized character data")

    @classmethod
    def from_frozen(cls, path=FROZEN):
        return cls(read_json(path))

    def request(self, scene, cursor, *, tag, active_owners):
        call = self.document["scenes"].get(scene, {}).get(str(cursor))
        if call is None:
            return {"status": "no_admitted_call", "members": []}
        eligible = []
        for record in call["members"]:
            condition = record["condition"]
            if tag != condition["within_tag"]:
                status = "branch_gate_closed"
                data = None
            elif record["kind"] == "active_owner_action":
                if condition["owner"] in active_owners:
                    data = self.document["actions"][record["definition"]]["renderer_data"]
                    status = "action_data_available"
                else:
                    status = "owner_not_active"
                    data = None
            else:
                data = self.document["poses"][record["definition"]]
                status = "pose_data_available"
            eligible.append({"status": status, "admitted_use": record["use_id"],
                             "data": data, "binding": record if data is not None else None})
        return deepcopy({"status": "checked_source_call", "coordinate": call["coordinate"],
                         "task": call["native_task_type"], "timing": call["timing"],
                         "parameters": call["parameters"], "geometry": call["geometry"], "members": eligible})


def verify_admission(reader):
    count = 0
    for scene, calls in reader.document["scenes"].items():
        for cursor, call in calls.items():
            records = call["members"]
            owners = {member["condition"]["owner"] for member in records}
            eligible = reader.request(scene, int(cursor), tag="NoJump", active_owners=owners)
            for record, returned in zip(records, eligible["members"], strict=True):
                assert returned["admitted_use"] == record["use_id"] and returned["data"] is not None
                count += 1
            off_branch = reader.request(scene, int(cursor), tag="Jump", active_owners=owners)
            assert all(member["status"] == "branch_gate_closed" and member["data"] is None
                       for member in off_branch["members"])
            if call["native_task_type"] == "CharacterAction":
                off_owner = reader.request(scene, int(cursor), tag="NoJump", active_owners=set())
                assert all(member["status"] == "owner_not_active" and member["data"] is None
                           for member in off_owner["members"])
    assert count == reader.document["counts"]["targets"]


def verify_representative(reader):
    def request(scene, cursor, tag="NoJump", owners=()):
        return reader.request(scene, cursor, tag=tag, active_owners=set(owners))

    duo = request("M09_01", 50629)
    assert [member["admitted_use"] for member in duo["members"]] == [103423, 103425]
    assert [row["binding"]["open_parameters"]["requested_position"] for row in duo["members"]] == [[336, 0], [944, 0]]
    posed, = request("M09_01", 51431)["members"]
    assert posed["status"] == "pose_data_available" and posed["admitted_use"] == 103427
    assert posed["binding"]["open_parameters"]["rgba"] == [255, 255, 255, 0]
    assert posed["binding"]["resource"]["use_id"] == 103428
    assert posed["binding"]["resource"]["geometry"]["native_size"] == [556, 630]
    assert posed["binding"]["wait"]["resource_ready_needed_for_adoption"]
    action, = request("M09_01", 51862, owners=(211,))["members"]
    frame = action["data"]["frames"][1]
    assert action["admitted_use"] == 103429 and frame["frame"] == 17 and frame["values"] == {
        "X": -139, "Y": 50, "Roll": 0, "Alpha": 125,
    }
    assert action["data"]["header"] == {"Frame": 36, "Loop": 0, "EndSet": 1}
    assert not action["binding"]["action_replaces_pose"]
    assert request("M09_01", 51862, owners=(12,))["members"][0]["status"] == "owner_not_active"
    assert all(member["status"] == "branch_gate_closed" and member["data"] is None
               for member in request("M09_01", 50629, tag="Jump")["members"])
    assert request("M09_01", 51862, tag="Jump", owners=(211,))["members"][0]["status"] == "branch_gate_closed"
    assert request("M09_01", 51861)["status"] == "no_admitted_call"
    staged, = request("M02_03", 3462)["members"]
    assert staged["binding"]["request_kind"] == "stage_preparation" and staged["admitted_use"] == 101062
    end_wait, = request("M02_03", 55738, owners=(0,))["members"]
    assert end_wait["admitted_use"] == 101207 and end_wait["binding"]["wait"]["end_wait_raw"] == 1
    assert end_wait["data"]["header"]["Frame"] == 12


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", action="store_true", help="Generate a new frozen binding file once.")
    parser.add_argument("--check", action="store_true", help="Re-read formal inputs and verify the frozen output.")
    parser.add_argument("--scene")
    parser.add_argument("--cursor", type=int)
    parser.add_argument("--tag", help="Caller-supplied current original branch label.")
    parser.add_argument("--active-owner", type=int, action="append", default=[])
    args = parser.parse_args()
    if args.freeze or args.check:
        data = build_data()
        verify_representative(CharacterDataReader(data))
        binary = (json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        if args.freeze:
            with FROZEN.open("xb") as stream:
                stream.write(binary)
        elif FROZEN.read_bytes() != binary:
            raise ValueError("Frozen character binding differs")
        frozen = CharacterDataReader.from_frozen()
        verify_admission(frozen)
        verify_representative(frozen)
        print(json.dumps({"sha256": sha256(binary).hexdigest(), **data["counts"]}, ensure_ascii=False))
        return
    if args.scene is None or args.cursor is None or args.tag is None:
        parser.error("Specify --scene, --cursor and --tag, or use --check.")
    result = CharacterDataReader.from_frozen().request(args.scene, args.cursor, tag=args.tag,
                                                       active_owners=set(args.active_owner))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
