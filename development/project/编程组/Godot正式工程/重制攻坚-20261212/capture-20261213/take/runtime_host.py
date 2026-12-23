"""Shared private Movie Maker host. Keep the published tree physically independent."""
import contextlib, hashlib, json, msvcrt, os, runpy, shutil, stat, sys, time, zipfile
from pathlib import Path

src = Path(__file__).resolve().parent
ROOT = src.parents[6]
T = ROOT / '临时/翼重制攻坚-20261212'
JOBS = T / 'J1'
media = ROOT / '成品/我们没有翅膀 重制版'
sdk = ROOT / '工具/Godot便携/4.7.2-stable/Godot_v4.7.2-stable_win64.exe'
archive = ROOT / '工具/Godot便携/EIRTeam-FFmpeg-84ea333/eirteam-ffmpeg-84ea333.zip'
debug = 'libgdffmpeg.windows.template_debug.x86_64.dll'
pck = media / 'Wingless.pck'
pin = 'd672a5c286a76c03b1ed06f9b0f2664348140b9da8bd6283218303b84a0c8814'
published = {
    pck.name: pin,
    'avcodec-60.dll': 'be1909c25afc88c6b54daa1372ef9fe402518b4459a6f09bf513c17b062c6f46',
    'avfilter-9.dll': '5bd684f98cfe0f0d9adf410ffa8a97efbdd0ebd6b830ffb2561d5dd337b8bc33',
    'avformat-60.dll': 'be395e0b846690841c152c019d746207af9b595bdbd0ae5dba55ce1e1306aa39',
    'avutil-58.dll': 'e2d6add09e9aa735ce7a9dc3b25cb00151d412556b1a1da0dea1a8b597729a98',
    'libgdffmpeg.windows.template_release.x86_64.dll': '848cf640f8beebeb8ed0458706b352141499f1fc2ee065403dcef470a91ab4fa',
    'swresample-4.dll': 'ef963e60786af7523ef3d83feeee3d11ca45672a58845ad30c11f5573bca8146',
    'swscale-7.dll': '81050c2d623c8834d9af9a8cc6244b9e5c6e901e53cd288214178b3447fbee73',
}
hashes = {**published, sdk.name: 'ab1824f85bfd8e0e4128182c000c4003a3e042245b2967848d089b2a04b22424',
          debug: '2c7132616b2a9176e85b9ef34ae599ca1f99a61b6f5abcd4905615b9aa5fa5ac'}
PROFILE = 'Wingless/Candidate-20261212-RC02'
seed = JOBS / 'host-dev/seed-d672a5c286a7'
private = ROOT / '临时/Godot-Win64冷启动-20261203-win_cold_baseline/measure.py'
gate_path = src.parents[3] / '统一运行底座/tools/vendor/dev_pipeline_v2.py'


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def save(path, data):
    with path.open('x', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, indent=2, ensure_ascii=False, sort_keys=True)
        f.write('\n')


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


@contextlib.contextmanager
def heavy():
    # Same shared seat as release/common.py, without importing old build recipes.
    gate = runpy.run_path(str(gate_path))['heavy_slot']
    start = time.monotonic()
    while time.monotonic() - start < 900:
        with gate() as yes:
            if yes:
                yield
                return
        time.sleep(3)
    raise TimeoutError('Shared Windows seat busy')


def workspace_path(value, *, file=False, directory=False):
    path = Path(os.path.abspath(value))
    path.relative_to(ROOT)
    for component in (path, *path.parents):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        require(not (stat.S_ISLNK(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT),
                'Reparse point: ' + str(component))
    resolved = path.resolve()
    require(resolved.is_relative_to(ROOT.resolve()), 'Outside workspace')
    require(not file or resolved.is_file(), 'Input missing: ' + str(path))
    require(not directory or resolved.is_dir(), 'Directory missing: ' + str(path))
    return resolved


def output_path(value):
    require(value.is_absolute(), 'Absolute job path required')
    out = workspace_path(value)
    require(out.is_relative_to(JOBS) and out != JOBS and not out.is_relative_to(seed.parent),
            'Need a non-cache job directory inside J1')
    return out


def prepare_seed():
    """One verified copy per file. A crashed partial copy is never published."""
    for name in ('formal_data/流程图/产品入口.json', 'formal_data/执行稿/r07/manifest.json', 'np-media/index.json'):
        workspace_path(media / name, file=True)
    require(not (media / 'override.cfg').exists(), 'Unexpected published override')
    for name, expected in published.items():
        item = workspace_path(media / name, file=True)
        require(item.stat().st_nlink == 1 and digest(item) == expected, 'Published file drift: ' + name)
    require(digest(workspace_path(sdk, file=True)) == hashes[sdk.name], 'SDK drift')
    workspace_path(seed).mkdir(exist_ok=True, parents=True)
    with workspace_path(seed / 'create.lock').open('a+b') as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_LOCK, 1)
        for name, expected in hashes.items():
            target = workspace_path(seed / name)
            if not target.exists():
                require(shutil.disk_usage(seed).free > 536870912, 'Low seed volume space')
                tmp = target.with_suffix(target.suffix + '.' + str(os.getpid()) + '.part')
                with tmp.open('xb') as f:
                    if name == debug:
                        with zipfile.ZipFile(workspace_path(archive, file=True)) as z:
                            with z.open('addons/ffmpeg/win64/' + name) as source:
                                shutil.copyfileobj(source, f)
                    else:
                        with (sdk if name == sdk.name else media / name).open('rb') as source:
                            shutil.copyfileobj(source, f)
                require(digest(tmp) == expected, 'Seed copy drift: ' + name)
                tmp.rename(target)
            require(digest(target) == expected, 'Seed drift: ' + name)
            if name != debug:
                require(not target.samefile(sdk if name == sdk.name else media / name), 'Shared source identity')
        receipt = seed / 'hashes.json'
        if not receipt.exists():
            save(receipt, hashes)
        require(json.loads(receipt.read_bytes()) == hashes, 'Seed manifest mismatch')
    return seed


def stage_host(out, observer, autoload, keyframe=64):
    cache = prepare_seed()
    game = out / 'host'
    game.mkdir()
    addon = game / 'addons/ffmpeg/win64'
    addon.mkdir(parents=True)
    for name in hashes:
        targets = [addon] if name == debug else [game, addon] if name.endswith('.dll') else [game]
        for folder in targets:
            os.link(cache / name, folder / name)
    shutil.copyfile(observer, game / observer.name)
    shutil.copyfile(__file__, out / 'runtime_host.py')
    (game / 'override.cfg').write_text(
        f'[autoload]\n{autoload}="*res://{observer.name}"\n[editor]\nmovie_writer/mix_rate=48000\n'
        'movie_writer/video_quality=0.95\nmovie_writer/ogv/audio_quality=0.90\n'
        f'movie_writer/ogv/encoding_speed=4\nmovie_writer/ogv/keyframe_interval={keyframe}\n', encoding='utf8')
    return game


def isolated(out):
    env = {}
    for key, folder in dict(APPDATA='roaming', LOCALAPPDATA='local', TEMP='temp', USERPROFILE='home').items():
        (out / folder).mkdir()
        env[key] = str(out / folder)
    env.update(TMP=env['TEMP'], WINGLESS_FORMAL_TEST_PROFILE=env['APPDATA'], J1_OUT=str(out))
    profile = out / 'roaming' / PROFILE
    profile.mkdir(parents=True)
    (profile / 'content-rating.cfg').write_text('[content]\nall_ages=true\n', encoding='utf8')
    return env


def launcher(out, game):
    m = runpy.run_path(str(private))
    if not (ROOT / '.codex/agents/run-editor-easy.py').is_file():
        def bridge(root):
            require(root == ROOT, 'Workspace mismatch')
            return workspace_path
        m['LAUNCH']['_load_base']().bridge_workspace_path = bridge
    m['Probe'](out, False, False, game, False, False, False, False).bind_launcher(True)
    return m


def command(game, movie):
    return [str(game / sdk.name), '--main-pack', (game / pck.name).as_posix(), '--log-file',
            (movie.parent / 'engine.log').as_posix(), '--rendering-driver', 'opengl3',
            '--resolution', '1280x960', '--disable-vsync', '--audio-driver', 'Dummy',
            '--fixed-fps', '60', '--write-movie', movie.as_posix(), '--',
            '--formal-data-root=' + (media / 'formal_data').as_posix(),
            '--np-r10-media-root=' + (media / 'np-media').as_posix()]
