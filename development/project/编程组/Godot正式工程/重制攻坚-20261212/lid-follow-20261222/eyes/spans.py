"""Direct registration of visibly crossed brush strokes on r10 eye grids.

The two directional components live in the eye basis, even on the jumping
concert layer. Occlusion data is per eye and never shared by screen side.
"""
from traces import *
from seam import ARC

def mode(header):
    old='        colour=mix(colour,restored,old*strength);'
    assert header.count(old)==1
    return header.replace(old,'''        if(below.r < -1.48) {
            // The artist drew the crease across these specific strands.
            // Sample the clean, upper section along its measured bearing.
            // Do not average a skin bank into the neighbouring lock.
            float core=1.-smoothstep(.628,1.166,abs(dist));
            float near_lash=smoothstep(.51*radius,1.23*radius,center-y);
            float front=1.-smoothstep(.60,.93,length(high-original));
            float valid=1.-smoothstep(.85,1.30,length(high-colour));
            float solid=mix(.76,1.,front);
            float lift=mix(.67,1.,valid);
            float keep=smoothstep(.105,.527,dist)*smoothstep(.49,.90,length(high-low));
            restored=mix(high,restored,.118*keep);
            old=path.z*start*core*near_lash*solid*lift;
            strength=1.;
        }
'''+old)

@lru_cache(None)
def wide(k,i):
    for folder in ('gallery10a','story10a','cg09','cs09','gallery11b','story11b','gallery13a','story13a','gallery15','story15','gallery18','story18','gallery19b','story19b','gallery21','story21'):
        path=T/'qa'/folder/'lids'
        if not (path/'result.json').is_file():continue
        for tag,v in receipt(path).items():
            if k==v['name']:return Shot(path,tag,i)
    raise KeyError((k,i))
def drape(k,i,z,points,span,angles,delta=(0.,0.),reference=None,mode=-2.):
    ref=wide(k,i) if reference is None else wide(reference,i)
    s=shot(k,i)
    assert np.any(z[3,:,3]),(k,i)
    u,v=np.array(points).T
    cx=u+ref.bx-s.bx-delta[0]
    cy=v+ref.by-s.by-delta[1]
    X,Y=s.reverse(cx,cy)
    assert np.all(np.diff(X)>0), (s.slot,i,np.round(X,2))
    j=s.X
    y=np.interp(j,X,Y)
    slope=np.gradient(y,j)
    a=unit((j-X[0]+s.px)/(2.36*s.px))*unit((X[-1]+s.px-j)/(2.36*s.px))
    if np.isscalar(angles):
        dx=np.ones(65)*angles
    else:
        dx=np.interp(j,X,angles)
    rays=np.linalg.inv(s.matrix)@np.stack([dx,np.ones(65)])
    depth=rays[1]-slope*rays[0]
    # An almost tangent foreground strand is continued with a shorter
    # stroke to keep the source on this side of the next visible shadow.
    width=np.interp(j,X,span) if not np.isscalar(span) else span
    reach=np.maximum(.56*s.px,depth)
    limit=np.maximum(.73*s.px,reach)
    z[0,:,0]=np.where(a>.0,y,z[0,:,0])
    z[0,:,1]=width*s.px
    z[0,:,2]=a
    z[2,:,0]=mode
    z[2,:,1]=rays[0]/limit
    z[2,:,2]=rays[1]/limit
    # A narrow chart does not have enough depth for long source projection.
    z[2,:,1:3]=np.clip(z[2,:,1:3],-1.75,1.75)
def draw(k,i,z):
    n=active[k]
    def line(points,width,angles,**kwargs):
        return drape(k,i,z,points,width,angles,**kwargs)
    if n==1143 and i==2:
        line([(72,105),(80,104.6),(90,103),(98,108.8),(106,111),(114,119),(121,126),(128,134),(134,144.6),(138,153),(140,161),(142,171)],
             [3.7,4.6,4.8,4.6,4.1,4.4,4.7,5.6,5.4,5.2,4.6,3.3],
             [-.92,-1.21,-1.18,-1.31,-1.45,-1.19,-1.,-.82,-.86,-1.11,-1.72,-1.94],delta=(1.3442,-7.9394))
    if n==491 and i==1:
        line([(32,208),(48,181),(65,162),(82,151),(99,143),(121,136),(140,132),(161,130),(179,131),(195,134),(211,139),(219,143)],
             [3.3,3.8,3.95,4.,4.4,4.4,4.5,4.7,5.6,5.5,4.7,3.6],
             [.39,.51,.54,.52,.57,.57,.43,.53,.37,.31,.39,.49])
    if n==491 and i==2:line(ARC[n,i][0],4.98,[.39,.17,.03,.02,-.14,-.08,-.12,-.19,-.21,-.30,-.42])
    if n==492 and i==2:
        line([(14,171),(37,156),(55,143),(74,135),(94,131),(115,128),(135,126),(155,124),(176,125),(197,128),(219,133),(241,143),(262,154)],
             [3.,3.7,4.1,3.8,4.3,4.5,4.6,4.6,4.6,4.85,4.1,4.,3.2],
             [.21,.16,.06,-.16,-.54,-.28,-.22,-.18,-.38,-.46,-.43,-.38,-.28])
    if n==615 and i==1:
        line(ARC[n,i][0],[3.7,4.1,4.1,4.3,4.7,5.1,4.68,5.23,5.62,5.3,4.1],
             [.11,.24,.33,.46,.54,.42,.41,.44,.43,.45,.39],
             reference=next(k for k in keys if active[k]==n))
    if n==615 and i==2:
        line([(21,171),(38,157),(56,148),(76,139),(95,134),(114,132),(133,133),(151,136),(170,141),(190,150),(209,165),(226,185),(233,194)],
             4.7,[-.19,-.12,-.11,-.18,-.16,-.09,-.14,-.15,-.16,-.15,-.13,-.13,-.12],
             reference=next(k for k in keys if active[k]==n))
    if n in (654,656) and i==1:
        line(ARC[n,i][0],4.93,[.14,.10,-.012,-.042,.03,.058,.024,-.31,-.56,-.65,-.64][:len(ARC[n,i][0])])
    if n in (652,653) and i==1:
        line([(38,209),(42,196),(47,183),(55,172),(65,160),(77,149),(90,141),(104,135),(116,131),(129,130)],4.7,[.95,.88,.97,.55,.36,.31,.46,.59,.64,.61])
    if n==658 and i==1:
        line([(34,180),(38,165),(46,151),(53,143),(61,135),(71,129),(80,125),(93,122),(105,122)],
             [2.6,3.,3.9,3.7,4.,4.6,4.75,4.98,4.2],[.84,.93,.96,.95,.83,.83,.82,.86,.9])
    if n==683 and i==1:
        line([(37,140),(40,130),(44,123),(49,118),(55,113),(60,110),(65,107),(71,104),(78,102),(85,101),(96,104)],
             [2.65,2.86,2.9,2.9,3.21,3.23,3.4,3.42,3.53,3.4,2.6],
             [.87,.85,.65,.53,.49,.37,.32,.71,.69,.78,.81])
    if n==1111 and i==1:
        line(ARC[n,i][0],4.8,[-.51,-.43,-.39,-.31,-.39,-.56,-.63,-.66,-.61,-.62])
    if n==1079 and i==1:
        line([(39,196),(48,178),(57,164),(67,151),(76,142),(85,136),(94,133.5),(104,134.1),(118,138.3),(127,143.6)],
              [3.,3.,3.4,3.5,3.9,3.9,4.,4.,3.7,3.2],[.4,.43,.46,.47,.46,.34,.23,.16,.12,.27])
    if n==176 and i==2:
        line([(30,198),(36,183),(44,171),(54,159),(65,150),(78,143),(90,135),(103,129),(118,124),(132,121),(145,120),(157,121),(165,124)],
             [3.1,3.4,4.4,4.5,4.8,4.5,4.3,4.4,4.3,4.3,4.6,4.1,3.5],
             [.42,.38,.32,.25,.22,.18,.21,.23,.23,.25,.25,.19,.28],
             reference=next(k for k in keys if active[k]==n))
    if n==467 and i==1:
        line([(36,110),(55,110),(72,111),(85,116),(99,122),(113,128),(126,134),(139,141),(153,148),(165,156),(178,165),(190,175),(201,184)],
             [2.63,3.42,3.41,3.39,3.11,3.2,3.2,3.9,4.5,4.34,3.2,3.,2.63],-.26)
    if n==187 and i==2:
        line([(38,144),(46,134),(58,125),(70,120),(81,117),(95,117),(109,121),(121,127)],4.,[.19,.25,.36,.28,.11,.19,.21,.19])
    if n==187 and i==3:
        line([(38,133),(48,117),(61,105),(73,99),(85,95),(98,94),(111,95),(123,96),(136,101),(148,106)],3.63,
              [.091,.078,.061,.084,.25,.36,.34,.35,.41,.32])
    if n==1076:
        if i==1: line([(37,74),(44,70),(51,68),(59,67),(67,66),(76,66),(85,68),(91,71)],3.34,[-.05,-.07,-.14,-.24,-.36,-.47,-.36,-.26])
        if i==2: line([(34,76),(40,74),(47,71),(54,69),(61,67),(68,66),(75,64)],2.51,[-.3,-.39,-.42,-.44,-.41,-.35,-.26])
    if n==951:
        if i==1:line([(44,86),(52,83),(61,83),(69,84),(77,86),(85,91),(93,96),(103,104)],2.8,[-.36,-.51,-.48,-.47,-.29,-.32,-.41,-.46])
        if i==2:line([(48,84),(58,85),(66,87),(73,91),(81,96),(90,104),(98,114),(104,126)],2.62,[-.58,-.66,-.66,-.68,-.67,-.72,-.89,-.94])
    if n==1142 and i==2:
        line([(34,105),(40,99),(48,92),(55,86),(62,83),(69,82),(76,82),(82,84)],3.64,[.65,.74,.69,.66,.48,.41,.37,.39])
    if n==1142 and i==3:
        line([(36,113),(43,101),(51,94),(62,89),(72,89),(80,91),(91,95)],3.4,[.26,.31,.33,.36,.41,.49,.49])
    if n==623 and i==1:line([(42,132),(55,126),(67,122),(78,120),(89,120),(101,122),(113,126),(125,131),(139,139),(155,149)],4.,[-.46,-.4,-.33,-.28,-.28,-.2,-.05,-.012,-.028,-.032])
    if n==623 and i==2:line([(36,123),(48,118),(62,114),(71,112),(81,113),(92,116),(102,120),(112,127),(123,137)],3.76,[-.17,-.17,-.19,-.22,-.14,-.10,-.07,-.06,-.034])
    if n==662 and i==1:line([(51,117),(60,110),(70,104),(82,102),(94,102),(105,105),(116,110),(130,120)],3.64,[-.01,-.054,-.092,-.15,-.17,-.24,-.29,-.32])
    if n==663:
        story=shot(k,i).program=='basic'
        if i==1:
            if story:line([(36,93),(45,85),(53,80),(66,77),(77,77),(89,79),(100,82),(110,87)],3.18,[.15,.19,.19,.14,.16,.23,.25,.26])
            else:line([(42,108),(52,100),(63,93),(75,91),(85,91),(98,93),(110,98),(118,103)],3.33,.18)
        if i==2:
            if story:line([(32,91),(43,84),(55,80),(67,78),(78,79),(91,83),(103,89),(111,98)],3.1,[-.02,-.03,-.08,-.18,-.16,-.08,-.05,-.07])
            else:line([(38,104),(50,95),(64,91),(76,90),(88,91),(101,94),(114,103),(124,114)],3.32,-.12)
def plot():
    before=read(G/'r06/guides.json')
    stats=read(G/'r06/registration.json')
    for r in stats:
        k=r['card'];i=r['eye']
        body=np.array(before[k]).reshape(-1,4,65,4)
        row=body[i-1]
        draw(k,i,row)
        before[k]=body.round(5).ravel().tolist()
        if row[2,32,0]<-1.5:r.update(restore=int(np.count_nonzero(row[0,:,2]>.32)),direction='painted upper strand')
    return before,stats
