"""Measure fresh session setup before allowing actual visits."""
import offline
from meter import instrument,spans,load,edit,QA,sys
from track import details
base=offline.code

def measure(label):
    helper,out,full=instrument(label,r'^(formal|fast)/')
    def code(mode):
        raw=base(mode).decode()
        raw=edit(raw,'\tdata=load("res://fast/data.gd")','\tif not _check(ProjectSettings.load_resource_pack("'+helper.as_posix()+'"),"measure"):return\n\tdata=load("res://fast/data.gd")')
        raw=edit(raw,'\tfor i in 10:\n\t\tvar holder=', '''	var meter=load("res://fast/qa_span.gd")
	for i in 3:
		meter.arm()
		var holder=''')
        raw=edit(raw,'\t\tvar rows:=_state_of(holder)','\t\tmeter.flush(output.path_join(str(i)+".spans"))\n\t\tvar rows:=_state_of(holder)')
        return raw.encode()
    offline.code=code
    r=offline.evaluate('entrance',label)
    for i in (0,2):
        items=spans(label,QA/'runs'/label/(str(i)+'.spans'))
        d=details(items,0,1<<44)
        print(i,[(k.rsplit('/',1)[-1],round(v/1000,1))for k,v in d['own'][:12]])
if __name__=='__main__':measure(sys.argv[1])
