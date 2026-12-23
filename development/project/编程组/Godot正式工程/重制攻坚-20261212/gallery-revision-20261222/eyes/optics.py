"""Contour and motion changes scoped to the r03 eyes and their story variants."""
from lines import insert,allowed,profile
from fittings import GUIDES
from fringe import fade,blend
import numpy as np

def conditional(slots):
    return '||'.join('iris_slot=='+str(slot) for slot in sorted(slots))

def expand(rows):
    extra={k if isinstance(k,int) else k[0] for k in GUIDES}|{615}
    slots={name:{k for k in extra if name in allowed[k]} for name in ('basic','paper','soft_lids','custom')}
    for row in rows:
        shader=row['files'][0].split('.')[0]
        if shader not in slots:continue
        a=row['after']
        if shader=='soft_lids':
            new=slots[shader]|set(row['slots'])
            a=a.replace('iris_slot==192 && i<2','('+conditional(new)+')')
            a=a.replace('if(iris_slot==192) {','if('+conditional(new)+') {')
            a=a.replace('rise=i==0?.86:(i==1?.99:.48);','rise=iris_slot==192?(i==0?.86:(i==1?.99:.48)):(i==0?.49:.59);')
        elif 'rise_phase=' in a or 'lift_phase=' in a or 'eyelash_at=' in a:
            new=slots[shader]|set(row['slots'])
            a=a.replace(conditional(row['slots']),conditional(new))
        else:continue
        assert a!=row['after']
        row.update(slots=sorted(new),after=a)
    added=profile('custom',sorted(slots['custom']))
    for row in added:
        row['after']=row['after'].replace('float emerging=mix(swept_tip,1.,smoothstep(.16,.525,shut));',
                                         'float emerging=1.-smoothstep(-1.05,-.49,eyelash_at);')
    rows+=added
    # Thin the detached last nib near hair without shifting the contact point.
    for ext,subset in [('basic',[615,797,798,964,965,977,1068]),
                       ('paper',[776,777,981,992,996,1089]),
                       ('custom',[776,777,981,992,996])]:
        s='    ink=mix(ink,min(vec3(1.),skin+.17),reflect*gloss);'
        body="""    if("""+conditional(subset)+""") {
        float trim=smoothstep(.55,.87,wing)*smoothstep(.104,.416,shut);
        tip_fade*=1.-.958*trim;
        core*=1.-.27*trim;
    }"""
        if ext=='custom':
            rows.append(insert(ext,subset,s,body))
        else:
            hit=next(r for r in rows if r['before']==s and r['files']==[ext+'.gdshader'])
            hit['slots']=sorted(set(hit['slots'])|set(subset))
            hit['after']=body+'\n'+hit['after']
    # NAR06.3 has an eyebrow crossing the lash. Only continue the thin,
    # brown eyebrow. Do not propagate the darker lash or alter the fringe.
    rows.append(insert('basic',[662],'    return mix(source,result,pigment.a*uncover);',"""    if(iris_slot==662 && i==2) {
        vec2 brow_xy=(p-cg_sheet.xy)/cg_sheet.zw*vec2(1440.563,1080.)-vec2(1022.781,237.5);
        float u=brow_xy.x-57.;
        float curve_y=26.95+.827*u-.0163*u*u;
        float brush=1.-smoothstep(.37,2.28,abs(brow_xy.y-curve_y));
        brush*=smoothstep(51.,56.,brow_xy.x)*(1.-smoothstep(77.,82.,brow_xy.x));
        vec3 brow_ink=textureLod(plate,vec2(1093.781,272.5)/vec2(1440.563,1080.),0.).rgb;
        result=mix(result,min(result,brow_ink),brush*smoothstep(.018,.17,shut));
    }"""))
    return adjust_tuck(rows)

def adjust_tuck(rows):
    for row in rows:
        a=row['after']
        if 'vec3 tuck_side(' in a:
            a=a.replace('float new_edge=old_edge-14.45*turn;',
                        'float new_edge=old_edge-14.45*turn-2.35*smoothstep(281.,300.,art.y);')
            a=a.replace('float end=1.-smoothstep(300.5,302.87,art.y);',
                        'float end=(1.-smoothstep(300.,302.4,art.y))*smoothstep(left-.83,left+.37,art.x);')
            a=a.replace('    return mix(shown,layer,mask);',"""    // Keep the brow across the shifted lock on the resting drawing.
    if(iris_slot==614) {
        float db=art.y-275.54+.56*(art.x-250.5);
        float brow=(1.-smoothstep(.815,1.83,abs(db)))*(1.-smoothstep(.15,.52,shown.r));
        layer=mix(layer,min(layer,shown),brow);
    }
    return mix(shown,layer,mask);""")
        if 'vec3 tucked_rest(' in a:
            a=a.replace('smoothstep(left-3.,left-.1,at.x)','smoothstep(left-9.1,left-4.1,at.x)')
            a=a.replace('vec3 cheek=mix(face,warm,.88*warmth);',"""float shade=smoothstep(308.,341.,at.y)*smoothstep(266.,285.,at.x);
    vec3 cheek=mix(face,warm,.88*warmth)-vec3(.0,.044,.034)*shade;
    float below=smoothstep(330.,340.,at.y);
    cheek=mix(cheek,native_ink,below*smoothstep(.715,.897,native_ink.g)*.86);""")
        row['after']=a
    rows.append(insert('paired',[613],' if(iris_slot==1073 && i==1) {\n  float bare=smoothstep(.85,.98,base.r)*smoothstep(.84,.98,closed.r);',""" if(iris_slot==613 && i==0) {
  float fall=smoothstep(.15,.45,t)*(1.-smoothstep(.86,.985,t));
  float outside=1.-smoothstep(266.+23.*t,272.+25.*t,px.x);
  outside*=smoothstep(298.,315.,px.y)*(1.-smoothstep(323.,336.,px.y));
  float intact=1.-smoothstep(.58,.85,closed.r);
  vec3 fair=from_patch(vec2(275.5,304.5)).rgb;
  vec3 clear_cheek=mix(closed.rgb,fair,intact);
  result=mix(result,clear_cheek,outside*fall);
 }"""))
    return rows

def fair_skin(c):
    # The oblique strands cross a strong, curved cheek gradient. Use the
    # preexisting colour field outside the actual silhouette to avoid bands.
    q=c.before.astype(float)
    r=c.raw.astype(float)
    skin=fade(157.,222.,r[...,0])*fade(189.,226.,q[...,0])
    skin*=fade(130.,167.,q[...,1])
    c.raw[...,:3]=np.rint(blend(r[...,:3],q[...,:3],skin)).astype(np.uint8)
    return c
