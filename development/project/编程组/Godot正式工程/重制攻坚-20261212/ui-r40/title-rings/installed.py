"""No probes or startup options. Isolate player data, use Windows title controls, quit normally."""
from build import v
import regression,sys
from deploy import CURRENT
assert v.digest(v.GAME/v.PACK)==CURRENT
label=v.name(sys.argv[1])
terminal=regression.run('rings11',label,'8:click=1296,935 1:key=0x1b 1:click=1296,935 1:click=950,628',noargs=True,personal=True,timeout=35,installed=True)
assert len(terminal['stages'])==4 and not terminal['timed_out'] and not terminal['errors']
v.emit(v.RUNS/label/'assertions.json',{'ok':True,'terminal':v.digest(v.RUNS/label/'terminal.json'),'installed':CURRENT})
