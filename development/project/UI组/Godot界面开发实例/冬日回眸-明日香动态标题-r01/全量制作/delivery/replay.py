"""Drain the same viewport sampler in a release-data process, without encoding another video."""
from compose import *
from movie import FRAMES,SIZE
from concurrent.futures import ThreadPoolExecutor
import threading,time

def consume(out,done):
    folder=out/'frames'
    with (out/'frames.sha256').open('x',encoding='ascii',newline='\n') as hashes:
        for n in range(FRAMES):
            path=folder/(str(n%3)+'.bin')
            until=time.monotonic()+(50 if not n else 20)
            while True:
                try:
                    if path.stat().st_size==SIZE+4:
                        b=path.read_bytes()
                        if len(b)==SIZE+4 and int.from_bytes(b[-4:],'little')==n+1:
                            hashes.write(hashlib.sha256(memoryview(b)[:-4]).hexdigest()+'  %04d\n'%n)
                            break
                except (FileNotFoundError,PermissionError):pass
                assert time.monotonic()<until and not done.is_set(),n
                time.sleep(0.002)
            ack=folder/'ack-next'
            ack.write_text(str(n+1),'ascii')
            for attempt in range(300):
                try:
                    os.replace(ack,folder/'ack')
                    break
                except PermissionError:time.sleep(.002)
            else:raise RuntimeError('Ack timeout')

def compare(out,launch):
    (out/'frames').mkdir()
    done=threading.Event()
    with ThreadPoolExecutor(max_workers=1) as pool:
        task=pool.submit(consume,out,done)
        try:result=launch()
        finally:done.set()
        task.result()
    return result

def audit(out):
    reference=T/'film02'
    measured=(out/'frames.sha256').read_bytes()
    previous=(reference/'frames.sha256').read_bytes()
    changed=[i for i,(a,b) in enumerate(zip(measured.splitlines(),previous.splitlines())) if a!=b]
    first=read(reference/'probe.json')['details']['movie']
    current=read(out/'probe.json')['details']['movie']
    manifest=dict(reference='film02',source=sha(reference/'frames.sha256'),packed=sha(out/'frames.sha256'),
        different=changed,clock_identical=first==current,actual=len(measured.splitlines()),pack=read(out/'pack-read.json')['sha256'])
    assert not (out/'comparison.json').exists()
    dump(out/'comparison.json',manifest)
    assert measured==previous and current==first and len(measured.splitlines())==FRAMES,(len(changed),changed[:5])
    print(manifest)

