#!/usr/bin/env python3
'''Dedicated tests for explicitly opted-in borrowed output.

All source IR, workspaces, and link targets are synthetic and live under a
workspace-local temporary directory.  The real D: borrowed root is never
written; when present on Windows it is only stat-ed read-only.
'''
from __future__ import annotations

import hashlib
import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import stat as stat_module
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = Path(__file__).resolve().parent
PRODUCTION_DIR = HERE.parent.parent / '08-ir-call-traceability' / 'out'
if str(PRODUCTION_DIR) not in sys.path:
    sys.path.insert(0, str(PRODUCTION_DIR))

import ir_call_traceability as trace  # noqa: E402

SOURCE_SCHEMA = 'lucifen-source-ir/1'
DEFAULT_BORROWED_OUTPUT_ROOT = Path('D:/E盘暂存/codex借用')
_MODULE_BORROWED_OUTPUT_ROOT = trace.BORROWED_OUTPUT_ROOT


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n',
                    encoding='utf-8')


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open('w', encoding='utf-8', newline='\n') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True,
                                    separators=(',', ':')) + '\n')


def _read_jsonl(path: Path) -> list[dict]:
    with path.open('r', encoding='utf-8') as stream:
        return [json.loads(line) for line in stream if line.strip()]


def build_minimal_fixture(ir_dir: Path) -> dict[str, str]:
    ir_dir.mkdir(parents=True, exist_ok=True)
    exe_sha = _sha('borrowed output synthetic exe')
    module_sha = _sha('borrowed output synthetic module')
    header = 0x20
    code_bytes = 0x0C
    data_bytes = 0x04
    proc_id = 'main.sob@00000000'
    rows = [
        {
            'schema': SOURCE_SCHEMA,
            'source': 'synthetic',
            'exe_sha256': exe_sha,
            'module_sha256': module_sha,
            'module': 'main.sob',
            'codeoffset': 0x00,
            'fileoffset': header,
            'end_codeoffset': 0x08,
            'op': 2,
            'raw_operands': [0],
            'operands': [
                {
                    'codeoffset': 0x04,
                    'fileoffset': header + 0x04,
                    'raw': 0,
                    'relocations': [],
                    'expected_class': 'I',
                    'class_status': 'spec_matches',
                },
            ],
            'decode_status': 'decoded',
            'semantic_status': 'vm_spec_only_performance_unresolved',
            'evidence': 'synthetic fixture only',
            'control_targets': [],
            'unresolved_control_slots': [],
            'procedures': [proc_id],
            'reachability_bucket': 'static_reachable',
            'block_id': 'main.sob:block@00000000',
        },
        {
            'schema': SOURCE_SCHEMA,
            'source': 'synthetic',
            'exe_sha256': exe_sha,
            'module_sha256': module_sha,
            'module': 'main.sob',
            'codeoffset': 0x08,
            'fileoffset': header + 0x08,
            'end_codeoffset': 0x0C,
            'op': 0,
            'raw_operands': [],
            'operands': [],
            'decode_status': 'decoded',
            'semantic_status': 'vm_spec_only_performance_unresolved',
            'evidence': 'synthetic fixture only',
            'control_targets': [],
            'unresolved_control_slots': [],
            'procedures': [],
            'reachability_bucket': 'static_unreachable',
            'block_id': 'main.sob:block@00000008',
        },
    ]

    _write_json(ir_dir / 'metadata.json', {
        'schema': SOURCE_SCHEMA,
        'source': 'synthetic',
        'exe_sha256': exe_sha,
        'status': 'decoded_static_only',
    })
    _write_json(ir_dir / 'manifest.json', {
        'schema': SOURCE_SCHEMA,
        'source': 'synthetic',
        'files': [
            {
                'module': 'main.sob',
                'sha256': module_sha,
                'bytes': header + code_bytes + data_bytes,
                'status': 'container_decoded',
                'header_bytes': header,
                'code_bytes': code_bytes,
                # Canonical source_ir.py: data_bytes = m['se'] (code + data).
                'data_bytes': code_bytes + data_bytes,
                'table_counts': [0, 0, 0, 0, 0, 0],
            },
        ],
    })
    _write_json(ir_dir / 'registration.json', {
        'exe_sha256': exe_sha,
        'exe_bytes': 0x1000,
        'evidence_level': 'synthetic_static_vector_not_runtime',
        'registration_count': 0,
        'unique_handlers': 0,
        'vector': [],
    })
    _write_json(ir_dir / 'procedures.json', {
        'schema': SOURCE_SCHEMA,
        'procedures': [
            {
                'id': proc_id,
                'module': 'main.sob',
                'codeoffset': 0,
                'instruction_count': 2,
                'unresolved_control_slots': 0,
                'closure_status': 'synthetic',
                'evidence_level': 'synthetic',
            },
        ],
    })
    _write_json(ir_dir / 'exceptions.json', {
        'exceptions': [],
        'noncontainers': [],
        'filtered': [],
    })
    _write_jsonl(ir_dir / 'instructions.jsonl', rows)
    _write_jsonl(ir_dir / 'relocations.jsonl', [])
    return {'exe_sha': exe_sha, 'module_sha': module_sha}


class BorrowedOutputTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix='.ir-trace-borrow-', dir=str(HERE))
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.workspace = self.root / 'Galgame'
        (self.workspace / '工程').mkdir(parents=True)
        (self.workspace / 'AGENTS.md').write_text('# synthetic workspace\n', encoding='utf-8')
        self.ir = self.workspace / '子代理工作区' / 'ir'
        self.facts = build_minimal_fixture(self.ir)
        self.borrowed_root = self.root / 'borrowed' / 'codex借用'
        self.borrowed_root.mkdir(parents=True)
        self._root_patch = mock.patch.object(trace, 'BORROWED_OUTPUT_ROOT',
                                             self.borrowed_root)
        self._root_patch.start()
        self.addCleanup(self._root_patch.stop)
        self.task_root = self.borrowed_root / trace.BORROWED_OUTPUT_TASK_SUBDIR

    def _export(self, out: Path, *, allow: bool = True) -> dict:
        return trace.export_ir_trace(self.ir, out, workspace=self.workspace,
                                     allow_borrowed_output=allow)

    def test_borrowed_output_requires_explicit_opt_in(self) -> None:
        out = self.task_root / 'trace'
        with self.assertRaisesRegex(trace.TraceError, 'allow-borrowed-output'):
            self._export(out, allow=False)
        self.assertFalse(out.exists())
        self.assertFalse(self.task_root.exists())

    def test_borrowed_output_allowed_below_exact_task_root(self) -> None:
        out = self.task_root / 'trace-ok'
        summary = self._export(out)
        self.assertEqual(2, summary['instructions']['total'])
        self.assertEqual(0, summary['graph']['edges'])
        self.assertEqual(0, summary['unresolved']['records'])
        self.assertTrue(out.is_relative_to(self.task_root))
        self.assertFalse(out.is_relative_to(self.workspace))
        self.assertEqual(
            {'native_registrations.jsonl', 'summary.json', 'trace_edges.jsonl',
             'trace_nodes.jsonl', 'trace_relocations.jsonl', 'trace_unresolved.jsonl'},
            {path.name for path in out.iterdir()})
        nodes = _read_jsonl(out / 'trace_nodes.jsonl')
        self.assertEqual(2, len(nodes))
        for node in nodes:
            self.assertFalse(node['address_used_as_identity'])
            self.assertEqual('forbidden', node['cross_version_merge'])

    def test_rejects_borrowed_root_task_root_and_unrelated_paths(self) -> None:
        invalid = (
            (self.borrowed_root, 'authorized borrowed root itself'),
            (self.task_root, 'borrowed task root itself'),
            (self.borrowed_root / 'other-task' / 'trace', 'must be below'),
            (self.root / 'unrelated' / 'trace', 'must be below'),
            (Path('D:/other/codex借用/trace'), None),
            (Path('C:/ir-trace-output'), None),
        )
        for out, message in invalid:
            with self.subTest(out=str(out)):
                if message is None:
                    with self.assertRaises(trace.TraceError):
                        self._export(out)
                else:
                    with self.assertRaisesRegex(trace.TraceError, message):
                        self._export(out)
        self.assertFalse(self.task_root.exists())

    def _create_directory_link(self, link: Path, target: Path) -> None:
        try:
            link.symlink_to(target, target_is_directory=True)
            return
        except OSError as symlink_error:
            if link.is_symlink():
                link.unlink()
            if os.name != 'nt':
                self.skipTest(f'directory symlink unavailable: {symlink_error}')
        completed = subprocess.run(
            ['cmd', '/c', 'mklink', '/J', os.fspath(link), os.fspath(target)],
            capture_output=True, text=True, check=False)
        if completed.returncode != 0:
            self.skipTest(f'junction creation unavailable: {completed.stderr.strip()}')

    def test_rejects_junction_or_symlink_escape(self) -> None:
        self.task_root.mkdir(parents=True, exist_ok=True)
        outside = self.root / 'outside'
        outside.mkdir()
        link = self.task_root / 'escape'
        self._create_directory_link(link, outside)
        out = link / 'trace'
        with self.assertRaisesRegex(trace.TraceError, 'junction/reparse|escapes'):
            self._export(out)
        self.assertFalse((outside / 'trace').exists())

    def test_cli_requires_flag_and_accepts_borrowed_output(self) -> None:
        self.assertEqual(self.workspace, trace.resolve_workspace(start=self.ir))
        out_without = self.task_root / 'without-flag'
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            status = trace.main([
                '--input', str(self.ir),
                '--out', str(out_without),
                '--workspace', str(self.workspace),
            ])
        self.assertEqual(2, status)
        self.assertFalse(out_without.exists())

        out_with = self.task_root / 'with-flag'
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            status = trace.main([
                '--input', str(self.ir),
                '--out', str(out_with),
                '--workspace', str(self.workspace),
                '--allow-borrowed-output',
            ])
        self.assertEqual(0, status)
        self.assertTrue((out_with / 'summary.json').is_file())
        self.assertIn('instructions', stdout.getvalue())

    def test_default_borrowed_root_is_exact_and_read_only(self) -> None:
        self.assertEqual(DEFAULT_BORROWED_OUTPUT_ROOT.as_posix(),
                         _MODULE_BORROWED_OUTPUT_ROOT.as_posix())
        self.assertEqual('33-ir-trace-borrowed-output',
                         trace.BORROWED_OUTPUT_TASK_SUBDIR)
        if os.name == 'nt' and _MODULE_BORROWED_OUTPUT_ROOT.is_dir():
            info = _MODULE_BORROWED_OUTPUT_ROOT.stat()
            self.assertTrue(stat_module.S_ISDIR(info.st_mode))
            marker = (_MODULE_BORROWED_OUTPUT_ROOT /
                      trace.BORROWED_OUTPUT_TASK_SUBDIR /
                      '.editor-easy-must-not-create')
            self.assertFalse(marker.exists())

    def test_workspace_output_behavior_unchanged(self) -> None:
        out = self.workspace / 'proof' / 'normal'
        summary = trace.export_ir_trace(self.ir, out, workspace=self.workspace)
        self.assertEqual(2, summary['instructions']['total'])
        self.assertTrue(out.is_relative_to(self.workspace))
        self.assertIn('summary.json', {path.name for path in out.iterdir()})
        self.assertFalse(self.task_root.exists())

    def test_borrowed_output_is_fresh_only_and_not_relocated_or_cleaned(self) -> None:
        out = self.task_root / 'fresh'
        self._export(out)
        before = (out / 'summary.json').read_bytes()
        with self.assertRaises(trace.TraceError):
            self._export(out)
        self.assertEqual(before, (out / 'summary.json').read_bytes())
        self.assertFalse((self.workspace / out.name).exists())
        self.assertEqual([], list(self.task_root.glob(f'.{out.name}.stage-*')))


if __name__ == '__main__':
    unittest.main(verbosity=2)
