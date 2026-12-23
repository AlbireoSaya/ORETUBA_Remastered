"""Restrict the blue lock to newly visible pixels. The thin grey lock lies
in front of the red-brown eyelid drawing in the paper exposure."""
import returnedge
from positions import *

def paper(b,j,v):
    j.rows.pop((1084,2))
    pieces=b.parts[1084,2]
    b.parts[1084,2]=[]
    b.area(1084,2,(42.51,150.05,8.69,11.72,25.83,147.25,-1.29,.978),
           (38.27,161.03,4.73,11.03,25.4,146.37,-.28,.986))
    b.lock(1084,2,(17.72,35.02,132.69,32.56,45.29,144.11,55.15,155.73),
           (40.91,59.97,132.79,52.23,64.01,140.32,69.74,151.56))
    b.parts[1084,2]+=pieces[:1]+pieces[3:]
    j.spot(1084,2,(39.94,171.7),(4.34,5.73),(43.87,181.1),.21,.496,.63,.994)
def gate():
    before='        result=mix(result,bridge,front);'
    code="""        if(iris_slot==1077 && i==0) {
            // No overhang on the still-open side of the upper stroke.
            front*=smoothstep(.61*radius,1.22*radius,center-y);
        }
"""
    return dict(files=['basic.gdshader'],slots=[1077],before=before,after=code+before)
def border(b,j,v):
    # The late oblique skin sample must finish before the side-hair edge.
    j.spot(716,1,(181.83,148.03),(10.28,6.74),(183.,142.),.008,.183,.476,.979)
    j.spot(716,1,(187.21,151.91),(4.54,4.64),(192.,136.),.011,.165,.611,.983)
    j.rows.pop((779,2))
    j.spot(779,2,(152.39,117.84),(4.81,11.07),(136.24,193.41),.15,.491,.221,.991)
    b.lock(779,2,(144.66,153.54,95.37,146.74,153.72,104.33,152.84,114.29))
def remove_old_corner():
    # AI33 used to hand-paint a triangular cheek in the post pass.
    # Its measured contour is now present for the entire movement.
    s=pin('basic.gdshader').decode()
    left=s.index('                if(iris_slot==991 && i==1) {')
    right=s.index('            } else {',left)
    old=s[left:right]
    assert 'vec3 cast=mix(cheek,hair' in old and len(old)<1300
    return dict(files=['basic.gdshader'],slots=[991],before=old,after='                // AI33 side lock follows its source contour above.\n')
def buildall():
    b,j,v=returnedge.buildall()
    paper(b,j,v)
    border(b,j,v)
    return b,j,v
def compose(b,j,v):
    old=returnedge.compose(b,j,v)
    for k,d in enumerate(old):
        if d['slots']==[779] and 'vec4 fibre=' in d['after']:
            old[k]=returnedge.grays.bridge(779,2,(154.66,103.42,156.87,143.34),(.18,13.87,12.07,.997))
    return old+[gate(),remove_old_corner()]
def edits():return compose(*buildall())