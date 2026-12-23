"""Local corrections after 05b and the first integrated sweep."""
import numpy as np
from fringe import fade,blend

def improve(c):
    if c.slot==192:
        # At gallery scale, the old crown can cross 1 to 2 pixels above the
        # mask in each of the two openings between the central locks.
        # Each opening is bounded separately, including on the story card.
        cols=np.flatnonzero((c.sx>=696.)&(c.sx<749.5))
        rows=np.flatnonzero((c.sy>=288.)&(c.sy<312.))
        ix=np.ix_(rows,cols)
        x,y=np.meshgrid(c.sx[cols],c.sy[rows])
        tile=c.raw[ix].copy()
        def clean(mask,u,v):
            nearest=np.unravel_index(np.argmin((x-u)**2+(y-v)**2),x.shape)
            colour=tile[nearest][:3].astype(float)
            assert colour[1]>=198.,(c.which,u,v,colour)
            active=tile[...,3].astype(float)/255.
            gain=mask*(1.-.13*active)
            guard=(mask>0.)
            for i in (-1,1):
                for j in (-1,1):
                    guard|=np.roll(mask>0.,(i,j),(0,1))
            out=blend(tile[...,:3],colour,np.where((active==0.)&guard,1.,gain))
            tile[...,:3]=np.rint(out).astype(np.uint8)
            tile[...,3]=np.rint(np.maximum(mask,active)*255.).astype(np.uint8)
        left=fade(700.4,702.9,x)*(1.-fade(710.,712.8,x-.30*(y-297.)))
        left*=fade(293.87,296.29,y+.485*(x-710.))*(1.-fade(300.8,304.1,y))
        clean(left,707.6,302.)
        middle=fade(716.2,718.1,x-.43*(y-295.))*(1.-fade(721.6,723.2,x-.42*(y-295.)))
        middle*=fade(290.9,293.,y)*(1.-fade(295.4,299.7,y))
        clean(middle,721.,299.)
        right=fade(735.15,736.99,x)*(1.-fade(741.,744.4,x-.22*(y-296.)))
        right*=fade(294.4,296.6,y)*(1.-fade(304.2,307.1,y))
        clean(right,739.5,306.7)
        c.notes.append(dict(eye=1,detail='upper gaps',texels=int(np.any(tile!=c.raw[ix],-1).sum())))
        c.raw[ix]=tile
    return c

def adjust(rows):
    for row in rows:
        if 'vec3 tucked_rest(' in row['after']:
            row['after']=row['after'].replace('smoothstep(341.,347.1,at.y)','smoothstep(342.7,347.9,at.y)')
            row['after']=row['after'].replace('float below=smoothstep(330.,340.,at.y);','float below=smoothstep(334.5,350.,at.y)*smoothstep(275.,302.,at.x);')
            row['after']=row['after'].replace('cheek=mix(cheek,native_ink,below*smoothstep(.715,.897,native_ink.g)*.86);',
                                               'cheek-=vec3(.0,.055,.034)*below;')
        if 'vec3 clear_cheek=' in row['after']:
            row['after']=row['after'].replace('vec3 clear_cheek=mix(closed.rgb,fair,intact);',
                'vec3 clear_cheek=mix(closed.rgb,fair,max(intact,1.-smoothstep(274.,283.,px.x)));')
            row['after']=row['after'].replace('result=mix(result,clear_cheek,outside*fall);', '''// A translated lid should not import the stationary crease.
  float lifted=smoothstep(.5,.74,t);
  clear_cheek=mix(clear_cheek,fair,smoothstep(.31,.73,t));
  float side_clear=1.-smoothstep(276.,286.,px.x);
  result=mix(result,clear_cheek,outside*fall*mix(1.,side_clear,lifted));''')
        if row['before']!='    return mix(source,result,pigment.a*uncover);': continue
        a=row['after']
        if row['files']==['basic.gdshader']:
            # Prevent partial alpha at the tiny top row from masking the
            # intact portion of the original nasal forelock on these poses.
            guard="""    if((iris_slot==196 || iris_slot==197) && i==0) {
        vec2 art=(p-cg_sheet.xy)/cg_sheet.zw*vec2(1440.563,1080.)+vec2(239.219,-.5);
        float lock_pos=art.x-510.32-.513*(art.y-258.);
        float preserve=1.-smoothstep(4.18,7.19,abs(lock_pos));
        preserve*=1.-smoothstep(260.35,263.8,art.y);
        result=mix(result,source,preserve);
    }
"""
            guard+="""    if(iris_slot==1068 && i==1) {
        vec2 art=(p-cg_sheet.xy)/cg_sheet.zw*vec2(1440.563,1080.)-vec2(712.781,154.5);
        if(art.x>220. && art.x<248. && art.y>54. && art.y<144.) {
            float lock_x=222.86+.128*art.y-.00049*art.y*art.y;
            float drift=art.x-lock_x;
            float edge=smoothstep(-1.6,.2,drift)*(1.-smoothstep(8.7,12.6,drift));
            edge*=smoothstep(60.,80.,art.y)*(1.-smoothstep(111.,129.,art.y));
            vec2 scale=vec2(1440.563,1080.);
            vec2 zero=vec2(712.781,154.5);
            vec3 head=textureLod(plate,(zero+vec2(228.5+drift,64.0))/scale,0.).rgb;
            vec3 tail=textureLod(plate,(zero+vec2(230.1+drift,123.0))/scale,0.).rgb;
            vec3 lock=mix(head,tail,smoothstep(70.,116.,art.y));
            result=mix(result,lock,edge*smoothstep(.017,.185,shut));
        }
    }
"""
            row.update(after=guard+a,slots=sorted(row['slots']+[196,197,1068]))
        else:
            assert row['files']==['paper.gdshader']
            a=a.replace('float contour=33.8+.731*ry+.00041*ry*ry;',"""float z_lock=max(0.,hq.y-101.);
                float inner_lock=33.72+.128*z_lock+.00965*z_lock*z_lock;
                float contour=mix(33.8+.681*ry+.00041*ry*ry,inner_lock,smoothstep(101.,143.,hq.y));""")
            a=a.replace('float water_pass=smoothstep(.833,.974,min(source.r,source.g));',"""// The long parallel line on the cheek is visible on both
                // sides of the lash. Carry its width and tone through it.
                float line_at=25.87+.547*(hq.y-112.);
                float line_depth=1.-smoothstep(.54,2.21,abs(hq.x-line_at));
                vec3 line_col=textureLod(plate,vec2(323.6,588.8)/vec2(1440.563,1080.),0.).rgb;
                hair_col=mix(hair_col,line_col,.96*line_depth*smoothstep(104.,114.,hq.y));
                mask*=smoothstep(line_at-4.7,line_at-1.8,hq.x);
                float water_pass=smoothstep(.833,.974,min(source.r,source.g));""")
            a=a.replace('vec3 fore=mix(lit,dark,max(.84*rim,.98*(1.-line)));',"""float section=clamp((hq.x-left_x)/max(1.,right_x-left_x),0.,1.);
                float lateral=clamp(221.+31.1*section,222.,252.1);
                vec3 grad=textureLod(plate,(vec2(lateral,22.2)+vec2(630.781,328.5))/vec2(1440.563,1080.),0.).rgb;
                vec3 fore=mix(mix(lit,grad,.31),dark,max(.84*rim,.98*(1.-line)));""")
            a=a.replace('vec2 hq=in_eye-vec2(870.,328.);',"""vec2 hq=in_eye-vec2(870.,328.);
            // Retain the translucent original glint where the dark brush
            // passes behind it. Keep the reflection at the original UV.
            vec2 reflected=hq-vec2(224.9,107.2);
            float water=1.-smoothstep(.66,1.22,length(vec2(reflected.x+.48*reflected.y,reflected.y)/vec2(21.,14.9)));
            float light=smoothstep(.266,.548,min(source.r,source.g));
            result=mix(result,max(result,source),water*light*smoothstep(.49,.79,shut));""")
            row.update(after=a)
    return rows
