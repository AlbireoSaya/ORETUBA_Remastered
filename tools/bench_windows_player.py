"""Compare trusted beta1 Windows PCKs in isolated copies using the original EXE."""
import argparse
import ctypes
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import struct
import tempfile
import time

import pack

HERE = Path(__file__).resolve().parent
SCENE = b'''[gd_scene load_steps=2 format=3]
[ext_resource type="Script" path="res://qa/runner.gd" id="1"]
[node name="WindowsTests" type="Node"]
script=ExtResource("1")
'''
RUNNER = b'''extends Node
func _ready() -> void:
	var tree := get_tree()
	var profile := OS.get_user_data_dir().get_file()
	if profile != OS.get_environment("WINGLESS_BENCH_PROFILE") or not profile.begins_with("WinglessBench-"):
		tree.quit(5)
		return
	if not ClassDB.class_exists("WinglessRaster") or not ClassDB.class_exists("FFmpegVideoStream"):
		tree.quit(7)
		return
	print("PROFILE OK ",profile)
	ProjectSettings.set_setting("application/run/main_scene","res://formal/title_startup.tscn")
	var test := load("res://qa/bench_startup.gd") as Script
	if not test or not test.can_instantiate():
		tree.quit(8)
		return
	tree.set_script(test)
	tree.call_deferred("_initialize")
'''
CONFIG = '''
[application]
run/main_scene="res://qa/check.tscn"
config/use_custom_user_dir=true
config/custom_user_dir_name="{profile}"
'''
METRICS = {
    'menu_ms': '菜单节点出现（毫秒）',
    'ready_ms': '标题就绪（毫秒）',
    'max_frame_gap_ms': '最长逻辑帧间隔（毫秒）',
    'peak_working_set_kib': '进程峰值工作集（KiB）',
}


def copy_runtime(runtime, dest):
    files = json.loads((HERE.parent / 'assets/install.json').read_bytes())
    for name, (size, digest) in files.items():
        if '/' in name or not name.endswith(('.dll', '.exe', '.cfg')):
            continue
        data = (runtime / name).read_bytes()
        if len(data) != size or pack.sha(data) != digest:
            raise ValueError(f'请使用原版 beta1 运行文件，校验不符 {name}')
        (dest / name).write_bytes(data)
    return (dest / 'override.cfg').read_text(encoding='utf-8-sig')


def stage(runtime, dest, source):
    dest.mkdir()
    config = copy_runtime(runtime, dest)
    pck = source.read_bytes()
    digest = pack.sha(pck)
    try:
        members = pack.read(pck)
    except (ValueError, struct.error) as exc:
        raise ValueError(f'PCK 格式或校验不符，{source.name}') from exc
    del pck
    if ('formal/title_startup.tscn.remap' not in members or 'portable.gd' in members
            or any(k.startswith('qa/') for k in members)):
        raise ValueError('请选择 Windows beta1 原始或已修复的 PCK，不能使用移植版或测试专用包')
    members['qa/check.tscn'] = SCENE
    members['qa/runner.gd'] = RUNNER
    members['qa/bench_startup.gd'] = (HERE / 'bench_startup.gd').read_bytes()
    (dest / 'Wingless.pck').write_bytes(pack.encode(members))
    return config, digest


class Counters(ctypes.Structure):
    """Win32 PROCESS_MEMORY_COUNTERS. Only the peak working set is used."""
    _fields_ = [('size', ctypes.c_uint32), ('faults', ctypes.c_uint32),
                ('peak', ctypes.c_size_t), ('remaining', ctypes.c_size_t * 7)]


def measure(child, timeout):
    # Keep the query handle while sampling. Some implementations discard
    # working set counters immediately on exit. Missing data stays absent.
    api = ctypes.WinDLL('kernel32')
    try:
        query = api.K32GetProcessMemoryInfo
    except AttributeError:
        query = None
    if query:
        query.argtypes = [ctypes.c_void_p, ctypes.POINTER(Counters), ctypes.c_uint32]
    api.OpenProcess.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
    api.OpenProcess.restype = ctypes.c_void_p
    api.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = api.OpenProcess(0x1000 | 0x10, False, child.pid) if query else None
    counters = Counters(ctypes.sizeof(Counters))
    peak = 0
    deadline = time.monotonic() + timeout
    try:
        while child.poll() is None:
            if handle and query(handle, ctypes.byref(counters), counters.size):
                peak = max(peak, counters.peak)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError('标题测试超时')
            try:
                child.wait(min(0.2, remaining))
            except subprocess.TimeoutExpired:
                continue
        if handle and query(handle, ctypes.byref(counters), counters.size):
            peak = max(peak, counters.peak)
    finally:
        if handle:
            api.CloseHandle(handle)
    return peak // 1024


def sample(folder, data, config, profile):
    (folder / 'override.cfg').write_text(config + CONFIG.format(profile=profile), encoding='utf-8')
    log = folder / (profile + '.log')
    args = [folder / 'Wingless.exe', '--headless', '--audio-driver', 'Dummy',
            '--log-file', log.as_posix(), '--', '--formal-data-root=' + data.as_posix()]
    env = dict(os.environ, WINGLESS_BENCH_PROFILE=profile)
    with tempfile.TemporaryFile() as output, subprocess.Popen(
            args, cwd=folder, env=env, stdout=output, stderr=subprocess.STDOUT) as child:
        try:
            peak = measure(child, 180)
        finally:
            if child.poll() is None:
                child.kill()
        output.seek(0)
        raw = output.read().decode('utf-8', errors='replace')
    engine = log.read_text(encoding='utf-8', errors='replace') if log.exists() else ''
    return parse_result(raw, engine, profile, child.returncode, peak)


def parse_result(output, engine_log, profile, status, peak):
    combined = output + '\n' + engine_log
    if status or ('PROFILE OK ' + profile) not in combined.splitlines() or any(
            s in combined for s in ('ERROR:', 'invalid UID', 'leaked')):
        raise RuntimeError(f'测试进程或独立档案检查失败，退出码 {status}\n{combined[-1200:]}')
    stream = engine_log if 'STARTUP ' in engine_log else output
    rows = [json.loads(line[8:]) for line in stream.splitlines() if line.startswith('STARTUP ')]
    if len(rows) != 1 or not 0 < rows[0]['menu_ms'] <= rows[0]['player_ms'] <= rows[0]['ready_ms']:
        raise RuntimeError('没有完整的标题测量结果')
    result = {name: rows[0][name] for name in ('menu_ms', 'ready_ms', 'max_frame_gap_ms')}
    if peak > 0:
        result['peak_working_set_kib'] = peak
    return result


def compare(results):
    a, b = results['a'], results['b']
    if len(a) != len(b) or not a:
        raise ValueError('两版结果数量不一致或没有测量结果')
    report = {}
    for metric in METRICS:
        if not all(metric in row for row in a + b):
            continue
        report[metric] = {'a': median(row[metric] for row in a),
                          'b': median(row[metric] for row in b),
                          'b_lower': sum(y[metric] < x[metric] for x, y in zip(a, b))}
    return report


def benchmark(runtime, baseline, candidate, rounds, output):
    if os.name != 'nt':
        raise OSError('请在 Windows x64 系统中运行此测试')
    runtime = runtime.resolve(strict=True)
    data = runtime / 'formal_data'
    if not data.is_dir() or rounds < 1:
        raise ValueError('请选择包含 formal_data 的 beta1 目录，并至少测试一轮')
    if output.exists() or output.suffix.lower() != '.jsonl':
        raise ValueError('请选择新的 .jsonl 报告文件，已有文件不会被覆盖')
    if output.resolve().is_relative_to(runtime):
        raise ValueError('请将报告保存在游戏安装目录之外')
    with tempfile.TemporaryDirectory(prefix='WinglessTest-') as tmp:
        work = Path(tmp).resolve()
        config_a, hash_a = stage(runtime, work / 'a', baseline)
        config_b, hash_b = stage(runtime, work / 'b', candidate)
        if hash_a == hash_b:
            raise ValueError('两份 PCK 内容相同，请选择不同版本')
        configs = {'a': config_a, 'b': config_b}
        results = {'a': [], 'b': []}
        with output.open('x', encoding='utf-8') as report:
            def write(row):
                print(json.dumps(row), file=report, flush=True)

            write({'schema': 'wingless-startup/1', 'rounds': rounds,
                   'sha256': {'a': hash_a, 'b': hash_b}})
            for i in range(rounds):
                for label in ('ab' if i % 2 == 0 else 'ba'):
                    print(f'第 {i+1}/{rounds} 组　版本 {label.upper()} 正在启动…', flush=True)
                    with tempfile.TemporaryDirectory(prefix='WinglessBench-', dir=os.environ['APPDATA']) as profile:
                        row = sample(work / label, data, configs[label], Path(profile).name)
                    results[label].append(row)
                    write(dict(build=label, run=i + 1, **row))
                    print(f'标题就绪 {row["ready_ms"] / 1000:.3f} 秒', flush=True)
            summary = compare(results)
            write({'median': summary})
    print('\n各项中位数，A → B')
    for field, stat in summary.items():
        print(f'{METRICS[field]}  {stat["a"]:.2f} → {stat["b"]:.2f}，B 有 {stat["b_lower"]}/{rounds} 组较低')
    print(f'报告已保存到 {output}')


def choose():
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        runtime = filedialog.askdirectory(title='选择 beta1 原游戏目录，包含 Wingless.exe')
        if not runtime:
            return None
        sources = []
        for prompt in ('选择 A 版 Windows PCK（对照）', '选择 B 版 Windows PCK（新版）'):
            source = filedialog.askopenfilename(title=prompt, filetypes=[('Windows PCK', '*.pck')])
            if not source:
                return None
            sources.append(Path(source))
        output = filedialog.asksaveasfilename(title='选择游戏目录外的新报告文件',
                                             initialfile='Wingless-startup.jsonl', defaultextension='.jsonl',
                                             confirmoverwrite=False,
                                             filetypes=[('测试记录', '*.jsonl')])
        if not output:
            return None
        return Path(runtime), *sources, Path(output)
    finally:
        root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rounds', type=int, default=6)
    for arg in ('runtime', 'baseline', 'candidate', 'output'):
        parser.add_argument('--' + arg, type=Path)
    args = parser.parse_args()
    paths = args.runtime, args.baseline, args.candidate, args.output
    if not any(paths):
        paths = choose()
        if paths is None:
            return
    elif not all(paths):
        parser.error('请同时指定 --runtime、--baseline、--candidate 和 --output')
    runtime, a, b, output = paths
    benchmark(runtime, a, b, args.rounds, output)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit(f'测试中止，{exc}') from exc
