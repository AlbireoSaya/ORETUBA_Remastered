"""Additional receipts with a confirmed early projection into the pupil.

The two groups of near-horizontal indigo locks need a transverse sample, in
contrast to the adjacent upright portrait. All arrows are relative to the
painted hair contour, not to the angle of the eyelid.
"""
import walls,scope,expose,tint,forelocks
from positions import *
from spans import drape

EXTRA={'basic':{11:[1],190:[1,2],193:[7],232:[1,2],495:[4],497:[4],499:[1],623:[1,2,3],670:[1,2],1083:[2]},
       'soft_lids':{12:[2],40:[1],41:[1],42:[1],974:[1,2],1142:[1,2,3]},
       'paper':{861:[1,2],862:[1,2],1084:[1,2]},'live':{1143:[2]}}
def more_gates():
    out=[]
    for program,spec in EXTRA.items():
        test=' || '.join('(iris_slot=='+str(n)+' && ('+' || '.join('i=='+str(i-1) for i in stages)+'))' for n,stages in spec.items())
        if program in ('soft_lids','live'):
            before=' result=mix(result,fill.rgb,fringe);'
            code=' if('+test+''') {
  float tip_visible=smoothstep(.61*radius,1.27*radius,center-y);
  fringe*=tip_visible*(1.-smoothstep(.0,.29,eye));
 }
'''
        else:
            before='        result=mix(result,bridge,front);'
            code='        if('+test+''') {
            float tip_visible=smoothstep(.58*radius,1.26*radius,center-y);
            front*=tip_visible;
        }
'''
        out.append(dict(files=[program+'.gdshader'],slots=sorted(spec),before=before,after=code+before))
    return out

def address(k,i,z):
    n=active[k]
    if n in (575,576) and i==2:
        # The locks run from left to right at approximately .58 dy/dx.
        # The original vertical lift would pick up several different locks.
        tint.bearing(k,i,z,(1.,.61),3.64,8,52)
        z[2,:,0]=-3.
    if n==578 and i==2:
        drape(k,i,z,[(40,163),(50,149),(61,139),(74,130),(88,124),(100,120),(114,118.56),(128,118.),(141,119.18),(153,121.42)],
              [3.16,3.53,3.6,3.7,4.18,4.32,4.33,4.52,4.69,4.57],[.99,.87,.61,.51,.43,.34,.34,.43,.39,.42],mode=-3.)
    if n in (964,965) and i==1:
        # The companion pencil has a different offset from the primary
        # stroke where it disappears into the edge of the temple.
        s=view(n,i);x,y=s.forward(s.X,z[0,:,0])
        q=unit((x-77)/27)*unit((161-x)/25)
        z[0,:,1]+=s.px*q*(3.04 if n==964 else 1.24)
        z[0,:,0]+=s.px*q*(1.82 if n==964 else .72)
    if n==673:
        if i==1:
            drape(k,i,z,[(42,99),(49,95),(57,91),(65,88.4),(73,87.6),(80,89),(87,91),(94,94.5)],
                  3.72,[.19,.18,.14,.06,.04,.02,-.05,-.11],mode=-3.)
        else:tint.bearing(k,i,z,(-.27,1.),3.1,10,54);z[2,:,0]=-3.
    if n==674:
        if i==1:
            drape(k,i,z,[(43,76.6),(52,75),(62,74.75),(72,75.64),(81,77.42),(89,81.1),(97,84.91)],3.47,
                [.26,.14,.09,.04,.03,-.084,-.119],mode=-3.)
        else:
            drape(k,i,z,[(39,79),(47,76),(55,74.56),(65,74.21),(75,75.48),(84,76.34),(94,78),(104,80.45),(113,84.),(120,88.3)],3.36,
                [-.72,-.52,-.34,-.31,-.27,-.21,-.17,-.097,-.04,.01],mode=-3.)
    if n in (948,949,950):
        tint.bearing(k,i,z,((-.37 if i==1 else -.49),1.),3.38,9,55)
        z[2,:,0]=-3.
    if n==670:
        if i==1:
            drape(k,i,z,[(47,158),(59,148),(72,138),(84,132),(97,129),(110,130),(122,133),(133,137),(142,141),(154,149),(163,157)],
               [3.1,3.55,3.76,3.83,4.,4.2,4.46,4.72,5.02,5.39,5.29],[-.27,-.19,-.18,-.14,-.12,-.07,-.08,-.11,-.19,-.26,-.31],mode=-3.)
        else:tint.bearing(k,i,z,(-.59,1.),3.96,9,51);z[2,:,0]=-3.
    if n==999:
        if i==1:
            drape(k,i,z,[(41,204),(51,189),(65,182),(82,175),(98,168),(114,161),(131,154),(148,147),(166,140),
                         (182,135.45),(196,132.68),(209,130.56),(222,130.18),(236,130.02)],
              [3.87,4.12,4.45,4.53,4.68,4.78,4.87,5.1,5.2,5.67,6.77,7.33,6.78,5.16],
              [.89,.94,.96,1.,1.01,.95,.84,.71,.72,.72,.71,.61,.54,.57],mode=-3.)
        else:
            drape(k,i,z,[(44,216),(58,198),(73,188),(92,181),(113,173),(132,165),(149,157),(169,149),(190,141.5),(210,134.79),
                         (229,130.3),(245,128.43),(258,128.32),(273,128.61),(285,129.63)],
                  [3.8,4.27,4.68,5.23,5.17,5.27,5.41,5.57,5.83,5.97,6.05,6.1,5.88,5.71,5.54],
                  [.47,.33,.24,.18,.11,.08,.21,.17,.15,.09,.09,.02,-.11,-.01,.04],mode=-3.)
    if n==1142 and i in (1,2):
        tint.bearing(k,i,z,(.23 if i==1 else .87,1.),3.45,10,54)
        z[2,:,0]=-3.

def pigment():
    a=[]
    def fibres(n,i,order,turn):
        s=view(n,i);m=receipt(s.folder)[s.tag]['geometry']
        frame=forelocks.vec((m[2],m[3],s.bx+.5-s.sx,s.by+.5-s.sy))
        lines=['    if(iris_slot=='+str(n)+' && i=='+str(i-1)+') {',
               '        vec4 box='+frame+';',
               '        vec2 here=lf_uv*box.xy-box.zw;',
               '        float freed=smoothstep(.71*radius,1.33*radius,center-y)*start;']
        for lo,hi,base,x,y,c in order:
            lines.append('        colour=lf_fibre(lf_art,colour,box,here,freed,'+forelocks.vec((lo,hi,base))+','+forelocks.vec((x,y,c,.972))+','+('true' if turn else 'false')+');')
        lines.append('    }')
        head='    if(pen.a>.001) {'
        a.append(dict(files=[s.program+'.gdshader'],slots=[n],before=head,after='\n'.join(lines)+'\n'+head))
    fibres(575,2,[(105.,113.7,67.,122.35,88.31,-.16),(115.,125.81,50.2,135.12,76.47,-.51),
                  (125.4,137.53,43.,148.61,67.38,-.34),(137.1,145.38,31.,160.56,56.47,.46),
                  (154.,158.,27.,169.61,48.42,.43),(164.,177.,25.,184.62,49.84,.04)],True)
    fibres(576,2,[(89.,97.7,67.,106.35,88.31,-.16),(99.,109.8,50.2,119.12,76.47,-.51),
                  (109.4,121.53,43.,132.61,67.38,-.34),(121.1,129.38,31.,144.56,56.47,.46),
                  (138.,142.,27.,153.61,48.42,.43),(148.,161.,25.,168.62,49.84,.04)],True)
    fibres(578,2,[(70.13,91.4,101.3,99.43,145.1,-.68),(105.2,131.34,104.,136.76,139.52,.77),
                  (135.3,156.51,101.3,165.91,139.91,-.31)],False)
    fibres(999,2,[(40.6,58.1,120.,59.7,209.8,.32),(75.,95.2,166.44,86.7,200.52,.11),
                  (96.38,119.14,153.,115.35,191.32,.79),(119.43,133.,132.57,134.58,175.47,.32),
                  (147.64,162.08,120.,161.77,174.7,.29),(163.44,182.01,121.38,179.74,162.79,.34),
                  (183.44,205.13,111.81,206.1,158.8,.27),(210.2,215.55,104.37,217.67,151.63,.08)],False)
    return a

def edits():
    prior=scope.edits()
    for d in prior:
        slots=d['slots'];after=d['after']
        if slots==[991] and 'arc_ref=' in after:
            # Lift the same cheek edge across the old ink. End at the
            # existing tip, without dragging the highlight up the temple.
            after=after.replace('vec4(143.32,159.,118.52,211.),vec4(121.76,205.52,1.73,18.)',
                                'vec4(150.43,168.1,118.32,211.),vec4(119.14,208.04,0.48,10.6)')
            after=after.replace('vec4(134.2,190.,117.3,211.7),vec4(0.,-1.,0.21,13.3)',
                                'vec4(137.82,189.,115.7,213.),vec4(0.,-1.,0.46,12.81)')
        if len(slots)==1 and slots[0] in (232,623,1084,1142) and 'lf_tip(' in after:
            after=after.replace('lf_at,shut,','lf_at,shut*smoothstep(.137,.441,shut),')
        d['after']=after
    return prior+more_gates()+pigment()
