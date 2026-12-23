"""Address pencil-dark edges in the higher-contrast narrative grain.

Only the active guides explicitly marked below enter this branch. The colour
test distinguishes a red-brown stroke from an opaque lock for both cameras.
"""
from traces import *
from spans import drape
import corners
DEEP={175:[1,2],176:[1,2],178:[1,2],184:[1,2],186:[1,2],198:[1],200:[1],202:[1],204:[1],205:[1],
      459:[1,2],460:[1,2],464:[2],469:[1],470:[1,2],476:[1,2],477:[1,2],480:[2],481:[1,2],
      487:[1,2],488:[1,2],489:[1,2],491:[1,2],492:[1,2],623:[1],663:[1,2],951:[1,2]}
def bearing(k,i,z,vector,width,first,last):
    s=shot(k,i)
    j=np.arange(65);x=s.X
    pts=np.where((z[0,:,2]>.38)&(j>first-3)&(j<last+3))[0]
    if len(pts)<4:return
    Y=np.interp(j,pts,z[0,pts,0])
    Y+=.21*(blur(Y,1.26)-Y)
    a=unit((j-first+1.)/2.)*unit((last+1-j)/2.)
    tx,ty=np.linalg.inv(s.matrix)@np.array(vector)
    depth=ty-tx*np.gradient(Y,x)
    inv=np.where(depth<0.,-1.,1.)/np.maximum(.684*s.px,abs(depth))
    z[0,:,0]=np.where(a>.001,Y,z[0,:,0])
    z[0,:,1]=s.px*width;z[0,:,2]=a
    z[2,:,0]=-2.
    z[2,:,1]=np.clip(tx*inv,-1.79,1.79)
    z[2,:,2]=np.clip(ty*inv,-1.79,1.79)

def address(k,i,z):
    n=active[k]
    if i not in DEEP.get(n,[]):return
    if n==176 and i==1:
        drape(k,i,z,[(34,176),(41,157),(50,144),(61,135),(71,127),(82,120),(94,114),(107,110),(119,107),(128,106)],
               3.84,[.85,.92,.92,.88,.61,.55,.72,.77,.85,.91],reference=next(v for v in keys if active[v]==176))
    if n==186:
        if i==1:drape(k,i,z,[(32,172),(35,155),(41,145),(49,135),(55,129),(64,121),(74,115),(85,111),(99,108)],[3.,3.,3.3,3.3,3.45,3.66,3.75,3.84,3.67],[.9,.92,.94,.81,.79,.71,.66,.54,.49])
        else:bearing(k,i,z,(.37,1.),3.58,9,54)
    if n in (198,200):bearing(k,i,z,(-.63,1.),3.07,10,56)
    if n in (202,204,205):bearing(k,i,z,(-.51,1.),2.88,10,54)
    if n in (459,460):bearing(k,i,z,(1.25,1.),3.36,9,56)
    if n==464:bearing(k,i,z,(.56,1.),2.42,10,51)
    if n in (469,470):bearing(k,i,z,((.54 if i==1 else .38),1.),2.87,10,55)
    if n==663 and shot(k,i).program!='basic':return
    if n==663 and i==1:
        z[0,:,1]*=1.17
    if n==492 and i==1:
        j=np.arange(65)
        z[0,:,2]*=unit((j-6)/3.)*unit((60-j)/3.)
    if n==491 and i==1:z[0,41:56,1]/=1.16
    if n==491 and i==2:
        z[0,10:27,1]*=.93
    if n==623 and i==1:
        z[0,:,1]*=1.10
    if n==951:
        z[0,:,1]*=1.045
    z[2,:,0]=-3.

def calibrate(slots):
    anchor='            old=path.z*start*core*near_lash*solid*lift;'
    edit=anchor+'''
            if(below.r < -2.5) {
                // The narrow red centre is very dark on a high-contrast
                // plate. A verified pair of warm colours may differ by
                // more than a full unit of RGB distance.
                float warm=smoothstep(.14,.36,original.r);
                warm*=smoothstep(.0,.104,original.r-original.b+.053);
                warm*=smoothstep(.409,.716,high.r);
                float cast=smoothstep(.33,.73,high.g);
                float transfer=mix(solid*lift,1.,max(warm,cast));
                old=path.z*start*core*near_lash*transfer;
                // If both sides are skin, continue its warm slope into
                // the newly visible upper lid, not the eyelashes.
                vec3 bridge=mix(high,low,smoothstep(-1.17,1.92,dist));
                float related=smoothstep(.68,.91,min(high.r,low.r));
                related*=1.-smoothstep(.089,.272,length(high-low));
                restored=mix(restored,bridge,related);
            }'''
    out=[]
    for program in ['paper','basic','soft_lids','live','custom','aloft']:
        selected=sorted({q['slot'] for q in cfg if q['slot'] in slots and program in q['programs']})
        if selected:out.append(dict(slots=selected,files=[program+'.gdshader'],before=anchor,after=edit))
    return out
def details():
    edits=corners.edits()
    for edit in edits:
        if edit['slots']!=[491] or 'float extent=i==0?' not in edit['after']:continue
        head=edit['after'];base=head.index('            vec2 uv=lf_uv-');end=head.index('            colour=mix(colour,fill,away',base)
        # Sample above the native closed brush, below both original lines.
        # The clean section is already in the original iris crop. Its offset
        # across the two locks is substantially less than the upper donor's.
        edit['after']=head[:base]+'''            vec2 st=cg_sheet.xy+lf_uv*cg_sheet.zw;
            vec2 pitch=cg_sheet.zw/vec2(1440.563,1080.);
            vec2 drift=i==0?vec2(6.3,11.24):vec2(-3.84,10.7);
            vec2 q=(st+drift*pitch-iris_crop.xy)/iris_crop.zw;
            vec3 fill=textureLod(iris_patch,q,0.).rgb;
            float away=smoothstep(1.17*w,2.64*w,center-y);
'''+head[end:]
    return edits+calibrate(DEEP)
