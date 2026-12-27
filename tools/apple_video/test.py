"""Test the C/Godot bridge with a Linux stand-in or synthetic silent MP4 on a Mac."""
import argparse
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
NATIVE = ROOT / 'native'
SOURCE = NATIVE / 'apple_video'


def check_simulator(path):
    sys.path.insert(0, str(HERE.parent))
    import native_ports
    fat = path.read_bytes()
    if struct.unpack_from('>II', fat) != (0xcafebabe, 2):
        raise ValueError('expected a two-architecture Apple archive')
    expected = {(0x01000007, 3), (0x0100000c, 0)}
    for i in range(2):
        cpu, sub, start, size, align = struct.unpack_from('>5I', fat, 8 + 20*i)
        if (cpu, sub) not in expected or start+size > len(fat) or align > 31 or start % (1 << align):
            raise ValueError('invalid simulator slice')
        expected.remove((cpu, sub))
        archive = fat[start:start+size]
        native_ports.check_ios_archive(archive, cpu, simulator=True)
        if b'_wingless_apple_video_init' not in archive or b'_wl_video' not in archive:
            raise ValueError('incomplete player archive')
    print('Verified x86_64 and arm64 iOS 15 Simulator player archives')


def run(real, candidate):
    with tempfile.TemporaryDirectory(prefix='wingless-player-') as tmp:
        root = Path(tmp)
        (root / 'invalid.mp4').write_bytes(b'not a movie')
        if real:
            # Use Xcode's own SDK. No media from an installation is opened.
            library = root / 'libWinglessAppleVideo.dylib'
            if candidate:
                shutil.copy(candidate, library)
            else:
                sys.path.insert(0, str(HERE.parent))
                from apple_video import build
                build.build('macos', library, 'zig', xcode=True)
            platform = 'macos'
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i',
                            'testsrc2=size=64x48:rate=24', '-f', 'lavfi', '-i',
                            'anullsrc=channel_layout=mono:sample_rate=44100',
                            '-t', '0.6', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                            '-c:a', 'aac', '-threads', '1', root / '色块.mp4'], check=True)
            if not candidate:
                faults = root / 'test-faults'
                subprocess.run(['xcrun', '--sdk', 'macosx', 'clang', '-std=c11', '-fobjc-arc',
                                '-fobjc-exceptions', '-Wno-deprecated-declarations', '-I', SOURCE,
                                HERE / 'test_faults.m', '-framework', 'AVFoundation', '-framework',
                                'Foundation', '-framework', 'CoreMedia', '-framework', 'CoreVideo',
                                '-framework', 'CoreFoundation', '-o', faults], check=True)
                subprocess.run([faults, root / '色块.mp4'], check=True, timeout=20)
                print('Verified reader exception cleanup')
        else:
            library = root / 'libTest.so'
            platform = 'linux'
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-fPIC', '-shared',
                            '-I', NATIVE / 'include', '-I', SOURCE, SOURCE / 'bridge.c',
                            HERE / 'test_reader.c', '-o', library], check=True)
        (root / 'test.gdextension').write_text(
            '[configuration]\nentry_symbol="wingless_apple_video_init"\ncompatibility_minimum="4.7"\n'
            f'[libraries]\n{platform}="res://{library.name}"\n')
        (root / 'project.godot').write_text('config_version=5\n[application]\nconfig/name="Test Video"\n')
        shutil.copy(ROOT / 'game/ports/apple_video.gd', root)
        shutil.copy(HERE / 'test.gd', root)
        result = subprocess.run([
            os.environ.get('GODOT', 'godot'), '--headless', '--audio-driver', 'Dummy', '--fixed-fps', '60',
            '--path', root, '--script', 'res://test.gd',
        ], cwd=root, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=20,
            env=dict(os.environ, XDG_DATA_HOME=tmp, HOME=tmp))
        print(result.stdout)
        if (result.returncode or 'ERROR:' in result.stdout or 'Verified VideoStream' not in result.stdout
                or 'Verified broken input handling' not in result.stdout):
            raise SystemExit('VideoStream test failed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--real', action='store_true', help='macOS with Xcode, Godot and FFmpeg')
    mode.add_argument('--library', type=Path, help='test a supplied macOS dylib on a Mac')
    mode.add_argument('--simulator', type=Path, help='inspect both slices of a Simulator archive')
    args = parser.parse_args()
    if args.simulator:
        check_simulator(args.simulator)
    else:
        run(args.real or bool(args.library), args.library)
