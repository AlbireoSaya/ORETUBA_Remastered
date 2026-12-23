#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''Minimal private-desktop process launcher for the D74 TJS runner.

run_private(argv, cwd, env, timeout=60) launches argv[0] on a fresh private
desktop created with CreateDesktopW and assigned through STARTUPINFOW.lpDesktop.
The helper never falls back to the inherited default desktop.
'''

import ctypes
import json
import math
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

__all__ = ['run_private', 'run_private_observed', 'run_current_observed']

PROJECT = '我们没有翅膀——格雷塔迦露德与柳木原'
TOOL_REL = ('工程', PROJECT, '编程组', '工具', 'r_lpk_reader_verify.py')

CREATE_UNICODE_ENVIRONMENT = 0x00000400
CREATE_NO_WINDOW = 0x08000000
STARTF_USESHOWWINDOW = 0x00000001
SW_HIDE = 0
UOI_NAME = 2
WAIT_OBJECT_0 = 0x00000000
WAIT_TIMEOUT = 0x00000102
WAIT_FAILED = 0xFFFFFFFF
STILL_ACTIVE = 259
TERMINATE_WAIT_MS = 5000
DESKTOP_ACCESS = 0x0001 | 0x0002 | 0x0004 | 0x0080
DESKTOP_READOBJECTS = 0x0001
MAX_OBSERVED_RUN_SECONDS = 1860.0

_HANDLE = ctypes.c_void_p
_LPWSTR = ctypes.c_wchar_p
_DWORD = ctypes.c_uint32
_WORD = ctypes.c_uint16
_UINT = ctypes.c_uint32
_BOOL = ctypes.c_int


class _FILETIME(ctypes.Structure):
    _fields_ = [('dwLowDateTime', _DWORD), ('dwHighDateTime', _DWORD)]


class _STARTUPINFOW(ctypes.Structure):
    _fields_ = [
        ('cb', _DWORD),
        ('lpReserved', _LPWSTR),
        ('lpDesktop', _LPWSTR),
        ('lpTitle', _LPWSTR),
        ('dwX', _DWORD),
        ('dwY', _DWORD),
        ('dwXSize', _DWORD),
        ('dwYSize', _DWORD),
        ('dwXCountChars', _DWORD),
        ('dwYCountChars', _DWORD),
        ('dwFillAttribute', _DWORD),
        ('dwFlags', _DWORD),
        ('wShowWindow', _WORD),
        ('cbReserved2', _WORD),
        ('lpReserved2', ctypes.POINTER(ctypes.c_ubyte)),
        ('hStdInput', _HANDLE),
        ('hStdOutput', _HANDLE),
        ('hStdError', _HANDLE),
    ]


class _PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [
        ('hProcess', _HANDLE),
        ('hThread', _HANDLE),
        ('dwProcessId', _DWORD),
        ('dwThreadId', _DWORD),
    ]


_BASE_MODULE = None
_D_TASK_ROOT = Path(r'D:\E盘暂存\codex借用\子代理工作区\ISSUE-20261011-02\v3-20261111\runtime-delivery\thread1121')


def _find_workspace():
    here = Path(__file__).resolve()
    start = here.parent
    for parent in (start,) + tuple(start.parents):
        if (parent / 'AGENTS.md').is_file() and (parent / 'Galgame.md').is_file():
            return parent
    raise OSError('workspace root (AGENTS.md + Galgame.md) not found above %s' % here)


def _load_base():
    global _BASE_MODULE
    if _BASE_MODULE is not None:
        return _BASE_MODULE
    import importlib.util
    root = _find_workspace()
    tool = root.joinpath(*TOOL_REL)
    if not tool.is_file():
        raise OSError('mature workspace guard not found: %s' % tool)
    spec = importlib.util.spec_from_file_location('_r_private_desktop_base', tool)
    if spec is None or spec.loader is None:
        raise OSError('cannot load mature workspace guard: %s' % tool)
    module = importlib.util.module_from_spec(spec)
    old = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = old
    _BASE_MODULE = module
    return module


def _new_desktop_name():
    return 'd77_private_' + uuid.uuid4().hex


def _resolve_workspace_cwd(cwd, allowed_cwd_roots=None):
    base = _load_base()
    root, _guard = base.resolve_workspace()
    if cwd is None:
        candidate = root
    else:
        candidate = Path(cwd)
        if not candidate.is_absolute():
            candidate = root / candidate
        candidate = Path(os.path.abspath(str(candidate)))
    roots = [root]
    for raw_root in (allowed_cwd_roots or ()):
        allowed = Path(raw_root)
        if not allowed.is_absolute():
            raise ValueError('allowed cwd root must be absolute: %s' % allowed)
        allowed = Path(os.path.abspath(str(allowed)))
        task_root = Path(os.path.abspath(str(_D_TASK_ROOT)))
        base.reject_reparse_ancestors(task_root, allowed)
        resolved_allowed = allowed.resolve()
        if not base.is_inside(resolved_allowed, task_root):
            raise OSError('allowed cwd root escapes this task borrow root: %s' % resolved_allowed)
        if not resolved_allowed.is_dir():
            raise OSError('allowed cwd root is not a directory: %s' % resolved_allowed)
        roots.append(resolved_allowed)
    for allowed_root in roots:
        if not base.is_inside(candidate, allowed_root):
            continue
        base.reject_reparse_ancestors(allowed_root, candidate)
        if not candidate.is_dir():
            raise OSError('cwd is not a directory: %s' % candidate)
        resolved = candidate.resolve()
        base.reject_reparse_ancestors(allowed_root, resolved)
        if not base.is_inside(resolved, allowed_root):
            raise OSError('cwd escapes authorized root: %s' % resolved)
        return allowed_root, resolved
    raise OSError('cwd is outside the workspace and explicitly allowed task roots: %s' % candidate)


def _environment_block(env):
    merged = {}
    for key, value in os.environ.items():
        k = str(key)
        v = '' if value is None else str(value)
        if not k or chr(0) in k or chr(0) in v:
            raise ValueError('invalid environment entry')
        merged[k.casefold()] = (k, v)
    if env is not None:
        if not hasattr(env, 'items'):
            raise ValueError('env must be a mapping or None')
        for key, value in env.items():
            k = str(key)
            v = '' if value is None else str(value)
            if not k or chr(0) in k or chr(0) in v:
                raise ValueError('invalid environment entry')
            merged[k.casefold()] = (k, v)
    entries = []
    for key in sorted(merged):
        k, v = merged[key]
        entries.append(k + '=' + v)
    text = chr(0).join(entries) + chr(0)
    return ctypes.create_unicode_buffer(text)


def _filetime_to_int(value):
    return (int(value.dwHighDateTime) << 32) | int(value.dwLowDateTime)


def _timeout_ms(timeout):
    if timeout is None:
        timeout = 60.0
    seconds = float(timeout)
    if not math.isfinite(seconds) or seconds < 0.0:
        raise ValueError('timeout must be a finite non-negative number')
    ms = int(math.ceil(seconds * 1000.0))
    if ms > 0xFFFFFFFE:
        ms = 0xFFFFFFFE
    return ms


def _bind_kernel32(kernel32):
    kernel32.CreateProcessW.argtypes = [
        _LPWSTR, _LPWSTR, ctypes.c_void_p, ctypes.c_void_p, _BOOL, _DWORD,
        ctypes.c_void_p, _LPWSTR, ctypes.POINTER(_STARTUPINFOW),
        ctypes.POINTER(_PROCESS_INFORMATION),
    ]
    kernel32.CreateProcessW.restype = _BOOL
    kernel32.WaitForSingleObject.argtypes = [_HANDLE, _DWORD]
    kernel32.WaitForSingleObject.restype = _DWORD
    kernel32.TerminateProcess.argtypes = [_HANDLE, _UINT]
    kernel32.TerminateProcess.restype = _BOOL
    kernel32.GetExitCodeProcess.argtypes = [_HANDLE, ctypes.POINTER(_DWORD)]
    kernel32.GetExitCodeProcess.restype = _BOOL
    kernel32.GetProcessTimes.argtypes = [
        _HANDLE, ctypes.POINTER(_FILETIME), ctypes.POINTER(_FILETIME),
        ctypes.POINTER(_FILETIME), ctypes.POINTER(_FILETIME),
    ]
    kernel32.GetProcessTimes.restype = _BOOL
    kernel32.CloseHandle.argtypes = [_HANDLE]
    kernel32.CloseHandle.restype = _BOOL
    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = _DWORD


def _bind_user32(user32):
    user32.CreateDesktopW.argtypes = [
        _LPWSTR, _LPWSTR, ctypes.c_void_p, _DWORD, _DWORD, ctypes.c_void_p,
    ]
    user32.CreateDesktopW.restype = _HANDLE
    user32.CloseDesktop.argtypes = [_HANDLE]
    user32.CloseDesktop.restype = _BOOL
    user32.GetThreadDesktop.argtypes = [_DWORD]
    user32.GetThreadDesktop.restype = _HANDLE
    user32.GetUserObjectInformationW.argtypes = [
        _HANDLE, ctypes.c_int, ctypes.c_void_p, _DWORD, ctypes.POINTER(_DWORD),
    ]
    user32.GetUserObjectInformationW.restype = _BOOL
    user32.OpenInputDesktop.argtypes = [_DWORD, _BOOL, _DWORD]
    user32.OpenInputDesktop.restype = _HANDLE


def _win_dlls():
    if os.name != 'nt':
        raise OSError('private desktop launch is only available on Windows')
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    user32 = ctypes.WinDLL('user32', use_last_error=True)
    _bind_kernel32(kernel32)
    _bind_user32(user32)
    return kernel32, user32


def run_private(argv, cwd, env, timeout=60):
    return _run_private(argv, cwd, env, timeout)


def run_private_observed(argv, cwd, env, timeout=60, allowed_cwd_roots=(),
                         observer=None, poll_interval=0.25):
    '''Run one owned process on a private desktop while a caller observes it.

    The observer receives the private desktop handle/name and the exact child
    PID + creation FILETIME. The only accepted external working roots are the
    explicit current-issue D-borrow paths below the task root. This API does not
    inject input or inspect process memory.
    '''
    seconds = float(timeout)
    interval = float(poll_interval)
    if not math.isfinite(seconds) or seconds < 0 or seconds > MAX_OBSERVED_RUN_SECONDS:
        raise ValueError('observed run timeout must be between 0 and %s seconds' % MAX_OBSERVED_RUN_SECONDS)
    if not math.isfinite(interval) or interval < 0.05 or interval > 1.0:
        raise ValueError('poll_interval must be between 0.05 and 1.0 seconds')
    if observer is not None and not callable(observer):
        raise ValueError('observer must be callable or None')
    return _run_private(
        argv, cwd, env, timeout=seconds, allowed_cwd_roots=allowed_cwd_roots,
        observer=observer, poll_interval=interval,
    )


def run_current_observed(argv, cwd, env=None, timeout=60, allowed_cwd_roots=(),
                         observer=None, poll_interval=0.25, show_state=None):
    '''Run one owned process on the caller's current input desktop.

    The process inherits the caller thread's desktop with lpDesktop=NULL. The
    observer receives a separately opened handle to the already-existing input
    desktop; that handle is valid only while this function is running. This
    API never switches desktops or activates windows. Optional show_state only
    requests the initial STARTUPINFO display state; it cannot prevent a child
    GUI or modal dialog from later showing or activating a window.
    '''
    seconds = float(timeout)
    interval = float(poll_interval)
    if not math.isfinite(seconds) or seconds < 0 or seconds > MAX_OBSERVED_RUN_SECONDS:
        raise ValueError('observed run timeout must be between 0 and %s seconds' % MAX_OBSERVED_RUN_SECONDS)
    if not math.isfinite(interval) or interval < 0.05 or interval > 1.0:
        raise ValueError('poll_interval must be between 0.05 and 1.0 seconds')
    if observer is not None and not callable(observer):
        raise ValueError('observer must be callable or None')
    return _run_private(
        argv, cwd, env, timeout=seconds, allowed_cwd_roots=allowed_cwd_roots,
        observer=observer, poll_interval=interval, desktop_mode='current',
        show_state=show_state,
    )


def _object_name(user32, handle, object_label):
    if not handle:
        raise OSError('%s handle is unavailable' % object_label)
    buffer = ctypes.create_unicode_buffer(1024)
    needed = _DWORD(0)
    ctypes.set_last_error(0)
    ok = user32.GetUserObjectInformationW(
        handle, UOI_NAME, ctypes.cast(buffer, ctypes.c_void_p),
        ctypes.sizeof(buffer), ctypes.byref(needed),
    )
    if not ok:
        raise OSError('GetUserObjectInformationW(%s name) failed (WinError %d)' % (
            object_label, ctypes.get_last_error()))
    return buffer.value


def _open_current_input_desktop(kernel32, user32):
    thread_id = int(kernel32.GetCurrentThreadId())
    thread_desktop = user32.GetThreadDesktop(thread_id)
    if not thread_desktop:
        raise OSError('GetThreadDesktop for caller failed (WinError %d)' % ctypes.get_last_error())
    thread_name = _object_name(user32, thread_desktop, 'caller thread desktop')
    input_desktop = user32.OpenInputDesktop(0, False, DESKTOP_READOBJECTS)
    if not input_desktop:
        raise OSError('OpenInputDesktop failed (WinError %d)' % ctypes.get_last_error())
    try:
        input_name = _object_name(user32, input_desktop, 'current input desktop')
        return input_desktop, input_name, thread_name
    except Exception:
        user32.CloseDesktop(input_desktop)
        raise


def _run_private(argv, cwd, env, timeout=60, desktop_name=None,
                 allowed_cwd_roots=None, observer=None, poll_interval=0.25,
                 desktop_mode='private', show_state=None):
    if desktop_mode not in ('private', 'current'):
        raise ValueError('desktop_mode must be private or current')
    if show_state is not None:
        if desktop_mode != 'current':
            raise ValueError('show_state is supported only on the current desktop')
        if isinstance(show_state, bool) or not isinstance(show_state, int) or not 0 <= show_state <= 255:
            raise ValueError('show_state must be an integer in the range 0..255')
    if desktop_mode == 'private' and desktop_name is None:
        desktop_name = _new_desktop_name()
    errors = []
    result = {
        'cleanup_ok': False,
        'timed_out': False,
        'returncode': None,
        'pid': None,
        'creation_time': None,
        'desktop_name': desktop_name,
        'desktop_mode': desktop_mode,
        'desktop_owned': desktop_mode == 'private',
        'desktop_handle_opened': False,
        'desktop_handle_closed': None,
        'desktop_closed': False if desktop_mode == 'private' else None,
        'startup_show_state_explicit': show_state is not None,
        'startup_show_state': show_state,
        'terminal_status': 'not_started',
        'launch_error': None,
        'errors': errors,
        'observer_errors': [],
        'observer_failure_elapsed_seconds': None,
        'observer_failure_remaining_ms': None,
    }
    kernel32 = None
    user32 = None
    desktop = None
    pi = _PROCESS_INFORMATION()
    process_created = False
    wait_ok = True
    try:
        if isinstance(argv, (str, bytes)):
            raise ValueError('argv must be a sequence, not a string')
        args = [str(item) for item in argv]
        if not args or not args[0]:
            raise ValueError('argv must contain an application path')
        _root, cwd_abs = _resolve_workspace_cwd(cwd, allowed_cwd_roots)
        timeout_ms = _timeout_ms(timeout)
        env_buf = _environment_block(env)
        cmdline = subprocess.list2cmdline(args)
        cmd_buf = ctypes.create_unicode_buffer(cmdline)
        kernel32, user32 = _win_dlls()

        startup = _STARTUPINFOW()
        startup.cb = ctypes.sizeof(_STARTUPINFOW)
        if desktop_mode == 'private':
            desktop = user32.CreateDesktopW(desktop_name, None, None, 0, DESKTOP_ACCESS, None)
            if not desktop:
                raise OSError('CreateDesktopW failed (WinError %d)' % ctypes.get_last_error())
            result['desktop_handle_opened'] = True
            startup.lpDesktop = desktop_name
            startup.dwFlags = STARTF_USESHOWWINDOW
            startup.wShowWindow = SW_HIDE
        else:
            desktop, desktop_name, caller_desktop_name = _open_current_input_desktop(kernel32, user32)
            result['desktop_handle_opened'] = True
            result['desktop_name'] = desktop_name
            result['caller_thread_desktop_name'] = caller_desktop_name
            if desktop_name != caller_desktop_name:
                raise OSError(
                    'current input desktop does not match caller thread desktop '
                    '(input=%r, caller=%r)' % (desktop_name, caller_desktop_name))
            # NULL inherits the caller thread's desktop. Leave show-state
            # unspecified so an authorized GUI child can create its own visible window.
            startup.lpDesktop = None
            if show_state is not None:
                startup.dwFlags |= STARTF_USESHOWWINDOW
                startup.wShowWindow = show_state

        command_ptr = ctypes.cast(cmd_buf, _LPWSTR)
        environment_ptr = ctypes.cast(env_buf, ctypes.c_void_p)
        ok = kernel32.CreateProcessW(
            args[0], command_ptr, None, None, False,
            CREATE_UNICODE_ENVIRONMENT | CREATE_NO_WINDOW,
            environment_ptr, str(cwd_abs), ctypes.byref(startup), ctypes.byref(pi),
        )
        if not ok:
            raise OSError('CreateProcessW failed (WinError %d)' % ctypes.get_last_error())
        process_created = True
        result['pid'] = int(pi.dwProcessId)
        created = _FILETIME()
        exited = _FILETIME()
        kernel = _FILETIME()
        user = _FILETIME()
        if not kernel32.GetProcessTimes(
            pi.hProcess, ctypes.byref(created), ctypes.byref(exited),
            ctypes.byref(kernel), ctypes.byref(user),
        ):
            raise OSError('GetProcessTimes at launch failed (WinError %d)' % ctypes.get_last_error())
        result['creation_time'] = _filetime_to_int(created)

        if observer is None:
            wait = kernel32.WaitForSingleObject(pi.hProcess, timeout_ms)
        else:
            started_monotonic = time.monotonic()
            deadline = started_monotonic + float(timeout)
            interval_ms = max(1, int(math.ceil(float(poll_interval) * 1000.0)))
            wait = WAIT_TIMEOUT
            observer_failed = False
            while wait == WAIT_TIMEOUT:
                try:
                    observer({
                        'desktop_handle': desktop,
                        'desktop_name': desktop_name,
                        'desktop_mode': desktop_mode,
                        'pid': int(pi.dwProcessId),
                        'creation_time': result['creation_time'],
                        'elapsed_seconds': max(0.0, time.monotonic() - started_monotonic),
                    })
                except Exception as exc:
                    result['observer_errors'].append('%s: %s' % (type(exc).__name__, exc))
                    observer_failed = True
                if observer_failed:
                    observer = None
                    remaining = max(0.0, deadline - time.monotonic())
                    remaining_ms = int(math.ceil(remaining * 1000.0))
                    result['observer_failure_elapsed_seconds'] = max(
                        0.0, time.monotonic() - started_monotonic)
                    result['observer_failure_remaining_ms'] = remaining_ms
                    wait = (
                        kernel32.WaitForSingleObject(pi.hProcess, remaining_ms)
                        if remaining_ms > 0 else WAIT_TIMEOUT
                    )
                    break
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    break
                wait = kernel32.WaitForSingleObject(
                    pi.hProcess, min(interval_ms, max(1, int(math.ceil(remaining * 1000.0))))
                )
        if wait == WAIT_TIMEOUT:
            result['terminal_status'] = 'timed_out'
            result['timed_out'] = True
            if not kernel32.TerminateProcess(pi.hProcess, 1):
                errors.append('TerminateProcess failed (WinError %d)' % ctypes.get_last_error())
            wait2 = kernel32.WaitForSingleObject(pi.hProcess, TERMINATE_WAIT_MS)
            if wait2 == WAIT_TIMEOUT:
                errors.append('process did not terminate after TerminateProcess')
                wait_ok = False
            elif wait2 != WAIT_OBJECT_0:
                errors.append('WaitForSingleObject after termination returned 0x%08x' % wait2)
                wait_ok = False
        elif wait != WAIT_OBJECT_0:
            result['terminal_status'] = 'wait_failed'
            errors.append('WaitForSingleObject returned 0x%08x' % wait)
            wait_ok = False
            if not kernel32.TerminateProcess(pi.hProcess, 1):
                errors.append('TerminateProcess failed (WinError %d)' % ctypes.get_last_error())
            wait2 = kernel32.WaitForSingleObject(pi.hProcess, TERMINATE_WAIT_MS)
            if wait2 != WAIT_OBJECT_0:
                errors.append('process did not terminate after wait failure')
                wait_ok = False
        else:
            result['terminal_status'] = 'exited'

        code = _DWORD(0)
        if kernel32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code)):
            result['returncode'] = int(code.value)
        else:
            errors.append('GetExitCodeProcess failed (WinError %d)' % ctypes.get_last_error())

        created = _FILETIME()
        exited = _FILETIME()
        kernel = _FILETIME()
        user = _FILETIME()
        if kernel32.GetProcessTimes(
            pi.hProcess, ctypes.byref(created), ctypes.byref(exited),
            ctypes.byref(kernel), ctypes.byref(user),
        ):
            result['creation_time'] = _filetime_to_int(created)
        else:
            errors.append('GetProcessTimes failed (WinError %d)' % ctypes.get_last_error())
    except Exception as exc:
        result['launch_error'] = '%s: %s' % (type(exc).__name__, exc)
        if process_created and result['terminal_status'] == 'not_started':
            result['terminal_status'] = 'process_error_after_create'
        elif result['terminal_status'] == 'not_started':
            result['terminal_status'] = 'launch_error'
    finally:
        cleanup_errors = []
        if kernel32 is not None and pi.hThread:
            if not kernel32.CloseHandle(pi.hThread):
                cleanup_errors.append('CloseHandle(thread) failed (WinError %d)' % ctypes.get_last_error())
            pi.hThread = None
        if kernel32 is not None and pi.hProcess and process_created:
            code = _DWORD(0)
            ended = False
            got = kernel32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
            if got and int(code.value) != STILL_ACTIVE:
                ended = True
                result['returncode'] = int(code.value)
            if not ended:
                term_error = None
                if not kernel32.TerminateProcess(pi.hProcess, 1):
                    term_error = ctypes.get_last_error()
                wait2 = kernel32.WaitForSingleObject(pi.hProcess, TERMINATE_WAIT_MS)
                code = _DWORD(0)
                got = kernel32.GetExitCodeProcess(pi.hProcess, ctypes.byref(code))
                if got and int(code.value) != STILL_ACTIVE:
                    result['returncode'] = int(code.value)
                else:
                    if term_error is not None:
                        cleanup_errors.append('TerminateProcess in finally failed (WinError %d)' % term_error)
                    if wait2 != WAIT_OBJECT_0:
                        cleanup_errors.append('process did not terminate in finally (WaitForSingleObject 0x%08x)' % wait2)
                    if not got:
                        cleanup_errors.append('GetExitCodeProcess in finally failed (WinError %d)' % ctypes.get_last_error())
                    else:
                        cleanup_errors.append('process still active after TerminateProcess')
                    wait_ok = False
        if kernel32 is not None and pi.hProcess:
            if not kernel32.CloseHandle(pi.hProcess):
                cleanup_errors.append('CloseHandle(process) failed (WinError %d)' % ctypes.get_last_error())
            pi.hProcess = None
        if user32 is not None and desktop:
            if not user32.CloseDesktop(desktop):
                cleanup_errors.append('CloseDesktop(handle) failed (WinError %d)' % ctypes.get_last_error())
                result['desktop_handle_closed'] = False
                if desktop_mode == 'private':
                    result['desktop_closed'] = False
            else:
                result['desktop_handle_closed'] = True
                if desktop_mode == 'private':
                    result['desktop_closed'] = True
                else:
                    # The helper closes only the handle it opened. It does not
                    # own or close the user's current desktop object.
                    result['desktop_closed'] = None
            desktop = None
        elif result['desktop_handle_opened']:
            result['desktop_handle_closed'] = False
            if desktop_mode == 'private':
                result['desktop_closed'] = False
        errors.extend(cleanup_errors)
        enough = not errors
        enough = enough and wait_ok
        if desktop_mode == 'private':
            enough = enough and result['desktop_closed'] is True
        else:
            enough = enough and (
                not result['desktop_handle_opened'] or result['desktop_handle_closed'] is True)
            enough = enough and result['desktop_closed'] is None
        enough = enough and (not process_created or result['returncode'] is not None)
        enough = enough and (not process_created or result['creation_time'] is not None)
        result['cleanup_ok'] = bool(enough)
    return result


def _desktop_child(out_path, expected_name):
    try:
        base = _load_base()
        root, _guard = base.resolve_workspace()
        target = Path(out_path)
        if not target.is_absolute():
            target = root / target
        target = Path(os.path.abspath(str(target)))
        base.reject_reparse_ancestors(root, target)
        if not base.is_inside(target, root):
            raise OSError('output path escapes workspace: %s' % target)
        parent = target.parent
        base.reject_reparse_ancestors(root, parent)
        if not parent.is_dir():
            raise OSError('output directory is not a directory: %s' % parent)
        resolved = target.resolve()
        base.reject_reparse_ancestors(root, resolved)
        if not base.is_inside(resolved, root):
            raise OSError('output path escapes workspace: %s' % resolved)
        target = resolved
    except Exception:
        return 2
    payload = {
        'pid': os.getpid(),
        'thread_id': None,
        'actual_desktop_name': None,
        'expected_desktop_name': expected_name,
        'matches_expected': False,
        'ok': False,
    }
    code = 2
    try:
        kernel32, user32 = _win_dlls()
        thread_id = int(kernel32.GetCurrentThreadId())
        payload['thread_id'] = thread_id
        desktop = user32.GetThreadDesktop(thread_id)
        if not desktop:
            raise OSError('GetThreadDesktop failed (WinError %d)' % ctypes.get_last_error())
        buffer = ctypes.create_unicode_buffer(1024)
        needed = _DWORD(0)
        ok = user32.GetUserObjectInformationW(
            desktop, UOI_NAME, ctypes.cast(buffer, ctypes.c_void_p),
            ctypes.sizeof(buffer), ctypes.byref(needed),
        )
        if not ok:
            raise OSError('GetUserObjectInformationW(UOI_NAME) failed (WinError %d)' % ctypes.get_last_error())
        actual = buffer.value
        payload['actual_desktop_name'] = actual
        payload['matches_expected'] = bool(actual == expected_name)
        payload['ok'] = True
        code = 0 if payload['matches_expected'] else 1
    except Exception as exc:
        payload['error'] = '%s: %s' % (type(exc).__name__, exc)
        code = 2
    try:
        target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    except Exception:
        return 3
    return code


def _self_test(out_raw):
    base = _load_base()
    root, guard = base.resolve_workspace()
    run_dir = base.prepare_run_dir(root, guard, str(out_raw))
    expected_name = _new_desktop_name()
    child_json = run_dir / 'native' / 'desktop_child.json'
    helper = Path(__file__).resolve()
    argv = [
        sys.executable, '-Xutf8', '-B', str(helper), '--desktop-child',
        str(child_json), '--expected-name', expected_name,
    ]
    observations = []

    def observe(sample):
        observations.append({
            'pid': sample.get('pid'),
            'creation_time': sample.get('creation_time'),
            'desktop_name': sample.get('desktop_name'),
            'elapsed_seconds': sample.get('elapsed_seconds'),
        })

    result = _run_private(
        argv, root, None, timeout=60, desktop_name=expected_name,
        observer=observe, poll_interval=0.05,
    )
    child = None
    child_error = None
    if child_json.is_file():
        try:
            child = json.loads(child_json.read_text(encoding='utf-8'))
        except Exception as exc:
            child_error = '%s: %s' % (type(exc).__name__, exc)
    else:
        child_error = 'child output JSON was not created'
    checks = {
        'launch_error_none': result.get('launch_error') is None,
        'not_timed_out': result.get('timed_out') is False,
        'cleanup_ok': result.get('cleanup_ok') is True,
        'desktop_closed': result.get('desktop_closed') is True,
        'desktop_name_matches': result.get('desktop_name') == expected_name,
        'returncode_zero': result.get('returncode') == 0,
        'observer_called': bool(observations),
        'observer_pid_matches': bool(observations and result.get('pid') == observations[0].get('pid')),
        'observer_creation_time_matches': bool(observations and result.get('creation_time') == observations[0].get('creation_time')),
        'observer_desktop_matches': bool(observations and observations[0].get('desktop_name') == expected_name),
        'observer_errors_empty': not result.get('observer_errors'),
        'child_loaded': isinstance(child, dict),
        'child_actual_matches': bool(isinstance(child, dict) and child.get('actual_desktop_name') == expected_name),
        'child_matches_flag': bool(isinstance(child, dict) and child.get('matches_expected') is True),
        'pid_matches': bool(isinstance(child, dict) and result.get('pid') == child.get('pid')),
    }

    timeout_seconds = 2.0
    observer_delay_seconds = 1.1
    failure_desktop_name = _new_desktop_name()

    def observe_with_encoding_failure(_sample):
        time.sleep(observer_delay_seconds)
        raise UnicodeEncodeError(
            'gbk', '\ufffd', 0, 1, 'illegal multibyte sequence')

    failure_started = time.monotonic()
    failure_result = _run_private(
        [sys.executable, '-Xutf8', '-B', '-c', 'import time; time.sleep(10)'],
        root, None, timeout=timeout_seconds, desktop_name=failure_desktop_name,
        observer=observe_with_encoding_failure, poll_interval=0.05,
    )
    failure_elapsed = max(0.0, time.monotonic() - failure_started)
    failure_checks = {
        'launch_error_none': failure_result.get('launch_error') is None,
        'observer_error_captured': any(
            item.startswith('UnicodeEncodeError:')
            for item in failure_result.get('observer_errors', [])),
        'observer_failure_remaining_recorded': isinstance(
            failure_result.get('observer_failure_remaining_ms'), int),
        'timed_out_at_original_deadline': failure_result.get('timed_out') is True,
        'bounded_by_original_deadline': failure_elapsed <= timeout_seconds + 0.75,
        'cleanup_ok': failure_result.get('cleanup_ok') is True,
        'desktop_closed': failure_result.get('desktop_closed') is True,
        'child_terminated': failure_result.get('returncode') is not None,
    }
    checks['observer_exception_keeps_absolute_deadline'] = all(
        failure_checks.values())
    passed = all(checks.values())
    evidence = run_dir / 'evidence' / 'desktop_self_test.json'
    summary = {
        'schema': 'r_private_desktop_process/self-test/1',
        'passed': passed,
        'workspace': str(root),
        'run_dir': str(run_dir),
        'expected_desktop_name': expected_name,
        'process': result,
        'child': child,
        'child_error': child_error,
        'observations': observations,
        'checks': checks,
        'observer_failure_case': {
            'timeout_seconds': timeout_seconds,
            'observer_delay_seconds': observer_delay_seconds,
            'elapsed_seconds': round(failure_elapsed, 3),
            'process': failure_result,
            'checks': failure_checks,
        },
    }
    evidence.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({
        'passed': passed,
        'evidence': str(evidence),
        'desktop_name': expected_name,
        'child_error': child_error,
    }, ensure_ascii=False))
    return 0 if passed else 1


def _parse_args(argv):
    import argparse
    parser = argparse.ArgumentParser(prog='r_private_desktop_process.py')
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--out')
    parser.add_argument('--desktop-child')
    parser.add_argument('--expected-name')
    return parser.parse_args(argv)


def main(argv=None):
    try:
        args = _parse_args(sys.argv[1:] if argv is None else argv)
        if args.desktop_child is not None:
            if args.self_test:
                raise ValueError('--self-test and --desktop-child are mutually exclusive')
            if not args.expected_name:
                raise ValueError('--expected-name is required with --desktop-child')
            return _desktop_child(Path(args.desktop_child), args.expected_name)
        if args.self_test:
            if not args.out:
                raise ValueError('--out is required with --self-test')
            return _self_test(Path(args.out))
        raise ValueError('choose --self-test or --desktop-child')
    except Exception as exc:
        print(json.dumps({'passed': False, 'error': '%s: %s' % (type(exc).__name__, exc)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
