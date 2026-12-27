"""Offline desktop demonstration for an explicitly chosen public key and sandbox."""
import argparse
import hashlib
import sys
import threading
import tkinter as tk
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path
from tkinter import filedialog, font, messagebox, ttk

from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm

import update
import update_bundle as bundle

NAVY, MUTED, TEAL, RED = '#15384A', '#536F7D', '#006D69', '#AB3934'
BG, WHITE, LINE = '#EFF5F6', '#FFFFFF', '#D8E6E9'
PLATFORMS = dict(windows='Windows', macos='macOS', linux='Linux', android='Android', ios='iOS')


def size_text(n):
    for scale, unit in ((1024**3, 'GiB'), (1024**2, 'MiB'), (1024, 'KiB')):
        if n >= scale:
            return f'{n / scale:.1f} {unit}'
    return f'{n} 字节'


def explain(error):
    if isinstance(error, InvalidSignature):
        return '签名验证失败，请检查更新包来源与指定的公钥。'
    if isinstance(error, BlockingIOError):
        return '另一项操作正在使用此版本库，请稍后重试。'
    if isinstance(error, CancelledError):
        return '已取消，当前版本保持不变。'
    if isinstance(error, (bundle.MissingBaseFile, bundle.InvalidBaseFile)):
        return '当前版本缺少增量包所需的完整文件。请选高于历史最高版本的全量包修复。'
    if isinstance(error, bundle.VersionMismatch):
        if error.replay:
            return f'版本不匹配。已安装过 v{error.highest}，请选高于 v{error.highest} 的更新包。'
        return (f'此增量包需要 v{error.required}，当前是 v{error.current}。'
                f'可选适用于当前版本的增量包，或高于 v{error.highest} 的全量包。')
    if isinstance(error, OSError):
        return '无法读写文件，请检查文件位置、权限和可用空间。'
    return {
        'insufficient space': '剩余空间不足，请腾出空间后重试。',
        'wrong platform': '此更新包不适用于当前平台。',
        'base directory required': '请先选择全量包，建立演示用的初始版本。',
        'selection changed': '更新包或版本库在校验后发生变化，请重新选择。',
        'not an update store': '请使用全新的独立测试目录。',
        'wrong store, key or platform': '版本库、公钥或目标平台不匹配。',
    }.get(str(error), '无法通过完整性检查，请检查签名、文件内容及版本库。')


class Demo:
    def __init__(self, root, public, platform, store):
        self.root, self.store = root, store
        self.params = public, platform, store
        self.cancel = threading.Event()
        self.job = self.choice = self.path = None
        self.closing = False
        root.title('Wingless  ·  离线更新演示')
        root.configure(bg=BG)
        root.protocol('WM_DELETE_WINDOW', self.close)
        available = set(font.families())
        self.face = next((f for f in ('Microsoft YaHei UI', 'PingFang SC', 'Noto Sans CJK SC')
                          if f in available), font.nametofont('TkDefaultFont').actual('family'))
        if font.Font(root=root, family=self.face, size=12).measure('更新') == 0:
            raise tk.TclError('Tk cannot render Chinese. Use a desktop Python with CJK fonts and Tk/Xft.')
        self.state = update.get_state(*self.params, initialize=True)
        self.pool = ThreadPoolExecutor(max_workers=1)
        style = ttk.Style()
        style.theme_use('clam')
        style.configure('TButton', font=(self.face, 11), padding=(16, 9), foreground=NAVY,
                        background='#E8F4F3', borderwidth=0, relief='flat', focuscolor=TEAL)
        style.map('TButton', background=[('disabled', WHITE), ('active', '#CFEBE7')],
                  foreground=[('disabled', '#83979F')])
        style.configure('Primary.TButton', foreground=WHITE, background=TEAL, borderwidth=0)
        style.map('Primary.TButton', background=[('disabled', '#DCE8EA'), ('active', '#005753')],
                  foreground=[('disabled', '#576F7A'), ('!disabled', WHITE)])
        style.configure('Horizontal.TProgressbar', background=TEAL, troughcolor=LINE, thickness=5,
                        borderwidth=0, lightcolor=TEAL, darkcolor=TEAL)
        head = tk.Frame(root, bg=NAVY, padx=28, pady=18)
        head.pack(fill='x')
        wing = tk.Canvas(head, width=35, height=28, bg=NAVY, highlightthickness=0)
        wing.pack(side='left', padx=(0, 10))
        wing.create_polygon(1, 3, 32, 3, 27, 9, 7, 9, fill='#A3EEE1')
        wing.create_polygon(8, 12, 25, 12, 20, 18, 13, 18, fill='#65CEC4')
        wing.create_polygon(14, 20, 19, 20, 16, 25, fill='#65CEC4')
        self.label(head, 'Wingless', 16, WHITE, True).pack(side='left')
        self.label(head, '   离线更新', 14, '#D8E9EC').pack(side='left')
        self.label(head, '开发演示', 10, '#A9E8DF', True).pack(side='right')

        panel = tk.Frame(root, bg=WHITE, padx=24, pady=22, highlightthickness=1,
                         highlightbackground=LINE)
        panel.pack(fill='both', expand=True, padx=26, pady=(24, 16))
        overview = tk.Frame(panel, bg=WHITE)
        overview.pack(fill='x')
        values = []
        for col, title in enumerate(('目标平台', '当前版本', '历史最高版本', '可更新至')):
            overview.columnconfigure(col, weight=1, uniform='items')
            self.label(overview, title).grid(row=0, column=col, sticky='w')
            value = self.label(overview, '—', 17, TEAL if col == 3 else NAVY, True)
            value.grid(row=1, column=col, sticky='w', pady=(2, 0))
            values.append(value)
        values[0].configure(text=PLATFORMS[platform])
        self.current, self.highest, self.target = values[1:]
        tk.Frame(panel, bg=LINE, height=1).pack(fill='x', pady=(18, 20))

        row = tk.Frame(panel, bg=WHITE)
        row.pack(fill='x')
        self.select = ttk.Button(row, text='选择更新包 ZIP…', command=self.choose)
        self.select.pack(side='right')
        self.filename = self.label(row, '尚未选择本地文件', 11, NAVY, True)
        self.filename.pack(side='left', fill='x', expand=True)
        track = tk.Frame(panel, height=10, bg=LINE)
        track.pack(fill='x', pady=(20, 17))
        self.bar = ttk.Progressbar(track, mode='determinate')
        self.bar.place(relwidth=1, relheight=1)
        self.status = self.label(panel, '请选择签名更新包', 12, NAVY, True)
        self.status.pack(fill='x')
        self.details = self.label(panel, '校验完成后可在下方安装。首次演示请使用全量包。')
        self.details.configure(width=54, height=2, wraplength=600, justify='left')
        self.details.pack(fill='x', pady=(4, 16))
        actions = tk.Frame(panel, bg=WHITE)
        actions.pack(fill='x')
        self.restore = ttk.Button(actions, text='恢复上一版', command=self.rollback)
        self.restore.pack(side='left')
        self.apply = ttk.Button(actions, style='Primary.TButton', text='立即更新', command=self.install)
        self.apply.pack(side='right')
        foot = tk.Frame(root, bg=BG)
        foot.pack(fill='x', padx=30, pady=(0, 5))
        fingerprint = hashlib.sha256(public.public_bytes_raw()).hexdigest()[:12]
        self.label(foot, '仅写入独立版本库，不修改游戏或存档。', 10, NAVY, True).pack(side='left')
        self.label(foot, f'公钥指纹  {fingerprint}', 9).pack(side='right')
        location = self.label(root, '版本库   ' + str(store.absolute()), 9)
        location.configure(wraplength=620)
        location.pack(anchor='w', padx=30, pady=(0, 16))
        self.buttons()
        root.update_idletasks()
        root.minsize(max(630, root.winfo_reqwidth()), root.winfo_reqheight())

    def label(self, parent, text, size=10, color=MUTED, bold=False):
        return tk.Label(parent, text=text, anchor='w', bg=parent.cget('bg'), fg=color, bd=0,
                        font=(self.face, size, 'bold' if bold else 'normal'))

    def buttons(self):
        busy = self.job is not None
        self.current.configure(text=f"v{update.build_of(self.state['active'])}" if self.state else '—')
        self.highest.configure(text=f"v{self.state['highest']}" if self.state else '—')
        self.select.configure(state='disabled' if busy else 'normal')
        self.apply.configure(state='normal' if not busy and self.choice else 'disabled')
        previous = self.state['previous'] if self.state else None
        self.restore.configure(text='取消操作' if busy else (
            f'恢复至 v{update.build_of(previous)}' if previous else '恢复上一版'),
            state='normal' if busy or previous else 'disabled')

    def choose(self):
        name = filedialog.askopenfilename(title='选择签名更新包', filetypes=[('ZIP 更新包', '*.zip')])
        if not name:
            return
        self.path = Path(name)
        self.filename.configure(text=self.path.name if len(self.path.name) <= 31 else '…' + self.path.name[-30:])
        self.target.configure(text='—')
        self.start('校验', update.preview, self.path, *self.params)

    def install(self):
        self.start('安装', update.install, self.path, *self.params, expected=self.choice, return_state=True)

    def rollback(self):
        if self.job is not None:
            self.cancel.set()
            return
        previous = update.build_of(self.state['previous'])
        if messagebox.askokcancel('恢复上一版', f'恢复至 v{previous}？\n'
                                 f"之后只能安装高于 v{self.state['highest']} 的更新包。", parent=self.root):
            self.start('回退', update.rollback, *self.params, expected=self.state, return_state=True)

    def advance(self, count):
        # The worker never touches Tk. Cancellation is cooperative up to the commit.
        self.processed += count
        if self.cancel.is_set():
            raise CancelledError()

    def start(self, action, function, *args, **kwargs):
        self.action = action
        self.cancel.clear()
        self.processed = 0
        self.choice = None
        self.status.configure(text=f'正在{action}…', fg=NAVY)
        self.details.configure(text='正在核对签名、版本和文件内容。')
        self.bar.configure(mode='indeterminate', value=0)
        self.bar.start(15)
        self.job = self.pool.submit(function, *args, advance=self.advance, **kwargs)
        self.buttons()
        self.root.after(50, self.poll)

    def poll(self):
        if not self.job.done():
            self.details.configure(text=f'已处理 {size_text(self.processed)}')
            self.root.after(100, self.poll)
            return
        self.bar.stop()
        self.bar.configure(mode='determinate', value=0)
        job, self.job = self.job, None
        try:
            result = job.result()
            if self.action == '校验':
                self.choice = result
                self.state = result.state
                m = result.manifest
                self.target.configure(text=f"v{m['build']}")
                kind = '全量包' if m['from_build'] is None else '增量包'
                title = '签名和文件校验通过'
                details = f"{kind}  ·  {len(m['files'])} 个文件  ·  需额外空间 {size_text(result.required)}"
            else:
                # The worker returns what it committed under its lock. A
                # separate read here could race with the next writer.
                old = self.state['active']
                self.state = result
                title = f'{self.action}完成'
                details = '已切换独立版本库。可选择另一个更新包。'
                if self.action == '安装' and self.state['previous'] not in (None, old):
                    fallback = update.build_of(self.state['previous'])
                    details = f'原版本未通过完整性检查，已将回退目标保留为 v{fallback}。'
                self.target.configure(text='—')
                self.filename.configure(text='尚未选择本地文件')
            self.bar.configure(value=100)
            self.status.configure(text=title, fg=TEAL)
            self.details.configure(text=details)
        except Exception as error:
            self.status.configure(text=f'{self.action}已取消' if isinstance(error, CancelledError)
                                  else f'{self.action}未完成', fg=RED)
            self.details.configure(text=explain(error))
            self.target.configure(text='—')
            self.choice = None
            self.state = None
            self.refresh_after_error()
        self.buttons()
        if self.closing:
            self.close()

    def refresh_after_error(self):
        # Another process may have installed or rolled back the selection.
        # Keep the original error visible and hide stale rollback actions.
        if self.closing or self.job is not None or self.state is not None:
            return
        try:
            self.state = update.get_state(*self.params)
        except BlockingIOError:
            self.root.after(750, self.refresh_after_error)
        except (OSError, ValueError, RecursionError):
            pass
        self.buttons()

    def close(self):
        if self.job is not None:
            self.closing = True
            self.cancel.set()
        else:
            self.pool.shutdown()
            self.root.destroy()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--public-key', required=True, type=Path, help='trusted Ed25519 public PEM')
    parser.add_argument('--store', required=True, type=Path, help='dedicated sandbox only')
    parser.add_argument('--platform', choices=tuple(PLATFORMS),
                        default={'win32': 'windows', 'darwin': 'macos'}.get(sys.platform, 'linux'))
    args = parser.parse_args()
    try:
        root = tk.Tk()
        Demo(root, bundle.key(args.public_key), args.platform, args.store)
    except tk.TclError as error:
        sys.exit(str(error))
    except (OSError, ValueError, UnsupportedAlgorithm) as error:
        messagebox.showerror('无法开始演示', '请核对公钥和独立版本库。\n' + explain(error), parent=root)
        sys.exit(1)
    root.mainloop()
