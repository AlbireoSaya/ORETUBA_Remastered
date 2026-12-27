"""Build the Apple player using Xcode or Zig 0.14.1. No external SDK download."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

TOOLS = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    sys.path.insert(0, str(TOOLS))
import native_ports

NATIVE = TOOLS.parent / 'native'
SOURCE = NATIVE / 'apple_video'
NAME = 'libWinglessAppleVideo'
TARGETS = ('macos', 'ios-arm64', 'ios-simulator')
# Cross-link against the public runtime symbols actually used by reader.m.
# The .tbd files are ephemeral link descriptions with no implementation.
IMPORTS = {
    'objc': '''objc_alloc objc_autoreleasePoolPop objc_autoreleasePoolPush objc_begin_catch
        objc_end_catch objc_msgSend objc_msgSend_stret objc_release objc_retain
        objc_retainAutoreleasedReturnValue objc_storeStrong OBJC_EHTYPE_id __objc_personality_v0''',
    'Foundation': '''OBJC_CLASS_$_NSArray OBJC_CLASS_$_NSDictionary OBJC_CLASS_$_NSNumber
        OBJC_CLASS_$_NSString OBJC_CLASS_$_NSURL''',
    'AVFoundation': '''OBJC_CLASS_$_AVURLAsset OBJC_CLASS_$_AVAssetReader
        OBJC_CLASS_$_AVAssetReaderTrackOutput OBJC_CLASS_$_AVAssetReaderAudioMixOutput
        AVMediaTypeAudio AVMediaTypeVideo AVFormatIDKey AVNumberOfChannelsKey AVSampleRateKey
        AVLinearPCMBitDepthKey AVLinearPCMIsFloatKey AVLinearPCMIsBigEndianKey AVLinearPCMIsNonInterleaved''',
    'CoreFoundation': 'CFRelease',
    'CoreMedia': '''CMBlockBufferCopyDataBytes CMBlockBufferGetDataLength CMSampleBufferGetDataBuffer
        CMSampleBufferGetImageBuffer CMSampleBufferGetNumSamples CMSampleBufferGetPresentationTimeStamp
        CMTimeGetSeconds CMTimeMakeWithSeconds''',
    'CoreVideo': '''CVPixelBufferGetBaseAddress CVPixelBufferGetBytesPerRow CVPixelBufferGetHeight
        CVPixelBufferGetPixelFormatType CVPixelBufferGetWidth CVPixelBufferLockBaseAddress
        CVPixelBufferUnlockBaseAddress kCVPixelBufferPixelFormatTypeKey''',
}


def write_imports(root):
    for name, symbols in IMPORTS.items():
        version = 'C' if name == 'Foundation' else 'A'
        install = ('/usr/lib/libobjc.A.dylib' if name == 'objc' else
                   f'/System/Library/Frameworks/{name}.framework/Versions/{version}/{name}')
        exports = ', '.join(f"'_{symbol}'" for symbol in symbols.split())
        (root / f'lib{name}.tbd').write_text(f"""--- !tapi-tbd
tbd-version: 4
targets: [ arm64-macos, x86_64-macos ]
install-name: '{install}'
exports:
  - targets: [ arm64-macos, x86_64-macos ]
    symbols: [ {exports} ]
...
""", encoding='ascii')


def compile_one(target, root, zig, xcode):
    root.mkdir()
    mobile = target.startswith('ios-')
    simulator = target.startswith('ios-simulator-')
    result = root / (NAME + ('.a' if mobile else '.dylib'))
    triple = native_ports.TRIPLES[target]
    flags = ['-std=c11', '-O2', '-g0', '-fPIC', '-fvisibility=hidden',
             '-I', NATIVE / 'include', '-Wall', '-Wextra', '-Werror', '-Wno-deprecated-declarations']
    if xcode:
        sdk = 'iphonesimulator' if simulator else 'iphoneos' if mobile else 'macosx'
        host = ['xcrun', '--sdk', sdk]
        sysroot = subprocess.check_output(host + ['--show-sdk-path'], text=True).strip()
        minimum = {'iphonesimulator': '-mios-simulator-version-min=15.0',
                   'iphoneos': '-miphoneos-version-min=14.0', 'macosx': '-mmacosx-version-min=11.0'}
        cc = host + ['clang', '-arch', target.rsplit('-', 1)[1], '-isysroot', sysroot, minimum[sdk]]
    else:
        cc = [zig, 'cc', '-target', triple, '-DWL_CROSS', '-ffreestanding']
    subprocess.run(cc + flags + ['-c', SOURCE / 'bridge.c', '-o', 'bridge.o'], cwd=root, check=True)
    subprocess.run(cc + flags + ['-fobjc-arc', '-fobjc-exceptions', '-c', SOURCE / 'reader.m',
                                 '-o', 'reader.o'], cwd=root, check=True)
    objects = ['bridge.o', 'reader.o']
    if mobile:
        cmd = (host + ['libtool', '-static', '-o'] if xcode else [zig, 'ar', '--format=darwin', 'rcs'])
        cmd += [result] + objects
    else:
        install = '@rpath/' + result.name
        if xcode:
            cmd = cc + ['-dynamiclib', '-o', result, '-install_name', install, '-lobjc',
                        '-Wl,-headerpad_max_install_names'] + objects
            for name in IMPORTS:
                if name != 'objc':
                    cmd += ['-framework', name]
        else:
            write_imports(root)
            cmd = [zig, 'build-lib', '-target', triple, '-dynamic', '-lc', '-OReleaseFast', '-fstrip',
                   '-fPIC', '-femit-bin=' + str(result), '--name', 'WinglessAppleVideo', '-install_name',
                   install, '-headerpad_max_install_names', *objects, '-L.', *('-l' + n for n in IMPORTS)]
    subprocess.run(cmd, cwd=root, check=True)
    if b'_wingless_apple_video_init' not in result.read_bytes():
        raise ValueError('missing extension entry point')
    return result


def build(target, output, zig, xcode=False):
    if target not in TARGETS:
        raise ValueError(f'expected one of {TARGETS}')
    if not xcode and os.path.dirname(zig):
        zig = str(Path(zig).resolve())
    if not xcode and subprocess.check_output([zig, 'version'], text=True).strip() != '0.14.1':
        raise ValueError('expected Zig 0.14.1')
    header = NATIVE / 'include/gdextension_interface.h'
    if hashlib.sha256(header.read_bytes()).hexdigest() != json.loads((NATIVE / 'inputs.json').read_bytes())[header.name]:
        raise ValueError('unexpected Godot C ABI header')
    with tempfile.TemporaryDirectory(prefix='wingless-apple-video-') as tmp:
        root = Path(tmp)
        if target in ('macos', 'ios-simulator'):
            combine = native_ports.universal if target == 'macos' else native_ports.universal_static
            result = combine([compile_one(target + '-' + arch, root / arch, zig, xcode)
                              for arch in ('x86_64', 'arm64')])
        else:
            result = compile_one(target, root / target, zig, xcode).read_bytes()
            native_ports.check_ios_archive(result, 0x0100000c, simulator=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('xb') as fp:
        fp.write(result)
    print(output, hashlib.sha256(result).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', choices=TARGETS, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--xcode', action='store_true', help='compile against the installed Apple SDK')
    parser.add_argument('--zig', default=os.environ.get('ZIG', 'zig'))
    args = parser.parse_args()
    build(args.target, args.output, args.zig, args.xcode)
