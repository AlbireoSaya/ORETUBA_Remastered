"""Retain the lash and paper highlights while a lock is uncovered."""
import sidelocks
from positions import *

def polish(b):
    for (n,i),segments in b.parts.items():
        if (n,i)==(178,2):
            for k,(kind,args) in enumerate(segments):
                if kind=='under' and args[0][0]==148.02:
                    # The original layer has a very thin gold light here.
                    # Sample it between the two roots, at its full width.
                    args[1]=(103.93,116.27,.50,.92)
        if (n,i)==(176,2):
            segments.insert(0,('under',[(88.51,143.08,10.47,6.62),(87.55,129.1,-.44,.843)]))
        if (n,i)==(175,1):
            segments.insert(0,('under',[(88.7,102.51,17.78,5.35),(90.46,94.7,.65,.95)]))
        if (n,i)==(184,1):
            segments.insert(0,('under',[(120.11,114.36,19.41,5.56),(119.,104.38,.17,.99)]))
        if (n,i)==(184,2):
            segments.insert(0,('under',[(153.14,137.1,13.35,10.75),(137.18,110.42,.44,.93)]))
    return b

def relief():
    head='        float strength=start*pen.a*tint*mix(1.,below.a,relax);'
    out=[]
    for shader,slots in [('basic',[175,176,184]),('soft_lids',[178])]:
        test=' || '.join('iris_slot=='+str(n) for n in slots)
        block='        if('+test+') {tint*=smoothstep(.79,.942,colour.r);}\n'
        out.append(dict(slots=slots,files=[shader+'.gdshader'],before=head,after=block+head))
    return out
def edits():return sidelocks.prior()+polish(sidelocks.register()).entries()+relief()