#!/usr/bin/env python3
"""Export one explicit final read_ok app-config sample to ignored TJS data.

The output contains observed numeric values only.  Window-related values from
the input are exported only as opaque numeric tokens; no real OS HWND/handle is
bound to or implied for the target process.  It does not contain the original
process heap, PE bytes, scripts, or captured assets.

The generated file must be loaded before k09_system_app_config_install.tjs and
defines:

    global.K09SystemAppConfigObservedData = %[ ... ];
"""

from __future__ import annotations

import argparse
import json
import os
import tempfile
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


# Structural metadata only.  Values come exclusively from the JSON input.
EXPECTED_FIELDS: Dict[str, Tuple[int, int]] = {
    "main_window_150_dword": (0x0150, 4),
    "dda_byte": (0x0DDA, 1),
    "ddd_byte": (0x0DDD, 1),
    "e47_byte": (0x0E47, 1),
    "e48_word": (0x0E48, 2),
    "e4a_byte": (0x0E4A, 1),
    "secondary_window_e54_dword": (0x0E54, 4),
    "e6c_dword_menu": (0x0E6C, 4),
    "efd_byte": (0x0EFD, 1),
    "eff_byte": (0x0EFF, 1),
    "f01_byte": (0x0F01, 1),
    "f03_word": (0x0F03, 2),
    "f06_byte": (0x0F06, 1),
    "fd0_byte": (0x0FD0, 1),
    "fd1_byte": (0x0FD1, 1),
    "fd2_byte": (0x0FD2, 1),
    "fd3_byte": (0x0FD3, 1),
    "fd4_byte": (0x0FD4, 1),
    "fdc_byte": (0x0FDC, 1),
}

TYPE_WIDTH = {"byte": 1, "word": 2, "dword": 4}
GLOBAL_APP_ADDRESS = 0x530C94
GLOBAL_CONFIG_ADDRESS = 0x529E70
FIELD_COUNT = len(EXPECTED_FIELDS)


class ExportError(ValueError):
    pass


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _int_value(obj: Dict[str, Any], key: str, context: str) -> int:
    value = obj.get(key)
    if not _is_int(value):
        raise ExportError(f"{context}: {key} must be an integer")
    return int(value)


def _read_ok(value: Any, context: str) -> None:
    if value is not True:
        raise ExportError(f"{context}: read_ok is not explicitly true")


def _field_map(sample: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    fields = sample.get("fields")
    return fields if isinstance(fields, dict) else None


def _sample_has_all_read_ok_fields(sample: Dict[str, Any]) -> bool:
    fields = _field_map(sample)
    if fields is None:
        return False
    for name in EXPECTED_FIELDS:
        entry = fields.get(name)
        if not isinstance(entry, dict) or entry.get("read_ok") is not True:
            return False
    return True


def _iter_samples(root: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    # Preserve chronological order.  A root snapshot with fields is considered
    # the final aggregate and is placed last.
    for key in ("last_read_ok_sample", "final_read_ok_sample"):
        item = root.get(key)
        if isinstance(item, dict):
            yield item

    for key in ("samples", "observations", "field_samples"):
        items = root.get(key)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    yield item

    if isinstance(root.get("fields"), dict):
        yield root


def select_final_read_ok_sample(root: Dict[str, Any]) -> Dict[str, Any]:
    candidates = list(_iter_samples(root))
    for sample in reversed(candidates):
        if _sample_has_all_read_ok_fields(sample):
            return sample
    raise ExportError(
        "no explicit final sample has all 19 expected fields with read_ok=true"
    )


def _meta_value(sample: Dict[str, Any], root: Dict[str, Any], key: str) -> Any:
    if key in sample:
        return sample.get(key)
    return root.get(key)


def _extract_global(
    sample: Dict[str, Any],
    root: Dict[str, Any],
    key: str,
    expected_address: int,
    expected_width: int,
) -> Tuple[int, int]:
    entry = _meta_value(sample, root, key)
    if not isinstance(entry, dict):
        raise ExportError(f"missing {key} object")
    _read_ok(entry.get("read_ok"), key)
    address = entry.get("address_u32", entry.get("va_u32"))
    if not _is_int(address):
        raise ExportError(f"{key}: address_u32/va_u32 must be an integer")
    width = _int_value(entry, "width", key)
    value = _int_value(entry, "value", key)
    if int(address) != expected_address:
        raise ExportError(
            f"{key}: address {address!r} != {expected_address:#x}"
        )
    if width != expected_width:
        raise ExportError(f"{key}: width {width} != {expected_width}")
    if value < 0 or value >= (1 << (8 * width)):
        raise ExportError(f"{key}: value does not fit width {width}")
    return int(address), int(value)


def _observations_value(root: Dict[str, Any], sample: Dict[str, Any]) -> int:
    value = root.get("observations", sample.get("observations"))
    if _is_int(value) and value > 0:
        return int(value)
    if isinstance(value, list) and value:
        return len(value)
    # A selected explicit sample is itself one observation.
    return 1


def build_numeric_payload(root: Dict[str, Any]) -> Dict[str, Any]:
    if not isinstance(root, dict):
        raise ExportError("input root must be a JSON object")
    sample = select_final_read_ok_sample(root)
    fields = _field_map(sample)
    if fields is None:
        raise ExportError("selected sample has no fields object")

    app_pointer = _int_value
    app_pointer_value = _meta_value(sample, root, "app_pointer")
    if not _is_int(app_pointer_value) or int(app_pointer_value) <= 0:
        raise ExportError("app_pointer must be a positive integer")
    app_pointer = int(app_pointer_value)

    exported_fields: List[Tuple[int, int, int, int]] = []
    for name, (expected_offset, expected_width) in EXPECTED_FIELDS.items():
        entry = fields.get(name)
        if not isinstance(entry, dict):
            raise ExportError(f"missing expected field {name}")
        _read_ok(entry.get("read_ok"), name)
        offset = _int_value(entry, "offset", name)
        width = _int_value(entry, "width", name)
        value = _int_value(entry, "value", name)
        address = entry.get("address_u32", entry.get("address"))
        if not _is_int(address):
            raise ExportError(f"{name}: address_u32 must be an integer")
        if "type" in entry and entry.get("type") in TYPE_WIDTH:
            if TYPE_WIDTH[entry["type"]] != width:
                raise ExportError(f"{name}: type and width disagree")
        if offset != expected_offset:
            raise ExportError(
                f"{name}: offset {offset:#x} != expected {expected_offset:#x}"
            )
        if width != expected_width:
            raise ExportError(f"{name}: width {width} != {expected_width}")
        expected_address = (app_pointer + offset) & 0xFFFFFFFF
        if int(address) != expected_address:
            raise ExportError(
                f"{name}: address {address!r} != app_pointer+offset {expected_address:#x}"
            )
        if value < 0 or value >= (1 << (8 * width)):
            raise ExportError(f"{name}: value does not fit width {width}")
        exported_fields.append((int(address), offset, width, int(value)))

    if len(exported_fields) != FIELD_COUNT:
        raise ExportError("internal field-count mismatch")
    # Reject accidental extra read_ok fields: this export is explicitly the
    # observed 19-field subset, not a page snapshot.
    extra = [
        name
        for name, entry in fields.items()
        if isinstance(entry, dict)
        and entry.get("read_ok") is True
        and name not in EXPECTED_FIELDS
    ]
    if extra:
        raise ExportError("unexpected read_ok fields: " + ",".join(sorted(extra)))

    _ga_addr, ga_value = _extract_global(
        sample, root, "global_530c94", GLOBAL_APP_ADDRESS, 4
    )
    if ga_value != app_pointer:
        raise ExportError("global_530c94 value does not match app_pointer")
    gc_addr, gc_value = _extract_global(
        sample, root, "global_529e70", GLOBAL_CONFIG_ADDRESS, 2
    )

    exported_fields.sort(key=lambda row: row[1])
    return {
        "observations": _observations_value(root, sample),
        "field_count": FIELD_COUNT,
        "app_pointer": app_pointer,
        "fields": exported_fields,
        "global_app": (GLOBAL_APP_ADDRESS, 4, ga_value),
        "global_config": (gc_addr, 2, gc_value),
    }


def render_tjs(payload: Dict[str, Any]) -> str:
    rows: Sequence[Tuple[int, int, int, int]] = payload["fields"]
    field_lines = "\n".join(
        "        [%d, %d, %d, %d]," % row for row in rows
    ).rstrip(",")
    ga = payload["global_app"]
    gc = payload["global_config"]
    return (
        "// generated by export_r_system_app_config_data.py\n"
        "// ignored local artifact: numeric observed state only; do not commit\n"
        "var K09SystemAppConfigObservedData = %%[\n"
        "    schema_version:1,\n"
        "    observations:%d,\n"
        "    field_count:%d,\n"
        "    app_pointer:%d,\n"
        "    fields:[\n%s\n    ],\n"
        "    global_app:[%d, %d, %d],\n"
        "    global_config:[%d, %d, %d]\n"
        "];\n"
    ) % (
        int(payload["observations"]),
        int(payload["field_count"]),
        int(payload["app_pointer"]),
        field_lines,
        int(ga[0]), int(ga[1]), int(ga[2]),
        int(gc[0]), int(gc[1]), int(gc[2]),
    )


def atomic_write_text(path: str, text: str) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix="k09_system_app_config_", suffix=".tmp", dir=directory)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input",
        help="provider-safe facts input, e.g. system-app-config-provider-safe-facts.json",
    )
    parser.add_argument(
        "--out",
        default=os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "system_app_config_observed_data.generated.tjs",
        ),
        help="ignored generated TJS path",
    )
    args = parser.parse_args(argv)

    try:
        with open(args.input, "r", encoding="utf-8") as handle:
            root = json.load(handle)
        payload = build_numeric_payload(root)
        text = render_tjs(payload)
        atomic_write_text(args.out, text)
    except (OSError, json.JSONDecodeError, ExportError) as exc:
        parser.exit(2, f"export_r_system_app_config_data: {exc}\n")

    print(
        "wrote %s: fields=%d observations=%d app_pointer=%d"
        % (
            args.out,
            int(payload["field_count"]),
            int(payload["observations"]),
            int(payload["app_pointer"]),
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
