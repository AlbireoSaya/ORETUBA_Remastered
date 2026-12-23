"""Retain the native HIY13B lash without carrying its opaque background."""
def changes():
    edits=[]
    def add(a,b):
        for name,slots in [('basic',[492]),('paper',[491])]:
            edits.append(dict(slots=slots,files=[name+'.gdshader'],before=a,after=b))
    add('        float brush=step(.232,shut);',
        '''        float brush=smoothstep(.117,.347,shut);''')
    add('        result=mix(result,painted.rgb,painted.a*brush);',
        '''        // Keep the paired crease and native lashes. The bare strip of
        // skin above them belongs to the moving donor, not the foreground.
        float tip_cover=smoothstep(.30,.745,(center-y)/weight);
        float transparent_skin=smoothstep(.646,.885,painted.g);
        float bangs=(1.-smoothstep(.37,.70,ground.r))*tip_cover;
        float air=max(.81*tip_cover,bangs);
        painted.a*=1.-(1.-gleam)*transparent_skin*air;
        result=mix(result,painted.rgb,painted.a*brush);''')
    add('        float donor_floor=center+clearance*pupil+.52*weight;',
        '''        float roundoff=smoothstep(.14,.33,shut)*(1.-smoothstep(.67,.81,shut));
        float rim=mix(pupil,pupil*sqrt(max(.0,pupil)),.72*roundoff);
        float donor_floor=center+clearance*rim+.52*weight;
        donor_floor+=weight*.26*pupil*roundoff;''')
    return edits
