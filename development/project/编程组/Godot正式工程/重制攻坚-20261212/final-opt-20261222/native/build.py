"""Compile against the header dumped by the project's own Godot SDK."""
import sys,os,subprocess,hashlib,json
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent))
from paths import LAB,QA,ROOT,lower_priority,digest
dev=LAB/'开发工具'
zig=dev/'zig-0.14.1/ziglang/zig.exe'
def compile_native():
    lower_priority()
    cache=dev/'cache'
    cache.mkdir(exist_ok=True)
    env=os.environ.copy()
    env.update(ZIG_GLOBAL_CACHE_DIR=str(cache/'global'),ZIG_LOCAL_CACHE_DIR=str(cache/'local'),TEMP=str(cache),TMP=str(cache),TMPDIR=str(cache))
    out=QA/'native'
    out.mkdir(exist_ok=True)
    dll=out/'WinglessRaster.dll'
    args=[str(zig),'cc','-target','x86_64-windows-gnu','-march=x86_64','-O3','-fno-fast-math','-ffp-contract=off','-s','-Wall','-Wextra','-Werror','-shared','-I',str(dev),str(here/'raster.c'),'-o',str(dll)]
    args.append('-lbcrypt')
    child=subprocess.run(args,env=env,cwd=cache,capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    if child.returncode:
        print(child.stdout.decode('utf8','replace')[:1024],child.stderr.decode('utf8','replace')[:1500])
        raise SystemExit(child.returncode)
    data={k.name:digest(k)for k in (zig,dev/'gdextension_interface.h',dev/'extension_api.json',here/'raster.c',*sorted(here.glob('*.inc')),dll)}
    print(data,dll.stat().st_size)
    (out/'build.json').write_text(json.dumps(data,indent=2),'utf8')
if __name__=='__main__':compile_native()
