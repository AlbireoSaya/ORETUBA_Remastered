"""Local receiver for the signed stereo mix, clock and raw RGB video.
Each recorder owns a fresh control pipe plus a private encoder pipe. Slow
encoders apply backpressure to MovieWriter. Frames are never discarded.
"""
from paths import *
import ctypes as C, ctypes.wintypes as W, subprocess as sp, struct, threading, uuid, time,msvcrt
BIN=ROOT/'临时/全年龄正式分章录制-20261211/发行/工具/ffmpeg-9.1-essentials_build/bin'
FF=BIN/'ffmpeg.exe'
PROBE=BIN/'ffprobe.exe'
k=C.WinDLL('kernel32',use_last_error=True)
def win(fn,ret,*args):
    fn.restype=ret
    fn.argtypes=args
    return fn
create=win(k.CreateNamedPipeW,W.HANDLE,W.LPCWSTR,W.DWORD,W.DWORD,W.DWORD,W.DWORD,W.DWORD,W.DWORD,W.LPVOID)
connect=win(k.ConnectNamedPipe,W.BOOL,W.HANDLE,W.LPVOID)
read=win(k.ReadFile,W.BOOL,W.HANDLE,W.LPVOID,W.DWORD,C.POINTER(W.DWORD),W.LPVOID)
close=win(k.CloseHandle,W.BOOL,W.HANDLE)
client_pid=win(k.GetNamedPipeClientProcessId,W.BOOL,W.HANDLE,C.POINTER(W.ULONG))
open_pipe=win(k.CreateFileW,W.HANDLE,W.LPCWSTR,W.DWORD,W.DWORD,W.LPVOID,W.DWORD,W.DWORD,W.HANDLE)
invalid=W.HANDLE(-1).value

class Stream:
    def __init__(self,out,quality='lossless',direct=True,proof=False):
        assert quality in ('lossless','rgb')
        self.out=out
        self.id=uuid.uuid4().hex
        self.path=r'\\.\pipe\WinglessMovie-'+self.id
        self.protocol=4 if direct and proof else (3 if direct else 2)
        self.handle=create(self.path,1|0x80000,8,1,1024,131072 if direct else 8<<20,1500,None)
        if self.handle==invalid:raise C.WinError(C.get_last_error())
        self.video=None
        if direct:
            self.video=create(self.path+'.rgb',1|0x80000,8,1,1024,8<<20,1500,None)
            if self.video==invalid:
                code=C.get_last_error()
                close(self.handle)
                raise C.WinError(code)
        self.done=threading.Event()
        self.live=threading.Event()
        self.status={'frames':0,'opened':False,'complete':False,
                     'quality':quality,'crf':0 if quality=='lossless' else 10,
                     'preset':'ultrafast' if quality=='lossless' else 'veryfast'}
        self.worker=threading.Thread(target=self.run,daemon=True)
        self.worker.start()
    def receive(self,buf,size):
        pos=0
        while pos<size:
            n=W.DWORD()
            if not read(self.handle,C.byref(buf,pos),size-pos,C.byref(n),None):
                raise C.WinError(C.get_last_error())
            if n.value==0:raise EOFError('No more frame data')
            pos+=n.value
    def run(self):
        enc=None
        try:
            if not connect(self.handle,None) and C.get_last_error()!=535:
                raise C.WinError(C.get_last_error())
            self.live.set()
            info=(C.c_uint32*9)()
            self.receive(info,36)
            pid=W.ULONG()
            if not client_pid(self.handle,C.byref(pid)):raise C.WinError(C.get_last_error())
            self.status.update(header=list(info),pid=pid.value)
            assert list(info)==[0x314f4657,self.protocol,pid.value,1440,1080,60,48000,2,800],list(info)
            self.status['opened']=True
            if self.video:
                # Both client endpoints have already opened before the hello.
                # Never let a second PID write pixels into this encoder.
                source=W.ULONG()
                if not client_pid(self.video,C.byref(source)) or source.value!=pid.value:
                    raise ValueError('video lane identity')
                if not connect(self.video,None) and C.get_last_error()!=535:
                    raise C.WinError(C.get_last_error())
                self.status['direct_pid']=source.value
            raw=(C.c_char*(1440*1080*4))() if self.protocol==2 else None
            pcm=(C.c_char*6400)()
            packet=(C.c_uint32*4)()
            view=memoryview(raw).cast('B') if raw is not None else None
            frames=0
            first=None
            with (self.out/'mix.s32').open('xb') as sound,(self.out/'encoder.log').open('xb') as log:
                while True:
                    self.receive(packet,16)
                    idx,n,fmt,ns=packet
                    if fmt in (14,15,24,25):
                        # A non-encoded pair for the OP-to-dialogue handoff.
                        samples=self.status.setdefault('handoff',[])
                        role='before' if fmt<20 else 'at'
                        channels=fmt%10-1
                        assert first is None and ns==6400 and n==1440*1080*channels
                        assert (role=='before' and not samples) or (role=='at' and len(samples)==1 and samples[0]['frame']+1==idx)
                        probe=(C.c_ubyte*(n+ns))()
                        self.receive(probe,n+ns)
                        file='cut-'+role+'.raw'
                        safe_write(self.out/file,bytes(probe))
                        samples.append({'file':file,'channels':channels,'frame':idx,'sha':digest(self.out/file)})
                        del probe
                        continue
                    if first is None:
                        samples=self.status.get('handoff',[])
                        if samples:assert len(samples)==2 and samples[1]['frame']==idx
                        first=idx
                        self.status.update(first_index=first)
                    if idx!=frames+first:raise ValueError('non-contiguous frames')
                    if not n:
                        if fmt or ns or frames==0:raise ValueError('incomplete recording')
                        if self.protocol==4:
                            proof=(C.c_ubyte*64)()
                            self.receive(proof,64)
                            self.status['source_rgb']=bytes(proof[:32]).hex()
                            self.status['source_pcm']=bytes(proof[32:]).hex()
                        break
                    assert ns==6400 and fmt in (4,5) and n==1440*1080*(fmt-1)
                    if self.protocol>=3 and fmt!=4:raise ValueError('RGB24 surface required')
                    if enc is None:
                        px='rgba' if fmt==5 else 'rgb24'
                        command=[str(FF),'-hide_banner','-loglevel','error','-nostdin','-n','-f','rawvideo','-framerate','60',
                                '-video_size','1440x1080','-pixel_format',px,'-i','pipe:0','-an','-filter_threads','1',
                                '-c:v','libx264rgb','-preset',self.status['preset'],'-crf',str(self.status['crf']),'-g','240','-bf','0','-threads','2',
                                '-pix_fmt','rgb24','-fps_mode','passthrough',str(self.out/'frames.mkv')]
                        opts=dict(stdout=sp.DEVNULL,stderr=log,creationflags=sp.CREATE_NO_WINDOW)
                        if self.video:
                            # Popen duplicates only this input handle. Close the
                            # receiver's copy so an encoder exit wakes the game.
                            fd=msvcrt.open_osfhandle(self.video,os.O_BINARY|os.O_RDONLY)
                            self.video=None
                            with os.fdopen(fd,'rb',buffering=0) as inlet:
                                enc=sp.Popen(command,stdin=inlet,**opts)
                        else:
                            enc=sp.Popen(command,stdin=sp.PIPE,**opts)
                        self.status['encoder_pid']=enc.pid
                        self.status.update(pixel_format=fmt,first_frame=time.time())
                    if fmt!=self.status['pixel_format']:raise ValueError('format switch')
                    if raw is not None:self.receive(raw,n)
                    self.receive(pcm,ns)
                    if view is not None and enc.stdin.write(view[:n])!=n:raise OSError('short video write')
                    sound.write(pcm)
                    frames+=1
                    self.status['frames']=frames
                if enc.stdin is not None:enc.stdin.close()
                if enc.wait(timeout=90)!=0:raise ValueError('encoder error')
            self.status.update(complete=True,last_frame=time.time(),end_index=first+frames)
        except Exception as exc:
            self.status.update(error=str(exc)[:450])
        finally:
            close(self.handle)
            if self.video:close(self.video)
            if enc and enc.poll() is None:
                enc.kill()
                enc.wait(timeout=15)
            self.done.set()
    def finish(self):
        if not self.live.is_set() and not self.done.is_set():
            # Wake the server if the game exited before registering MovieWriter.
            probe=open_pipe(self.path,0x40000000,0,None,3,0,None)
            if probe!=invalid:close(probe)
        self.worker.join(100)
        assert self.done.is_set()
        save_json(self.out/'stream.json',self.status)
        return self.status
