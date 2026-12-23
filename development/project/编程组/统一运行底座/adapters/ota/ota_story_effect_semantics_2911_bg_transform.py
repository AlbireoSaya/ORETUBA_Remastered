"""OTA numeric-profile bg_blur semantics (camera zoom/turn with temporal blend).

The source name does not mean a spatial box blur. This module describes the
14 actual opcode49 numeric-profile sites; the same class's point-list forms
are separate and not silently accepted. The source trig table is explicit.
"""
from dataclasses import dataclass,field
import math
U32=0xffffffff
VERSION='ota-bg49-numeric-camera-2911/1'
def i32(x):
 x=int(x)&U32
 return x if x<0x80000000 else x-0x100000000
def number(x,default):
 if isinstance(x,str):return float(x)
 if x==0:return default
 raise ValueError('numeric profile expects source string or null pointer')
def easing(t,p):
 if p<0:return 1-math.pow(1-t,-p)
 if p>0:return math.pow(t,p)
 return t

@dataclass
class Camera:
 values:list
 trig:list
 width:int=800
 height:int=600
 cache_y:int|None=None
 start_tick:int=0
 cache_x:int=0x7fffffff
 cache_scale:float|None=None
 done:bool=False
 initial:list=field(default_factory=list)
 def __post_init__(self):
  if len(self.values)!=11 or len(self.trig)!=512:raise ValueError('native op49 frame/table shape')
  x,y,ss,sa,es,ea,duration,alpha,power,blend,bank=self.values
  self.x,self.y=i32(x),i32(y)
  self.scale0,self.scale1=number(ss,1),number(es,1)
  self.angle0,self.angle1=number(sa,0),number(ea,0)
  self.index0=math.trunc(self.angle0*-512);self.index1=math.trunc(self.angle1*-512)
  self.duration=(int(duration)&U32) or 1000
  self.alpha=int(alpha)&255;self.power=number(power,0);self.blend=int(blend)&255
  self.bank=int(bool(int(bank)&255));self.affine=self.index0!=0 or self.index1!=0
  if (self.scale0!=1 or self.index0!=0) and self.alpha<255:
   self.initial.append(self.frame(0,255,force=True))
  self.initial.append(self.frame(0,self.alpha,force=True))
 def frame(self,t,alpha=None,force=False):
  alpha=self.alpha if alpha is None else alpha
  scale=(self.scale1-self.scale0)*t+self.scale0
  if self.affine:
   index=math.trunc(i32(self.index1-self.index0)*t+self.index0)
   if not force and self.cache_x==index and self.cache_scale==scale:return None
   c=self.trig[index&511];s=self.trig[(index-128)&511]
   a=c*scale;b=-s*scale;cc=s*scale;d=a
   self.cache_x=index;self.cache_scale=scale
   return dict(kind='affine',matrix=[a,b,cc,d,self.x-(a*self.x+cc*self.y),self.y-(b*self.x+d*self.y)],alpha=alpha)
  if not force and self.cache_x==self.x and self.cache_y==self.y and self.cache_scale==scale:return None
  # Native 4A2260 writes Y into +120, does not initialize/write +124.
  # All actual numeric-profile stretch sites have X != Y, so the stale +124
  # cannot suppress a repeated frame there. Do not fabricate a known heap Y.
  self.cache_x=self.y;self.cache_scale=scale
  width=math.trunc(self.width*scale+0.5);height=math.trunc(self.height*scale+0.5)
  return dict(kind='stretch',pair=[width,height],left=self.x-math.trunc(self.x*scale+0.5),
              top=self.y-math.trunc(self.y*scale+0.5),source_rect=[0,0,self.width,self.height],alpha=alpha)
 def step(self,tick):
  if self.done:return dict(result=1,draw=None)
  tick=int(tick)&U32
  if self.start_tick==0:self.start_tick=tick
  elapsed=(tick-self.start_tick)&U32
  if self.alpha!=255 and elapsed<16:return dict(result=0,draw=None)
  if elapsed>=self.duration:
   self.done=True
   return dict(result=1,draw=None,final=self.geometry())
  t=easing(elapsed/self.duration,self.power)
  return dict(result=0,draw=self.frame(t))
 def geometry(self,host_x=0,host_y=0):
  """Native 4A24E0 final viewport fields; angle is turns, not radians."""
  z=self.scale1
  if z==0:raise ValueError('native geometry error1: zero scale')
  if self.angle1==0:
   left=math.trunc(self.x-self.x/z+0.5);top=math.trunc(self.y-self.y/z+0.5)
   w=math.trunc(self.width/z+0.5);h=math.trunc(self.height/z+0.5)
   return dict(kind='crop',left=left,top=top,width=w,height=h,rect=[left,top,left+w,top+h])
  k=math.trunc(self.angle1*-512);c=self.trig[k&511];s=self.trig[(k-128)&511]
  x=self.x-host_x;y=self.y-host_y
  return dict(kind='affine',left=math.trunc(x-z*(x*c+y*s)),top=math.trunc(y+z*(x*s-y*c-1)),
              angle_index=k,scale=z,angle_turns=self.angle1)
