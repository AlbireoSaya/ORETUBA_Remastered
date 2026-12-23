"""Read the actual packed application's exported settings without opening a game window."""
from title_patch import *
import light, subprocess, os, tempfile
folder=JOB/"headless-with-plugin"
folder.mkdir()
report=folder/"settings.json"
cmd=[str(light.EDITOR),"--headless","--audio-driver","Dummy","--main-pack",str(JOB/PCK),
     "--log-file",str(folder/"settings.log"),"--script",str(HERE/"check_settings.gd"),"--",str(report)]
with tempfile.TemporaryDirectory(dir=folder) as tmp:
    host=Path(tmp)
    os.link(light.EDITOR,host/"probe.exe")
    for dll in (T/"B2/release/rc02b/project/addons/ffmpeg/win64").glob("*.dll"):
        os.link(dll,host/dll.name)
    cmd[0]=str(host/"probe.exe")
    proc=subprocess.run(cmd,cwd=host,env=light.isolated(folder),stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT,timeout=45,creationflags=subprocess.CREATE_NO_WINDOW)
(folder/"console.log").write_bytes(proc.stdout)
print(proc.returncode,proc.stdout.decode("utf8","replace")[-800:])
require(proc.returncode==0 and b"ERROR:" not in proc.stdout,"Settings check failed")
result=read(report)
require(result["title"]==TITLE and result["profile"]==PROFILE and result["custom"] is True and
        Path(result["user_dir"])==folder/"roaming"/PROFILE and result["main"]=="res://formal/title_startup.tscn",
        "Wrong profile")
save(folder/"receipt.json",{"pck":digest(JOB/PCK),"settings":digest(report),"engine":digest(light.EDITOR),
     "probe":digest(HERE/"check_settings.gd"),"runner":digest(HERE/"check_settings.py")})
print(result)
