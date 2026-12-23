from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any


WORKSPACE = Path(__file__).resolve().parents[6]
ETHORNELL = WORKSPACE / "工具" / "np-backend-reuse-1148" / "release-pre-release-3ee43da" / "ethornell.exe"
ETHORNELL_SHA256 = "2467412f8b50ebadb6ffe43149a2cffa32a0070c6f0d4cce595ff0e604cd9c16"
ETHORNELL_RELEASE = "ethornell-rs pre-release / commit 3ee43dab43854e2f9c614dd1d26213e17911d877"
PROFILE = "np-bgi-1539-asuka-source-v1"
SOURCE_ID = "np_a01_a0"
SOURCE_SHA256 = "dfe40042656295ab5fe66c80259b5cebc94cc68daa8c3ec9d90abe576ecba7bc"
EVENT_ID = "np-bgi-1539-asuka-source-v1_np_a01_a0_000098"
PROFILE_V3_SHA256 = "445a93ca1118c5619e028a09feed6f3fedb3f664067d2da85452cb36c165055f"
F0_CONTRACT_SHA256 = "02529047c33f5bab2dd52393bd51e8357309dc37eb38d9d52f3a08e1d1b2b905"
R9_FADE_MEMBER_SHA256 = "01e07b4176a52a27b19b2fc2d7b37a85ec26377024f68e60740a47b9652f451e"
V1_MAGIC = b"BurikoCompiledScriptVer1.00\x00"
ARCHIVE_LINE = re.compile(
    r"^#(?P<index>\d+)\s+off=(?P<offset>0x[0-9A-Fa-f]+)\s+"
    r"size=(?P<packed_size>\d+)\s+flags=0x[0-9A-Fa-f]+\s+"
    r"method=\S+\s+(?P<name>.*?)\s*$"
)
BCS_INFO = re.compile(r"bytes=(\d+) bcs code=(0x[0-9A-Fa-f]+)\.\.(0x[0-9A-Fa-f]+).*?commands=(\d+)")


class ProviderFailure(Exception):
    def __init__(self, code: str, detail: str):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_cli(exe: Path, args: list[str]) -> dict[str, Any]:
    command = [str(exe), *args]
    completed = subprocess.run(command, capture_output=True, check=False)
    return {
        "argv": command,
        "returncode": completed.returncode,
        "stdout": completed.stdout.decode("utf-8", errors="replace"),
        "stderr": completed.stderr.decode("utf-8", errors="replace"),
    }


def validate_request(req: dict[str, Any]) -> tuple[Path, str]:
    expected_ref = {
        "profile": PROFILE,
        "source_sha": SOURCE_SHA256,
        "source_offset": 0x98,
        "length": 24,
        "kind": "bgi_transfer",
    }
    if req.get("profile") != PROFILE or req.get("source_id") != SOURCE_ID:
        raise ProviderFailure("NP_HOST_PROVIDER_SOURCE_ID_MISMATCH", "provider is pinned to the a01_a0 F0 source")
    if req.get("source_sha") != SOURCE_SHA256:
        raise ProviderFailure("NP_HOST_PROVIDER_SOURCE_SHA_MISMATCH", "source SHA does not match the frozen caller")
    if req.get("event_id") != EVENT_ID:
        raise ProviderFailure("NP_HOST_PROVIDER_EVENT_ID_MISMATCH", "event_id must identify the FadeSS token source span at 0x98")
    if req.get("source_offset") != 0xAC:
        raise ProviderFailure("NP_HOST_PROVIDER_CALLSITE_MISMATCH", "only the pinned F0 caller at 0xAC is supported")
    if req.get("requested_name") != "FadeSS" or req.get("archive_alias") != "data01xxx.arc":
        raise ProviderFailure("NP_HOST_PROVIDER_REQUEST_MISMATCH", "only the unchanged FadeSS/data01xxx.arc request is supported")
    if req.get("source_ref") != expected_ref:
        raise ProviderFailure("NP_HOST_PROVIDER_SOURCE_REF_MISMATCH", "source_ref must pin the FadeSS push at 0x98")
    if req.get("manager_stack_order") != ["FadeSS", 0, 0, 1, 0]:
        raise ProviderFailure("NP_HOST_PROVIDER_STACK_MISMATCH", "manager argument order differs from the fixed F0 call")
    root_value = req.get("explicit_root")
    if not isinstance(root_value, str) or not root_value:
        raise ProviderFailure("NP_HOST_PROVIDER_ROOT_REQUIRED", "the caller must provide an explicit read-only script_root")
    root = Path(root_value).resolve(strict=True)
    if not root.is_dir():
        raise ProviderFailure("NP_HOST_PROVIDER_ROOT_INVALID", "explicit_root must be a directory")
    return root, req["requested_name"]


def alias_group(alias: str) -> int:
    lowered = alias.lower()
    if not re.fullmatch(r"data0[1-5]xxx\.arc", lowered, flags=re.ASCII):
        raise ProviderFailure("NP_HOST_PROVIDER_ALIAS_UNSUPPORTED", "only the fixed data01xxx.arc family is supported")
    return ord(lowered[5]) - ord("1")


def enumerate_alias_archives(root: Path, alias: str) -> tuple[list[Path], list[dict[str, Any]]]:
    wanted_group = alias_group(alias)
    enumerated: list[Path] = []
    ignored: list[dict[str, Any]] = []
    try:
        with os.scandir(root) as entries:
            for entry in entries:
                name = entry.name
                lowered = name.lower()
                if len(name.encode("ascii", errors="ignore")) != 13 or len(name) != 13:
                    continue
                if lowered[:5] != "data0" or lowered[9:] != ".arc":
                    continue
                group = ord(lowered[5]) - ord("1") if lowered[5].isascii() and lowered[5].isdigit() else -1
                if not 0 <= group < 6:
                    ignored.append({"basename": name, "reason": "family byte outside IPL group range"})
                    continue
                if group != wanted_group:
                    continue
                if not entry.is_file(follow_symlinks=False):
                    ignored.append({"basename": name, "reason": "matching name is not a direct regular file"})
                    continue
                enumerated.append(root / name)
    except OSError as exc:
        raise ProviderFailure("NP_HOST_PROVIDER_ENUMERATION_FAILED", str(exc)) from exc
    return enumerated, ignored


def parse_arc_list(text: str) -> tuple[int | None, list[dict[str, Any]]]:
    entry_count: int | None = None
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        if entry_count is None:
            header = re.search(r"PackFile entries=(\d+)", line)
            if header:
                entry_count = int(header.group(1))
        match = ARCHIVE_LINE.match(line)
        if not match:
            continue
        rows.append(
            {
                "entry_index": int(match.group("index")),
                "archive_offset": int(match.group("offset"), 16),
                "packed_size": int(match.group("packed_size")),
                "name": match.group("name"),
            }
        )
    return entry_count, rows


def find_member(index_rows: list[dict[str, Any]], requested_name: str) -> list[dict[str, Any]]:
    try:
        wanted = requested_name.lower().encode("ascii")
    except UnicodeEncodeError as exc:
        raise ProviderFailure("NP_HOST_PROVIDER_NAME_ENCODING", "the pinned F0 member name must be ASCII") from exc
    return [
        row
        for row in index_rows
        if row["name"].isascii() and row["name"].lower().encode("ascii") == wanted
    ]


def NPResourceAdapterLoadScriptMember(
    req: dict[str, Any],
    *,
    output_path: Path,
    exe_path: Path = ETHORNELL,
) -> dict[str, Any]:
    """Load the pinned F0 BCS member through an explicit-root host archive fixture.

    This is a host-side provider. Its result is not an observation of the original
    BGI process root, archive manager, or native syscall return.
    """
    root, requested_name = validate_request(req)
    if not exe_path.is_file() or sha256_file(exe_path) != ETHORNELL_SHA256:
        raise ProviderFailure("NP_HOST_PROVIDER_TOOL_PIN_MISMATCH", "the pinned official ethornell.exe is unavailable or changed")
    if output_path.exists():
        raise ProviderFailure("NP_HOST_PROVIDER_OUTPUT_EXISTS", "refusing to overwrite an existing payload")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    trace: list[dict[str, Any]] = []
    loose_path = root / requested_name
    if loose_path.is_file():
        data = loose_path.read_bytes()
        trace.append({"step": "root1_loose_file_precheck", "result": "hit", "path": str(loose_path)})
        return make_loaded_response(req, root, requested_name, data, output_path, trace, None, None, None, exe_path)
    trace.append({"step": "root1_loose_file_precheck", "result": "miss", "path": str(loose_path)})

    archives, ignored = enumerate_alias_archives(root, req["archive_alias"])
    trace.append(
        {
            "step": "wildcard_enumeration_and_family_grouping",
            "pattern": "data0????.arc",
            "group_rule": "13-byte filename; group_index = byte[5] - '1'; retain requested alias group in OS enumeration order",
            "alias": req["archive_alias"].lower(),
            "group_index": alias_group(req["archive_alias"]),
            "physical_archives": [p.name for p in archives],
            "ignored_matching_files": ignored,
            "special_cases_not_applicable_to_group_0": [
                "IPL pre-appends data02100.arc to group 1",
                "IPL separately appends data03000.arc to group 4",
            ],
        }
    )
    if not archives:
        return blocked(req, "NP_HOST_ARCHIVE_FAMILY_EMPTY", "explicit root yielded no physical archive for the requested alias", trace)

    indexed: list[dict[str, Any]] = []
    for archive_path in archives:
        archive_digest = sha256_file(archive_path)
        archive_size = archive_path.stat().st_size
        command = run_cli(exe_path, ["arc-list", str(archive_path), "--limit", "10000"])
        if command["returncode"] != 0:
            return blocked(
                req,
                "NP_HOST_ARCHIVE_INDEX_UNAVAILABLE",
                f"arc-list failed for {archive_path.name} with exit {command['returncode']}",
                trace + [{"step": "archive_index", "archive": archive_path.name, "command": command}],
            )
        count, rows = parse_arc_list(command["stdout"])
        if count is None or len(rows) < count:
            return blocked(
                req,
                "NP_HOST_ARCHIVE_INDEX_INCOMPLETE",
                f"arc-list returned {len(rows)} parsed rows for a declared {count} entries",
                trace + [{"step": "archive_index", "archive": archive_path.name, "command": command}],
            )
        indexed.append(
            {
                "path": archive_path,
                "sha256": archive_digest,
                "bytes": archive_size,
                "entry_count": count,
                "rows": rows,
                "command": command,
            }
        )
    trace.append(
        {
            "step": "archive_indexes_loaded",
            "archives": [
                {
                    "basename": item["path"].name,
                    "sha256": item["sha256"],
                    "bytes": item["bytes"],
                    "entry_count": item["entry_count"],
                    "arc_list_argv": item["command"]["argv"],
                    "arc_list_returncode": item["command"]["returncode"],
                }
                for item in indexed
            ],
        }
    )

    selected: dict[str, Any] | None = None
    duplicate_member_archive: dict[str, Any] | None = None
    for item in indexed:
        archive_matches = find_member(item["rows"], requested_name)
        if len(archive_matches) > 1:
            duplicate_member_archive = {"archive": item, "matches": archive_matches}
            break
        if archive_matches:
            selected = {"archive": item, "member": archive_matches[0]}
            break
    if duplicate_member_archive is not None:
        return blocked(
            req,
            "NP_HOST_ARCHIVE_MEMBER_DUPLICATE_INDEX_ENTRY",
            "the first matching physical archive has duplicate normalized names within its index; this provider fails closed",
            trace
            + [
                {
                    "step": "member_lookup",
                    "requested_name": requested_name,
                    "normalized_name": requested_name.lower(),
                    "archive": duplicate_member_archive["archive"]["path"].name,
                    "match_count_in_archive": len(duplicate_member_archive["matches"]),
                }
            ],
        )
    if selected is None:
        return blocked(
            req,
            "NP_HOST_ARCHIVE_MEMBER_MISSING",
            "the normalized member name is absent from every indexed archive in this explicit root and alias group",
            trace + [{"step": "member_lookup", "requested_name": requested_name, "normalized_name": requested_name.lower(), "match_count": 0}],
        )
    archive_path = selected["archive"]["path"]
    member = selected["member"]
    trace.append(
        {
            "step": "member_lookup",
            "requested_name": requested_name,
            "normalized_name": requested_name.lower(),
            "match_count": 1,
            "selected_archive": archive_path.name,
            "entry_index": member["entry_index"],
            "entry_name": member["name"],
            "selection_policy": "first member hit in preserved IPL/OS archive-list order",
        }
    )

    read_command = run_cli(
        exe_path,
        [
            "resource-read",
            "--game",
            str(root),
            "--archive",
            archive_path.name,
            "--name",
            requested_name.lower(),
            "--out",
            str(output_path),
        ],
    )
    if read_command["returncode"] != 0 or not output_path.is_file():
        return blocked(
            req,
            "NP_HOST_ARCHIVE_RESOURCE_LOAD_FAILED",
            f"resource-read failed for the indexed member with exit {read_command['returncode']}",
            trace + [{"step": "resource_read", "command": read_command}],
        )
    payload = output_path.read_bytes()
    response = make_loaded_response(
        req,
        root,
        requested_name,
        payload,
        output_path,
        trace + [{"step": "resource_read", "command": read_command}],
        selected["archive"],
        member,
        "archive_member",
        exe_path,
        payload_already_written=True,
    )
    missing_name = "__np_1142_missing_entry_probe__"
    missing_matches = [row for item in indexed for row in find_member(item["rows"], missing_name)]
    response["negative_boundary"] = {
        "requested_name": missing_name,
        "status": "blocked" if not missing_matches else "unexpected_match",
        "code": "NP_HOST_ARCHIVE_MEMBER_MISSING" if not missing_matches else "NP_HOST_NEGATIVE_PROBE_COLLISION",
        "basis": "same explicit-root archive indexes already loaded for the positive request",
        "native_runtime_equivalence": "not_claimed",
        "file_exists_result": None,
        "does_not_claim_native_false": True,
    }
    return response


def make_loaded_response(
    req: dict[str, Any],
    root: Path,
    requested_name: str,
    payload: bytes,
    output_path: Path,
    trace: list[dict[str, Any]],
    archive: dict[str, Any] | None,
    member: dict[str, Any] | None,
    resolution_kind: str | None,
    exe_path: Path,
    payload_already_written: bool = False,
) -> dict[str, Any]:
    if payload_already_written:
        if not output_path.is_file() or output_path.read_bytes() != payload:
            return blocked(req, "NP_HOST_PROVIDER_OUTPUT_MISMATCH", "the archive-reader output changed before validation", trace)
    else:
        if output_path.exists():
            raise ProviderFailure("NP_HOST_PROVIDER_OUTPUT_EXISTS", "refusing to overwrite an existing payload")
        output_path.write_bytes(payload)
    digest = sha256_bytes(payload)
    magic_ok = payload.startswith(V1_MAGIC)
    if not magic_ok:
        return blocked(
            req,
            "NP_HOST_SCRIPT_V1_MAGIC_MISMATCH",
            "loaded member does not start with the pinned BurikoCompiledScriptVer1.00 magic",
            trace + [{"step": "v1_magic", "result": "fail", "bytes_hex": payload[:len(V1_MAGIC)].hex()}],
            payload_path=str(output_path),
            payload_sha256=digest,
            payload_size=len(payload),
        )
    parser = run_cli(exe_path, ["script-info", str(output_path), "--limit", "0"])
    info_match = BCS_INFO.search(parser["stdout"])
    if parser["returncode"] != 0 or info_match is None:
        return blocked(
            req,
            "NP_HOST_SCRIPT_V1_PARSE_FAILED",
            f"script-info did not produce a BCS range (exit {parser['returncode']})",
            trace + [{"step": "script_info_direct_file", "command": parser}],
            payload_path=str(output_path),
            payload_sha256=digest,
            payload_size=len(payload),
        )
    parser_bytes = int(info_match.group(1))
    code_start = int(info_match.group(2), 16)
    code_end = int(info_match.group(3), 16)
    command_count = int(info_match.group(4))
    if parser_bytes != len(payload) or code_start != 0x40 or code_end > len(payload):
        return blocked(
            req,
            "NP_HOST_SCRIPT_V1_CURSOR_INVALID",
            "the direct-file parser result disagrees with the loaded byte length or fixed V1 code-start boundary",
            trace + [{"step": "script_info_direct_file", "command": parser}],
            payload_path=str(output_path),
            payload_sha256=digest,
            payload_size=len(payload),
        )

    response: dict[str, Any] = {
        "schema": "np-explicit-root-f0-host-provider-result/1",
        "status": "loaded",
        "code": "NP_HOST_SCRIPT_MEMBER_LOADED",
        "resolution_scope": "explicit_root_host_provider",
        "native_runtime_equivalence": "not_claimed",
        "original_menu_root_observed": False,
        "profile": req["profile"],
        "event_id": req["event_id"],
        "source_id": req["source_id"],
        "source_sha": req["source_sha"],
        "source_ref": req["source_ref"],
        "source_record": req.get("source_record"),
        "caller_source_offset": req["source_offset"],
        "requested_name": requested_name,
        "archive_alias": req["archive_alias"].lower(),
        "manager_stack_order": req["manager_stack_order"],
        "explicit_root": str(root),
        "loose_file_precheck": "miss",
        "file_exists": True,
        "file_exists_scope": "explicit_root_host_provider_only",
        "native_file_exists_observed": False,
        "native_get_file_size_observed": False,
        "native_load_file_observed": False,
        "size_bytes": len(payload),
        "size_basis": "decoded byte length returned by the pinned archive reader; not an original-process getFileSize return",
        "load_status": "loaded",
        "resolution_kind": resolution_kind,
        "archive": None,
        "member": None,
        "payload_path": str(output_path),
        "payload_sha256": digest,
        "payload_hex": payload.hex(),
        "v1": {
            "magic_ok": True,
            "magic_hex": V1_MAGIC.hex(),
            "code_start": code_start,
            "code_end": code_end,
            "parsed_bytes": parser_bytes,
            "command_count": command_count,
            "parser": "official ethornell-rs script-info direct-file parser",
        },
        "lookup_trace": trace
        + [
            {
                "step": "decoded_size_and_load",
                "method": "ethornell-rs resource-read decoded the exact indexed member; size is the returned byte count",
                "size_bytes": len(payload),
                "sha256": digest,
            },
            {"step": "v1_magic_and_direct_file_parse", "result": "pass", "code_start": code_start, "code_end": code_end},
            {"step": "script_info_direct_file", "command": parser},
        ],
        "tool": {"release": ETHORNELL_RELEASE, "path": str(exe_path), "sha256": ETHORNELL_SHA256},
        "evidence_pins": {
            "archive_alias_member_profile_v3": PROFILE_V3_SHA256,
            "f0_manager_loader_contract_r9": F0_CONTRACT_SHA256,
        },
    }
    if archive is not None and member is not None:
        response["archive"] = {
            "basename": archive["path"].name,
            "sha256": archive["sha256"],
            "bytes": archive["bytes"],
            "entry_count": archive["entry_count"],
            "alias_group_index": alias_group(req["archive_alias"]),
        }
        response["member"] = {
            "entry_index": member["entry_index"],
            "normalized_name": member["name"].lower(),
            "archive_offset": member["archive_offset"],
            "packed_size": member["packed_size"],
            "decoded_size": len(payload),
        }
    return response


def blocked(
    req: dict[str, Any],
    code: str,
    detail: str,
    trace: list[dict[str, Any]],
    **extra: Any,
) -> dict[str, Any]:
    return {
        "schema": "np-explicit-root-f0-host-provider-result/1",
        "status": "blocked",
        "code": code,
        "resolution_scope": "explicit_root_host_provider",
        "native_runtime_equivalence": "not_claimed",
        "original_menu_root_observed": False,
        "request": req,
        "detail": detail,
        "lookup_trace": trace,
        **extra,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Narrow explicit-root provider for the pinned a01_a0 FadeSS F0 request")
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--output-path", required=True, type=Path)
    parser.add_argument("--response-path", required=True, type=Path)
    args = parser.parse_args()
    if args.response_path.exists():
        print("refusing to overwrite response file", file=sys.stderr)
        return 2
    request = json.loads(args.request.read_text(encoding="utf-8"))
    try:
        response = NPResourceAdapterLoadScriptMember(request, output_path=args.output_path)
    except ProviderFailure as exc:
        response = blocked(request, exc.code, exc.detail, [])
    args.response_path.parent.mkdir(parents=True, exist_ok=True)
    args.response_path.write_text(json.dumps(response, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="")
    print(json.dumps({"status": response["status"], "code": response["code"], "size_bytes": response.get("size_bytes"), "payload_sha256": response.get("payload_sha256")}, ensure_ascii=False))
    return 0 if response["status"] == "loaded" else 1


if __name__ == "__main__":
    raise SystemExit(main())
