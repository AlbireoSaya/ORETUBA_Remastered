"""Lower ends of the existing five card-specific locks."""
from base import section,edit,emit


def adjustments():
    rows=[]
    for s,program in ((476,'basic'),(477,'paper')):
        old=section(program,'    if(iris_slot==%d && i==1) {'%s)
        # The old crossfade began over the last two burnt red pixels of
        # the original pen. Fade only once the pale lock has resumed.
        new=old.replace('126.16,128.15','127.48,129.83')
        if s==477:
            new=new.replace('-3.15,-1.12','-3.42,-.74')
        rows.append(edit([s],program,old,new))

    # A slanted hair must meet its continuation below the old brush. The
    # two poses differ in how far the warm open stroke extends underneath.
    old=section('basic','    if((iris_slot==469||iris_slot==470) && i==0) {')
    new=old.replace('191.1,193.69,p.y','first?193.24:192.52,first?195.88:194.88,p.y')
    new=new.replace('side-.74,side+.51','side-.85,side+.81')
    new=new.replace('float far_side=',"""side-=(first?.077:.186)*max(0.,p.y-190.);
        float far_side=""")
    rows.append(edit([469,470],'basic',old,new))

    # One remaining low-coverage mark in the 600-wide KOB27B crop. The
    # 800-wide card has its own patch and no mark at this position.
    old=section('basic','    if(iris_slot==615 && i==1) {\n        float sx=')
    new=old.replace('        float along=',"""        if(cg_sheet.z<700.) {
            float nick=smoothstep(303.5,305.12,p.y)*(1.-smoothstep(307.51,309.44,p.y));
            nick*=1.-smoothstep(.016,1.09,abs(art_x-533.5));
            band=max(band,nick);
        }
        float along=""")
    rows.append(edit([615],'basic',old,new))
    return rows


if __name__=='__main__':
    emit('r01',adjustments())
