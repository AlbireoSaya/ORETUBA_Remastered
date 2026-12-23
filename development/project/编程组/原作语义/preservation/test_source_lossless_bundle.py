#!/usr/bin/env python3
"""End-to-end tests for the local lossless source bundle tool.

These tests invoke the delivered production module, not a shadow parser.  They
are candidate tests and are intentionally not executed by the editor role.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import source_lossless_bundle as slb  # noqa: E402  (deliberate local production import)


try:
    WORKSPACE = slb.find_workspace(HERE)
except Exception:
    WORKSPACE = None

TOOL = HERE / "source_lossless_bundle.py"
SOURCE_IR = (
    WORKSPACE
    / "工程"
    / "我们没有翅膀——格雷塔迦露德与柳木原"
    / "编程组"
    / "原作语义"
    / "source_ir.py"
    if WORKSPACE is not None
    else None
)
OTV_BLOCKS = (
    WORKSPACE
    / "工程"
    / "我们没有翅膀——格雷塔迦露德与柳木原"
    / "编程组"
    / "工具"
    / "otv_lossless_blocks.py"
    if WORKSPACE is not None
    else None
)


class SourceLosslessBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if WORKSPACE is None:
            raise unittest.SkipTest("workspace marker not found")
        cls.workspace = WORKSPACE

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory(
            prefix=".source-lossless-unittest-", dir=str(self.workspace)
        )
        self.root = Path(self._temporary.name)
        self.input = self.root / "input"
        self.input.mkdir()

    def tearDown(self) -> None:
        self._temporary.cleanup()

    def _write(self, relative: str, data: bytes) -> None:
        target = slb._join_rel(self.input, relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    def _snapshot(self, root: Path) -> tuple[set[str], dict[str, bytes]]:
        directories: set[str] = set()
        files: dict[str, bytes] = {}
        for directory, dirnames, filenames in os.walk(root, followlinks=False):
            dirnames.sort()
            filenames.sort()
            relative_dir = Path(directory).relative_to(root).as_posix()
            if relative_dir != ".":
                directories.add(relative_dir)
            for name in filenames:
                path = Path(directory) / name
                self.assertFalse(path.is_symlink(), f"unexpected symlink: {path}")
                files[path.relative_to(root).as_posix()] = path.read_bytes()
        return directories, files

    def _capture_minimal(self) -> Path:
        self._write("one.ot", b"SOB0\x00\x01\xff-tail")
        bundle = self.root / "bundle"
        slb.capture_bundle(self.input, bundle, workspace_root=self.workspace)
        slb.verify_bundle(bundle, workspace_root=self.workspace)
        return bundle

    @staticmethod
    def _valid_sob0_one_instruction() -> bytes:
        # Six empty relocation tables; one width-one opcode word (0) in code.
        tables = struct.pack("<6I", 0, 0, 0, 0, 0, 0)
        body = struct.pack("<II", 4, 4) + struct.pack("<I", 0)
        return b"SOB0" + struct.pack("<I", len(tables)) + tables + body

    def test_exact_roundtrip_all_hints_dedup_bom_nonutf_and_empty_dirs(self) -> None:
        duplicate = b"\xff\xfePSV" + bytes(range(32)) + b"unreferenced-tail"
        files = {
            "alpha.ot": b"SOB0\x00unknown-tail\xff",
            "nested/beta.ota": b"\xef\xbb\xbf" + "日本語".encode("utf-8") + b"\r\n",
            "nested/gamma.OTV": b"[Scene]\r\n{\r\n}\r\n",
            "nonutf.otr": b"\x80\x81\xfe\xff" + bytes(range(200, 220)),
            "dup-one.bin": duplicate,
            "dup-two.bin": duplicate,
            "empty.bin": b"",
        }
        for relative, data in files.items():
            self._write(relative, data)
        (self.input / "empty-dir").mkdir()
        (self.input / "nested" / "inner-empty").mkdir()

        before_directories, before_files = self._snapshot(self.input)
        bundle = self.root / "bundle"
        capture = slb.capture_bundle(self.input, bundle, workspace_root=self.workspace)
        after_directories, after_files = self._snapshot(self.input)
        self.assertEqual((before_directories, before_files), (after_directories, after_files))

        verified = slb.verify_bundle(bundle, workspace_root=self.workspace)
        manifest = verified["manifest"]
        self.assertEqual(capture["counts"]["file_count"], len(files))
        self.assertEqual(manifest["counts"]["directory_count"], len(before_directories))
        self.assertEqual(manifest["counts"]["unique_blob_count"], 6)
        self.assertFalse(manifest["bundle_contract"]["semantic_fidelity_claimed"])
        self.assertFalse(manifest["bundle_contract"]["format_compatibility_assumed"])

        by_path = {entry["path"]: entry for entry in manifest["entries"]}
        self.assertEqual(by_path["alpha.ot"]["format_hint"], "OT")
        self.assertEqual(by_path["nested/beta.ota"]["format_hint"], "OTA")
        self.assertEqual(by_path["nested/gamma.OTV"]["format_hint"], "OTV")
        self.assertEqual(by_path["nonutf.otr"]["format_hint"], "OTR")
        self.assertEqual(by_path["dup-one.bin"]["format_hint"], "UNKNOWN")
        for relative, payload in files.items():
            self.assertEqual(by_path[relative]["sha256"], slb.sha256_bytes(payload))
            self.assertEqual(by_path[relative]["size"], len(payload))
            self.assertEqual(by_path[relative]["source_version"]["status"], "unresolved")

        manifest_raw = (bundle / slb.MANIFEST_NAME).read_text(encoding="utf-8")
        self.assertNotIn(str(self.input.resolve()), manifest_raw)

        restored = self.root / "restored"
        slb.restore_bundle(bundle, restored, workspace_root=self.workspace)
        restored_directories, restored_files = self._snapshot(restored)
        self.assertEqual(restored_directories, before_directories)
        self.assertEqual(restored_files, before_files)
        self.assertTrue(restored_files["nested/beta.ota"].startswith(b"\xef\xbb\xbf"))
        self.assertEqual(restored_files["nonutf.otr"], files["nonutf.otr"])

    def test_verifier_rejects_extra_file_and_tampered_blob(self) -> None:
        bundle = self._capture_minimal()
        extra = bundle / "extra.bin"
        extra.write_bytes(b"extra")
        try:
            with self.assertRaises(slb.BundleIntegrityError):
                slb.verify_bundle(bundle, workspace_root=self.workspace)
        finally:
            extra.unlink()

        blob_files = [path for path in (bundle / "blobs").rglob("*") if path.is_file()]
        self.assertEqual(len(blob_files), 1)
        blob_files[0].write_bytes(blob_files[0].read_bytes() + b"\x00")
        with self.assertRaises(slb.BundleIntegrityError):
            slb.verify_bundle(bundle, workspace_root=self.workspace)

    def test_relative_path_and_collision_rules(self) -> None:
        bad_paths = [
            "", ".", "..", "../escape", "/absolute", "C:/drive", "a\\b",
            "a//b", "a/./b", "a/../b", "CON", "LPT1.txt", "trailing.",
            "trailing ", "a:b",
        ]
        for bad in bad_paths:
            with self.subTest(path=bad):
                with self.assertRaises(slb.UnsafePathError):
                    slb.validate_relative_path(bad)

        with self.assertRaises(slb.UnsafePathError):
            slb.validate_entry_paths([{"path": "One"}, {"path": "one"}], [])
        with self.assertRaises(slb.UnsafePathError):
            slb.validate_entry_paths([{"path": "dir"}], ["Dir"])
        with self.assertRaises(slb.UnsafePathError):
            slb.validate_entry_paths([{"path": "a"}, {"path": "a/b"}], [])

    def test_restore_rejects_existing_output_without_overwrite(self) -> None:
        bundle = self._capture_minimal()
        existing = self.root / "existing"
        existing.mkdir()
        sentinel = existing / "sentinel.bin"
        sentinel.write_bytes(b"preserve-me")
        with self.assertRaises(slb.BundleError):
            slb.restore_bundle(bundle, existing, workspace_root=self.workspace)
        self.assertEqual(sentinel.read_bytes(), b"preserve-me")

    def test_cli_self_test(self) -> None:
        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        completed = subprocess.run(
            [sys.executable, str(TOOL), "--self-test", "--workspace-root", str(self.workspace)],
            cwd=str(self.workspace),
            env=environment,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertIn("SELF-TEST OK", completed.stdout)

    def test_optional_source_ir_adapter_uses_canonical_parser(self) -> None:
        if SOURCE_IR is None or not SOURCE_IR.is_file():
            self.skipTest("canonical source_ir.py is not present")
        payload = self._valid_sob0_one_instruction()
        self._write("fixture.ot", payload)
        bundle = self.root / "bundle-source-ir"
        slb.capture_bundle(
            self.input,
            bundle,
            workspace_root=self.workspace,
            source_ir_module=SOURCE_IR,
        )
        verified = slb.verify_bundle(bundle, workspace_root=self.workspace)
        entry = next(item for item in verified["manifest"]["entries"] if item["path"] == "fixture.ot")
        summaries = [item for item in entry["analysis"] if item["provider"] == "source_ir"]
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["status"], "parsed_static_summary")
        self.assertEqual(summaries[0]["magic"], "SOB0")
        self.assertEqual(summaries[0]["instruction_count"], 1)
        self.assertEqual(entry["sha256"], slb.sha256_bytes(payload))

        restored = self.root / "restored-source-ir"
        slb.restore_bundle(bundle, restored, workspace_root=self.workspace)
        self.assertEqual((restored / "fixture.ot").read_bytes(), payload)

    def test_optional_otv_adapter_uses_canonical_blocks_parser(self) -> None:
        if OTV_BLOCKS is None or not OTV_BLOCKS.is_file():
            self.skipTest("canonical otv_lossless_blocks.py is not present")
        payload = b"[Scene]\r\n{\r\n:name Alice\r\n}\r\n"
        self._write("dialogue.otv", payload)
        bundle = self.root / "bundle-otv"
        slb.capture_bundle(
            self.input,
            bundle,
            workspace_root=self.workspace,
            otv_lossless_module=OTV_BLOCKS,
        )
        verified = slb.verify_bundle(bundle, workspace_root=self.workspace)
        entry = next(item for item in verified["manifest"]["entries"] if item["path"] == "dialogue.otv")
        summaries = [item for item in entry["analysis"] if item["provider"] == "otv_lossless"]
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["status"], "lossless_structure_scanned")
        self.assertEqual(summaries[0]["node_count"], 1)
        self.assertEqual(entry["sha256"], slb.sha256_bytes(payload))


if __name__ == "__main__":
    unittest.main(verbosity=2)
