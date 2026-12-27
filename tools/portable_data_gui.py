"""Desktop beta1 data check and WLD maker. Requires Tk and CJK fonts."""
import errno
import json
import sys
import threading
from concurrent.futures import CancelledError, ThreadPoolExecutor
from pathlib import Path

import portable_data as data

try:
    import tkinter as tk
    from tkinter import filedialog, font, messagebox, ttk
except ImportError:
    sys.exit('请安装 Python 的 Tk 组件，或使用命令行版本 tools/portable_data.py。')

NAVY, INK, MUTED = '#16374C', '#193A4A', '#526F7D'
WHITE, BG, LINE = '#FFFFFF', '#EFF5F6', '#D8E6E9'
TEAL, RED = '#006D69', '#AC3739'
REASONS = {'missing': '缺失', 'link': '链接路径', 'type-or-size': '类型或大小不符',
           'unreadable': '无法读取', 'content': '内容不符'}


def size_text(n):
    if n >= 1_000_000_000:
        return f'{n / 1_000_000_000:.2f} GB'
    return f'{n / 1_000_000:.1f} MB'


def explain(error):
    if isinstance(error, data.InvalidVolume):
        return f'已有 {error} 未通过校验。请移走该文件或选择新的保存目录。'
    if isinstance(error, FileExistsError):
        return '保存位置出现同名文件。已保留原文件，请检查后重试。'
    if isinstance(error, FileNotFoundError):
        return '找不到所需文件，请确认选择了完整解压的 beta1 安装目录。'
    if isinstance(error, PermissionError):
        return '无法访问文件，请检查读取原目录和写入保存目录的权限。'
    if isinstance(error, OSError):
        if error.errno == errno.ENOSPC:
            return '剩余空间不足。请清理空间后选择同一目录继续制作。'
        return '读写失败，请检查磁盘、目录和文件是否可用。'
    if str(error) == 'output inside source directory':
        return '请选择原安装目录之外的保存位置，以保护原始文件。'
    if str(error) == 'linked output directory':
        return '保存位置不能是符号链接或目录联接，请选择普通文件夹。'
    return '文件与原始 beta1 清单不符，请检查安装是否完整或文件是否被修改。'


class Maker:
    def __init__(self, window, plan):
        self.window = window
        self.plan = plan
        volumes = json.loads(plan)['volumes']
        self.count = len(volumes)
        self.file_count = sum(map(len, volumes))
        total = sum(entry[1] for volume in volumes for entry in volume)
        self.paths = [tk.StringVar(window), tk.StringVar(window)]
        self.job = None
        self.auditing = False
        self.issues = {}
        self.dialog = None
        self.closing = False
        self.cancelled = threading.Event()
        self.report = None
        available = set(font.families())
        self.face = next((f for f in ('Microsoft YaHei UI', 'PingFang SC', 'Noto Sans CJK SC')
                          if f in available), font.nametofont('TkDefaultFont').actual('family'))
        if font.Font(root=window, family=self.face, size=12).measure('分卷') == 0:
            raise tk.TclError('Tk cannot display Chinese. Use desktop Python with Tk/Xft and CJK fonts.')
        self.worker = ThreadPoolExecutor(max_workers=1)
        window.title('Wingless  ·  游戏数据工具')
        window.configure(bg=BG)
        window.protocol('WM_DELETE_WINDOW', self.close)

        style = ttk.Style(window)
        style.theme_use('clam')
        style.configure('TButton', font=(self.face, 11), padding=(15, 8), relief='flat',
                        foreground=INK, background='#E6F3F2', borderwidth=0, focuscolor=TEAL)
        style.map('TButton', background=[('disabled', BG), ('active', '#CEE8E6')],
                  foreground=[('disabled', '#718993')])
        style.configure('Main.TButton', background=TEAL, foreground=WHITE)
        style.map('Main.TButton', background=[('disabled', '#DFE9EB'), ('active', '#005E59')],
                  foreground=[('disabled', '#58717A'), ('!disabled', WHITE)])

        header = tk.Frame(window, bg=NAVY, padx=27, pady=18)
        header.pack(fill='x')
        icon = tk.Canvas(header, width=31, height=28, bg=NAVY, highlightthickness=0)
        icon.pack(side='left', padx=(0, 11))
        for i, color in enumerate(('#A3EEE1', '#7BDCD2', '#56C4BF')):
            icon.create_polygon(1+i*6, 3+i*9, 31-i*6, 3+i*9, 26-i*6, 9+i*9, 6+i*6, 9+i*9, fill=color)
        self.label(header, 'Wingless', 16, WHITE, True).pack(side='left')
        self.label(header, '   游戏数据工具', 14, '#D6ECEF').pack(side='left')
        self.label(header, 'beta1', 11, '#A3EEE1', True).pack(side='right')

        body = tk.Frame(window, padx=24, pady=20, bg=WHITE, highlightthickness=1,
                        highlightbackground=LINE)
        body.pack(fill='both', expand=True, padx=26, pady=(23, 12))
        self.label(body, '校验游戏数据或制作手机分卷', 15, INK, True).pack(anchor='w')
        self.label(body, f'{self.count} 个 WLD 分卷   ·   共 {size_text(total)}   ·   建议预留 8 GB 空间').pack(
            anchor='w', pady=(3, 18))
        self.selectors, self.entries = [], []
        for i, title in enumerate(('原始游戏目录', '分卷保存目录')):
            self.label(body, title, 11, INK, True).pack(anchor='w')
            row = tk.Frame(body, bg=WHITE)
            row.pack(fill='x', pady=(5, 15))
            button = ttk.Button(row, text='选择文件夹…', command=lambda n=i: self.choose(n))
            button.pack(side='right', padx=(10, 0))
            field = tk.Frame(row, bg='#F6F9FA', highlightthickness=1, highlightbackground=LINE)
            field.pack(fill='both', expand=True)
            entry = tk.Entry(field, textvariable=self.paths[i], state='readonly', relief='flat',
                             font=(self.face, 10), width=48, fg=INK, readonlybackground='#F6F9FA',
                             highlightthickness=0)
            entry.pack(fill='both', expand=True, padx=8)
            self.selectors.append(button)
            self.entries.append(entry)
        self.track = tk.Frame(body, height=6, bg=LINE)
        self.track.pack(fill='x', pady=(7, 13))
        self.fill = tk.Frame(self.track, bg=TEAL)
        self.status = self.label(body, '请选择原始游戏目录', 12, INK, True)
        self.status.pack(anchor='w')
        self.detail = self.label(body, '仅校验时无需选择保存目录。原始目录中应包含 formal_data 和 WinglessStory.wdb。')
        self.detail.configure(height=2, wraplength=560, justify='left')
        self.detail.pack(anchor='w', pady=(1, 12))
        actions = tk.Frame(body, bg=WHITE)
        actions.pack(fill='x')
        self.audit_button = ttk.Button(actions, text='校验游戏数据', command=lambda: self.start(True), state='disabled')
        self.audit_button.pack(side='left')
        self.details_button = ttk.Button(actions, text='查看问题', command=self.show_issues)
        self.stop = ttk.Button(actions, text='取消制作', command=self.cancel)
        self.start_button = ttk.Button(actions, text='开始制作', command=self.start,
                                       state='disabled', style='Main.TButton')
        self.start_button.pack(side='right')
        self.label(window, '全程在本机处理。已完成的分卷会先校验，原文件不会被覆盖。').pack(
            anchor='w', padx=28, pady=(0, 18))
        window.update_idletasks()
        window.minsize(max(640, window.winfo_reqwidth()), window.winfo_reqheight())

    def label(self, parent, text, size=10, color=MUTED, bold=False):
        return tk.Label(parent, bg=parent.cget('bg'), fg=color, text=text, anchor='w',
                        font=(self.face, size, 'bold' if bold else 'normal'))

    def show(self, title, detail, fraction=0, color=INK):
        self.status.configure(text=title, fg=color)
        self.detail.configure(text=detail)
        if fraction > 0:
            self.fill.place(relheight=1, relwidth=min(1, fraction))
        else:
            self.fill.place_forget()

    def choose(self, index):
        directory = filedialog.askdirectory(parent=self.window, mustexist=index == 0,
                                            title=('选择已解压的 beta1 游戏目录', '选择分卷保存目录')[index])
        if directory:
            self.paths[index].set(directory)
            self.entries[index].xview_moveto(1.0)
            if index == 0:
                self.clear_issues()
                self.audit_button.configure(state='normal')
                self.show('可以校验游戏数据', f'只读核对 {self.file_count:,} 个文件。制作手机分卷还需选择保存目录。')
            if all(path.get() for path in self.paths):
                self.start_button.configure(state='normal', text='开始制作')
                self.show('可以开始制作', '将在保存目录中生成分卷。如有同名文件，将先核对卷号和全部内容。')

    def clear_issues(self):
        self.issues = {}
        self.details_button.pack_forget()
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.destroy()
        self.dialog = None

    def show_issues(self):
        if self.dialog and self.dialog.winfo_exists():
            self.dialog.lift()
            return
        dialog = self.dialog = tk.Toplevel(self.window, bg=WHITE, padx=24, pady=20)
        dialog.title('Wingless  ·  校验结果')
        dialog.transient(self.window)
        self.label(dialog, f'有 {len(self.issues):,} 个文件需要检查', 14, RED, True).pack(anchor='w')
        self.label(dialog, '下列路径均相对于所选游戏目录。核对原始安装后，请重新校验。').pack(
            anchor='w', pady=(4, 12))
        frame = tk.Frame(dialog, bg=LINE, padx=1, pady=1)
        frame.pack(fill='both', expand=True)
        bar = ttk.Scrollbar(frame)
        bar.pack(side='right', fill='y')
        view = tk.Text(frame, width=74, height=14, wrap='char', relief='flat', padx=10, pady=8,
                       font=(self.face, 10), fg=INK, yscrollcommand=bar.set, spacing3=3)
        view.pack(fill='both', expand=True)
        bar.configure(command=view.yview)
        text = '\n'.join(f'{REASONS[reason]}    {name}' for name, reason in sorted(self.issues.items()))
        view.insert('1.0', text)
        view.configure(state='disabled')

        def copy_list():
            dialog.clipboard_clear()
            dialog.clipboard_append(text)
            copy.configure(text='已复制')

        copy = ttk.Button(dialog, text='复制清单', command=copy_list)
        copy.pack(side='left', pady=(15, 0))
        ttk.Button(dialog, text='关闭', command=dialog.destroy, style='Main.TButton').pack(
            side='right', pady=(15, 0))

    def progress(self, phase, index, done, total):
        # Worker thread. Only the main thread may access the Tk widgets.
        self.report = phase, index, done, total
        if self.cancelled.is_set():
            raise CancelledError()

    def start(self, audit=False):
        if self.job is not None or not self.paths[0].get() or not (audit or self.paths[1].get()):
            return
        self.auditing = audit
        self.clear_issues()
        for button in [self.start_button, self.audit_button, *self.selectors]:
            button.configure(state='disabled')
        self.stop.configure(state='normal', text='取消校验' if audit else '取消制作')
        self.stop.pack(side='left', padx=(10, 0))
        self.cancelled.clear()
        self.report = None
        source, target = (Path(path.get()) for path in self.paths)
        if audit:
            self.show('正在校验游戏数据', '逐个核对文件大小和 SHA-256。')
            self.job = self.worker.submit(data.verify_runtime, self.plan, source, self.progress)
        else:
            self.show('正在检查游戏目录', '先核对原始文件的位置与大小。')
            self.job = self.worker.submit(data.build_resumable, self.plan, source, target, self.progress)
        self.window.after(60, self.poll)

    def cancel(self):
        self.cancelled.set()
        self.stop.configure(state='disabled')
        self.status.configure(text='正在停止…')

    def poll(self):
        if not self.job.done():
            if self.report and not self.cancelled.is_set():
                phase, index, done, total = self.report
                if phase == 'audit':
                    self.show('正在校验游戏数据', f'已检查 {index:,} / {self.file_count:,} 个文件'
                              f'   ·   {done/total:.1%}', done / total)
                elif phase == 'check':
                    self.show('正在检查游戏目录', f'已检查 {done:,} / {total:,} 个文件', done / total)
                else:
                    title = '正在校验已有分卷' if phase == 'verify' else '正在制作分卷'
                    self.show(f'{title}   {index:03d} / {self.count:03d}',
                              f'已处理 {size_text(done)} / {size_text(total)}   ·   {done/total:.1%}', done / total)
            self.window.after(90, self.poll)
            return
        job, self.job = self.job, None
        self.stop.configure(state='disabled')
        self.stop.pack_forget()
        for button in [self.audit_button, *self.selectors]:
            button.configure(state='normal')
        self.start_button.configure(state='normal' if self.paths[1].get() else 'disabled')
        if self.auditing:
            self.auditing = False
            try:
                total, self.issues = job.result()
                if self.issues:
                    self.show(f'有 {len(self.issues):,} 个文件需要检查',
                              '点击「查看问题」可复制完整清单。原文件均已保留。', 1, RED)
                    self.details_button.pack(side='left', padx=(10, 0))
                else:
                    self.show('游戏数据校验通过', f'{total:,} 个数据文件均与 beta1 清单一致。未检查程序、PCK 和存档。', 1, TEAL)
            except CancelledError:
                self.show('校验已取消', '未修改任何文件。')
            if self.closing:
                self.close()
            return
        try:
            written = job.result()
            self.show('分卷已全部就绪', f'新建 {written} 卷，复用 {self.count-written} 卷。'
                      '请将分卷复制到手机，按卷号顺序导入。', 1, TEAL)
            self.start_button.configure(text='检查并补齐')
        except CancelledError:
            self.show('制作已取消', '已保留完成的分卷。再次选择相同目录即可继续制作。')
            self.start_button.configure(text='继续制作')
        except (OSError, ValueError) as error:
            self.show('制作未完成', explain(error), color=RED)
            self.start_button.configure(text='重试')
        if self.closing:
            self.close()

    def close(self):
        if self.job is not None:
            self.closing = True
            self.cancel()
        else:
            self.worker.shutdown()
            self.window.destroy()


def main():
    try:
        window = tk.Tk()
        files, _ = data.inventory()
        Maker(window, data.make_plan(files))
    except tk.TclError as error:
        sys.exit(str(error))
    except (OSError, ValueError, KeyError) as error:
        messagebox.showerror('清单不可用', '请从完整工具目录运行，并检查 assets/install.json。')
        sys.exit(str(error))
    window.mainloop()


if __name__ == '__main__':
    main()
