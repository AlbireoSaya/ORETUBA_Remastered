"""Transport existing foreground pixels along the direction of the bangs."""
from reference import *
from creases import PATHS

def vec(row):
    return 'vec%d('%len(row)+','.join(f'{x:.7f}'.rstrip('0') for x in row)+')'


def fit(c,i):
    line,width,a,b=PATHS[c.slot][i]
    pts=np.array([tuple(map(float,q.split(','))) for q in line.split()])
    scale=c.size*c.scale/[800.,600.]
    half=(pts[-1]-pts[0])*.5
    centre=(pts[-1]+pts[0])*.5
    length=np.linalg.norm(half)
    axis=half/length
    normal=np.array([-axis[1],axis[0]])
    u=((pts-centre)@axis)/length
    y=(pts-centre)@normal
    curve=np.polynomial.polynomial.polyfit(u,y,min(5,len(pts)-1))
    err=y-np.polynomial.polynomial.polyval(u,curve)
    origin=((centre-c.shift+.5)/c.scale+np.array([c.left,c.top]))*(np.array([800.,600.])/c.size)
    return origin,scale,axis,length,curve,width,a,b,float(np.max(abs(err)))


def branch(c,i):
    centre,scale,axis,length,curve,width,left,right,error=fit(c,i)
    # Short inside wrinkles on the nose side occupy the same upper pocket.
    nose={(776,1):4.43,(777,1):3.82,(933,1):2.94,(935,1):2.52,
          (994,0):1.03,(994,1):.62,(996,1):1.51,(997,1):1.54}.get((c.slot,i),0.)
    return '''        if(i==%d) {
            key=%s;
            axis=%s;
            co=%s;
            last=%s;
            flow=%s;
        }'''%(i,vec([*centre,*scale]),vec([*axis,length,width]),vec(curve[:4]),vec([*curve[4:],left,right]),vec([nose,0.]))


def program(slots):
    branches=[]
    for n in slots:
        c=Card(n)
        branches.append('    if(iris_slot==%d) {\n%s\n    }'%(n,'\n'.join(branch(c,i) for i in range(len(c.eyes)))))
    return '''// Remove only the pen that belongs to this moving eyelid. The two
// source samples come from the same lock or the adjacent orbital skin.
vec4 crease_bank(sampler2D plate,vec2 p,int i,float t,out float beyond) {
    beyond=0.;
    vec4 key=vec4(0.);
    vec4 axis=vec4(0.);
    vec4 co=vec4(0.);
    vec4 last=vec4(0.);
    vec2 flow=vec2(0.);
'''+ '\n'.join(branches)+'''
    if(axis.z<.001) {return vec4(0.);}
    vec2 normal=vec2(-axis.y,axis.x);
    vec2 xy=(p-key.xy)*key.zw;
    float u=dot(xy,axis.xy)/axis.z;
    if(abs(u)>1.10) {return vec4(0.);}
    float q=co.x+u*(co.y+u*(co.z+u*(co.w+u*(last.x+u*last.y))));
    float slope=(co.y+u*(2.*co.z+u*(3.*co.w+u*(4.*last.x+5.*u*last.y))))/axis.z;
    float h=axis.w+flow.x*(1.-smoothstep(-.83,-.31,u));
    if(iris_slot==1068 || iris_slot==1070) {h+=1.63;}
    float d=dot(xy,normal)-q;
    beyond=(1.-smoothstep(-.045*axis.w,.78*axis.w,d))*(1.-smoothstep(.987,1.098,abs(u)));
    float alpha=(1.-smoothstep(.85*h,1.37*h,abs(d)))*(1.-smoothstep(.986,1.095,abs(u)));
    if(alpha<.001) {return vec4(0.);}
    vec2 ray=vec2(mix(last.z,last.w,smoothstep(-.82,.91,u)),1.);
    float advance=clamp(dot(normal-slope*axis.xy,ray),.58,2.4);
    vec2 step_uv=ray/(advance*key.zw*cg_sheet.zw);
    vec2 uv=(p-cg_sheet.xy)/cg_sheet.zw;
    vec3 outer=textureLod(plate,uv-step_uv*(1.56*h+d),0.).rgb;
    vec3 inside=textureLod(plate,uv+step_uv*(1.33*h-d),0.).rgb;
    float warm=smoothstep(.74,.92,min(outer.r,inside.r));
    warm*=1.-smoothstep(.084,.29,distance(outer,inside));
    vec3 raised=mix(outer,inside,warm*smoothstep(-.99,.98,d/h));
    bool carry=iris_slot==994||iris_slot==1068||iris_slot==1070||
        (i==1&&(iris_slot==776||iris_slot==777||iris_slot==933||iris_slot==935||iris_slot==996||iris_slot==997));
    if(carry) {
        vec2 atlas_uv=(p-iris_crop.xy)/iris_crop.zw;
        if(atlas_uv.x>0. && atlas_uv.x<1. && atlas_uv.y>0. && atlas_uv.y<1.) {
            vec4 strand=textureLod(iris_patch,atlas_uv,0.);
            // Both banks and the portion revealed under the old eyelash use
            // one cross-section, even on strong changes of hair colour.
            float band=smoothstep(-1.26*h,.14*h,d)*strand.a;
            raised=mix(raised,strand.rgb,band);
        }
    }
    return vec4(raised,alpha*smoothstep(.006,.073,t));
}

'''


def add_program(add,names,slots):
    from temple import guard, continue_side
    from contacts import paint as contact_fixes
    soft=names==['soft_lids']
    signature=('vec3 finish_eye' if soft else 'vec3 iris_local')+'(sampler2D plate, vec3 source, vec2 p, int i, float shut) {'
    where=' vec4 fill=textureLod(iris_patch,tile,0.);' if soft else '    vec4 pigment=textureLod(iris_patch,uv,0.);'
    tone='fill' if soft else 'pigment'
    continuation,paint=continue_side(slots)
    from rose import layer
    threads,lift,retouch=layer() if soft else ('','','')
    add(slots,names,signature,guard(slots)+continuation+threads+program(slots)+signature+'''
    float clear_eyelid=temple_gate(source,p,i);'''+paint+contact_fixes(slots)+'''
    if(clear_eyelid<.001) {return source;}
    float beyond=0.;
    vec4 bank=crease_bank(plate,p,i,shut,beyond);
    source=mix(source,bank.rgb,bank.a*clear_eyelid);'''+lift)
    add(slots,names,where,where+'\n    '+tone+'.a*=clear_eyelid;\n    '+tone+'.rgb=mix('+tone+'.rgb,source,beyond);'+retouch)
