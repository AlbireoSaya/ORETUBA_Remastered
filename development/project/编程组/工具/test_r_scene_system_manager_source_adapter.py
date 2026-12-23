#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# test_r_scene_system_manager_source_adapter.py
# One-command private-desktop dual-architecture self-check for
# RR/r_scene_system_manager_source_adapter.tjs.
#
# Reuses the mature manager runner (r_lpk_reader_verify + private desktop) and
# only replaces its module/fixture set with the adapter + production resource +
# frozen manager.  The adapter is copied under MODULE_NAME so the existing
# startup template loads it first; the resource and manager are copied from RR
# as ordinary prelude modules.

import argparse
import hashlib
import importlib.util
import json
import sys
import time
import traceback
from pathlib import Path

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
PROGRAM = ('工程', PROJECT, '编程组')
RR = PROGRAM + ('原作忠实层', 'R')
MANAGER_RUNNER = PROGRAM + ('工具', 'test_r_scene_system_manager_native.py')
BASE_TOOL = PROGRAM + ('工具', 'r_lpk_reader_verify.py')
PRIVATE_TOOL = PROGRAM + ('工具', 'r_private_desktop_process.py')
KRRKZ = ('工具', 'krkrz', 'krkrz_20171225')
ADAPTER_NAME = 'r_scene_system_manager_source_adapter.tjs'
MANAGER_NAME = 'r_scene_system_manager_native.tjs'
RESOURCE_NAME = 'r_scene_system_resource_native.tjs'
FIXTURE_NAME = 'source_adapter_fixture.tjs'
CASE_IDS_NAME = 'case_ids.json'
EXPECTED_MANAGER_SHA256 = '2e5b1d07136ed4ba0ea8d4ebb003d5f691bb0d533387f143f35eec2496cc0b9b'
EXPECTED_RESOURCE_SHA256 = '67bb1bd943fa13fa3fae786161cadba49d348cbeca6a875b5c8bdb8c81fc21bd'
MEMORY_MODULES = (
    'r_memory_access.tjs',
    'r_memory_region.tjs',
    'r_memory_create.tjs',
    'r_memory_read.tjs',
    'r_memory_find.tjs',
    'r_memory_write8.tjs',
    'r_memory_write32.tjs',
)
PRELUDE_MODULES = (
    'r_scene_product_low_control.tjs',
    'r_scene_elg_resolver.tjs',
    RESOURCE_NAME,
    MANAGER_NAME,
)


def load_module(path, name):
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError('cannot load %s' % path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def find_workspace():
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise RuntimeError('workspace root not found above %s' % here)


def canonical_sha256(path):
    data = Path(path).read_bytes().replace(b'\r\n', b'\n')
    return hashlib.sha256(data).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description='manager source adapter self-check')
    parser.add_argument('--out', required=True, help='fresh absolute run directory')
    parser.add_argument('--adapter', default=None)
    parser.add_argument('--fixture', default=None)
    parser.add_argument('--case-ids-json', default=None)
    parser.add_argument('--engine32', default=None)
    parser.add_argument('--engine64', default=None)
    args = parser.parse_args(argv)

    summary = {'schema': 'r_scene_system_manager_source_adapter_selfcheck/1',
               'passed': False, 'failures': [], 'arches': {}}
    try:
        if not sys.platform.startswith('win'):
            raise RuntimeError('Windows required')
        root = find_workspace()
        base = load_module(root.joinpath(*BASE_TOOL), '_sa_base')
        runner = load_module(root.joinpath(*MANAGER_RUNNER), '_sa_runner')
        private = load_module(root.joinpath(*PRIVATE_TOOL), '_sa_private')
        runner.BASE = base
        runner.RUN_PRIVATE = private.run_private
        runner.RUN_PRIVATE_ERROR = None

        adapter = Path(args.adapter) if args.adapter else root.joinpath(*RR, ADAPTER_NAME)
        fixture = Path(args.fixture) if args.fixture else root.joinpath(
            '子代理工作区', 'ISSUE-20261011-02', 'dispatch-20261031-node5-manager-source',
            FIXTURE_NAME)
        case_ids_path = Path(args.case_ids_json) if args.case_ids_json else fixture.parent.joinpath(
            CASE_IDS_NAME)
        manager = root.joinpath(*RR, MANAGER_NAME)
        resource = root.joinpath(*RR, RESOURCE_NAME)
        engine32 = Path(args.engine32) if args.engine32 else root.joinpath(*KRRKZ, 'tvpwin32.exe')
        engine64 = Path(args.engine64) if args.engine64 else root.joinpath(*KRRKZ, 'tvpwin64.exe')
        for path in (adapter, fixture, case_ids_path, manager, resource, engine32, engine64):
            if not path.is_file():
                raise RuntimeError('missing required file: %s' % path)
            if not base.is_inside(path.resolve(), root):
                raise RuntimeError('input outside workspace: %s' % path)

        summary['adapter_sha256'] = canonical_sha256(adapter)
        summary['fixture_sha256'] = canonical_sha256(fixture)
        summary['case_ids_sha256'] = canonical_sha256(case_ids_path)
        summary['manager_sha256'] = canonical_sha256(manager)
        summary['resource_sha256'] = canonical_sha256(resource)
        summary['manager_expected_sha256'] = EXPECTED_MANAGER_SHA256
        summary['resource_expected_sha256'] = EXPECTED_RESOURCE_SHA256
        summary['base_tool_sha256'] = base.sha256_file(root.joinpath(*BASE_TOOL))
        summary['runner_sha256'] = base.sha256_file(root.joinpath(*MANAGER_RUNNER))
        if summary['manager_sha256'] != EXPECTED_MANAGER_SHA256:
            raise RuntimeError('frozen manager canonical sha256 mismatch: %s'
                               % summary['manager_sha256'])
        if summary['resource_sha256'] != EXPECTED_RESOURCE_SHA256:
            raise RuntimeError('frozen resource canonical sha256 mismatch: %s'
                               % summary['resource_sha256'])
        guard_root, guard = base.resolve_workspace()
        if Path(guard_root).resolve() != root:
            raise RuntimeError('workspace guard mismatch')
        out = base.prepare_run_dir(root, guard, args.out)
        expected_ids = runner.load_case_ids(case_ids_path)
        summary['expected_ids'] = expected_ids
        summary['run_dir'] = base.rel_posix(out, root)

        # The existing runner's run_arch copies MEMORY_MODULES from RR, then
        # MODULE_NAME from the module argument, then FIXTURE_NAME.  Keep that
        # proven layout and add the production resource/manager as prelude
        # modules (they are copied from RR by the same loop).
        runner.MEMORY_MODULES = tuple(MEMORY_MODULES) + tuple(PRELUDE_MODULES)
        runner.MODULE_NAME = ADAPTER_NAME
        runner.FIXTURE_NAME = FIXTURE_NAME
        for arch, engine in (('32', engine32), ('64', engine64)):
            result = runner.run_arch(root, out, arch, engine, adapter, fixture,
                                     [ADAPTER_NAME] + list(runner.MEMORY_MODULES)
                                     + [FIXTURE_NAME], expected_ids)
            # Add canonical hashes for the adapter/resource/manager/fixture.
            for item in result.get('sources', []):
                source = root.joinpath(*Path(item['source']).parts)
                try:
                    item['canonical_sha256'] = canonical_sha256(source)
                except Exception:
                    item['canonical_sha256'] = None
            summary['arches'][arch] = result
            if not result['ok']:
                summary['failures'].append({
                    'arch': arch,
                    'judged': result['judged'],
                    'ids_ok': result['ids_ok'],
                    'fresh': result['fresh'],
                    'process_ok': result['process_ok'],
                    'process_error': result['process_error'],
                    'process': result['process'],
                })
        summary['passed'] = bool(
            len(summary['arches']) == 2
            and all(item['ok'] for item in summary['arches'].values()))
        summary['finished_unix'] = int(time.time())
        (out / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                          encoding='utf-8')
        print(json.dumps({'passed': summary['passed'],
                          'summary': str(out / 'summary.json')}, ensure_ascii=False))
        return 0 if summary['passed'] else 1
    except Exception as exc:
        summary['failures'].append({'detail': '%s: %s' % (type(exc).__name__, exc),
                                    'traceback': traceback.format_exc()[-4000:]})
        summary['finished_unix'] = int(time.time())
        print(json.dumps(summary, ensure_ascii=False))
        return 1


if __name__ == '__main__':
    sys.exit(main())
