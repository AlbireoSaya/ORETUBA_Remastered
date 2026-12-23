from pathlib import Path
def prepare(runtime,request):
 p=Path(runtime)/'captures';p.mkdir(exist_ok=False)
 return {'request':request,'resourceRoots':{'textCapture':str(p)}}
