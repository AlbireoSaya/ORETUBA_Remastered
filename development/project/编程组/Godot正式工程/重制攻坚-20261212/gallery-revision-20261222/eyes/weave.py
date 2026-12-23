"""Final projection pass on exposed contour segments, after the integrated r08."""
from lines import insert

ANGLED="""                if(iris_slot==652 && i<2) {
                    vec2 scale=vec2(1440.563,1080.);
                    vec2 origin=i==0?vec2(405.781,409.5):vec2(592.781,289.5);
                    vec2 spot=UV*scale-origin;
                    float tween=smoothstep(.02,.23,shut);
                    if(i==0) {
                        if(spot.x>8. && spot.x<36. && spot.y>67. && spot.y<132.) {
                            // The eyebrow still crosses the side lock below
                            // the moving tip. Keep both original edges.
                            float span=smoothstep(10.,16.,spot.x)*(1.-smoothstep(26.7,31.7,spot.x));
                            span*=smoothstep(70.,78.,spot.y)*(1.-smoothstep(116.,128.,spot.y));
                            texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,span*tween);
                        }
                        if(spot.x>92. && spot.x<145. && spot.y>11. && spot.y<55.) {
                            // Rejoin the two roots without painting the dark
                            // old open rim as part of the new side lock.
                            float h=clamp(spot.y-17.,0.,34.);
                            float inner_edge=103.3+.667*h-.0015*h*h;
                            float outer_edge=114.0+.342*h-.0005*h*h;
                            float lock=min(spot.x-inner_edge,outer_edge-spot.x);
                            float second=min(spot.x-120.4-.380*h,130.3+.138*h-spot.x);
                            float edge=max(lock,second);
                            vec3 brow=textureLod(TEXTURE,(origin+vec2(109.,17.))/scale,0.).rgb;
                            vec3 tint=textureLod(TEXTURE,(origin+vec2(99.,23.))/scale,0.).rgb;
                            float rim=1.-smoothstep(.08,2.3,abs(edge));
                            vec3 hair=brow*(1.-.248*rim);
                            vec3 shade=mix(tint,hair,smoothstep(-1.07,.95,edge));
                            float zone=smoothstep(16.,23.,h+17.)*(1.-smoothstep(30.,46.,spot.y));
                            zone*=smoothstep(97.,105.,spot.x)*(1.-smoothstep(131.2,134.8,spot.x));
                            float under=smoothstep(.075,.47,shut);
                            zone*=mix(1.-smoothstep(24.,29.,spot.y),1.,under);
                            texel.rgb=mix(texel.rgb,shade,zone*tween);
                        }
                    } else if(spot.x>117. && spot.x<172. && spot.y>16. && spot.y<57.) {
                        float h=clamp(spot.y-19.,0.,28.);
                        float left=123.8+1.15*h+.0021*h*h;
                        float right=153.2+.128*h+.00131*h*h;
                        float edge=min(spot.x-left,right-spot.x);
                        vec3 brow=textureLod(TEXTURE,(origin+vec2(141.,17.))/scale,0.).rgb;
                        vec3 skin=textureLod(TEXTURE,(origin+vec2(166.,32.))/scale,0.).rgb;
                        vec3 strand=brow*(.77+.23*smoothstep(.09,3.1,edge));
                        float mask=smoothstep(21.,26.,spot.y)*(1.-smoothstep(45.4,50.4,spot.y));
                        mask*=smoothstep(120.,124.,spot.x)*(1.-smoothstep(161.,166.,spot.x));
                        mask*=smoothstep(.095,.359,shut);
                        texel.rgb=mix(texel.rgb,mix(skin,strand,smoothstep(-.98,.98,edge)),mask);
                    }
                }
                if(iris_slot==981 && (i==1 || i==2)) {
                    vec2 scale=vec2(1440.563,1080.);
                    vec2 origin=i==1?vec2(419.781,463.5):vec2(787.781,240.5);
                    vec2 spot=UV*scale-origin;
                    if(spot.x>22. && spot.x<51. && spot.y>28. && spot.y<82.) {
                        float h=spot.y-40.;
                        float end=i==1?37.1+.084*h+.00253*h*h:30.2+.247*h+.00171*h*h;
                        float d=spot.x-end;
                        float mask=1.-smoothstep(2.55,5.63,abs(d));
                        mask*=smoothstep(37.,46.,spot.y)*(1.-smoothstep(i==1?69.:61.,i==1?77.:68.,spot.y));
                        mask*=smoothstep(.106,.348,shut);
                        vec2 root=i==1?vec2(32.,45.):vec2(20.,47.);
                        vec2 clear=i==1?vec2(42.,27.):vec2(31.,34.);
                        vec3 hair=textureLod(TEXTURE,(origin+root)/scale,0.).rgb;
                        vec3 skin=textureLod(TEXTURE,(origin+clear)/scale,0.).rgb;
                        vec3 fade=mix(hair*(.77+.24*smoothstep(.0,3.,abs(d))),skin,smoothstep(-1.07,.98,d));
                        texel.rgb=mix(texel.rgb,fade,mask);
                    }
                }"""
TONE="""                if(iris_slot==999 && i==1) {
                    vec2 scale=vec2(1440.563,1080.);
                    vec2 origin=vec2(633.781,334.5);
                    vec2 spot=UV*scale-origin;
                    if(spot.x>180. && spot.x<264. && spot.y>76. && spot.y<131.) {
                        vec2 ellipse=spot-vec2(221.3,101.);
                        ellipse.y+=.222*ellipse.x;
                        float wet=1.-smoothstep(.715,1.171,length(ellipse/vec2(32.6,14.57)));
                        vec3 fresh=textureLod(TEXTURE,UV,0.).rgb;
                        vec3 ice=textureLod(TEXTURE,(origin+vec2(236.,110.))/scale,0.).rgb;
                        vec3 pool=mix(fresh,ice,.601*(1.-smoothstep(.58,.935,fresh.g)));
                        float seen=smoothstep(.308,.646,fresh.g);
                        texel.rgb=mix(texel.rgb,max(texel.rgb,pool),wet*seen*smoothstep(.48,.77,shut));
                    }
                }"""
HOOK="""                if(iris_slot==991 && i==1) {
                    vec2 scale=vec2(1440.563,1080.);
                    vec2 origin=vec2(1015.781,336.5);
                    vec2 spot=UV*scale-origin;
                    if(spot.x>106. && spot.x<143. && spot.y>78. && spot.y<110.) {
                        float edge=133.7-.984*(spot.y-88.);
                        float d=spot.x-edge;
                        float base=smoothstep(110.,118.,spot.x)*(1.-smoothstep(2.5,6.2,d));
                        base*=smoothstep(85.8,91.33,spot.y)*(1.-smoothstep(99.9,106.,spot.y));
                        vec3 cheek=textureLod(TEXTURE,(origin+vec2(102.,114.))/scale,0.).rgb;
                        vec3 hair=textureLod(TEXTURE,(origin+vec2(129.,106.))/scale,0.).rgb;
                        float ink=1.-smoothstep(.15,1.78,abs(d-.75));
                        vec3 cast=mix(cheek,hair*(1.-.32*ink),smoothstep(-1.48,.43,d));
                        texel.rgb=mix(texel.rgb,cast,base*smoothstep(.476,.798,shut));
                    }
                }"""
FINE="""            if(iris_slot==911 && i==0) {
                vec2 scale=vec2(1440.563,1080.);
                vec2 origin=vec2(268.781,386.5);
                vec2 side=UV*scale-origin;
                float fade=smoothstep(73.5,78.,side.y)*(1.-smoothstep(89.2,93.25,side.y));
                fade*=smoothstep(28.,31.,side.x)*(1.-smoothstep(34.9,37.,side.x));
                vec3 skin=textureLod(TEXTURE,(origin+vec2(26.,77.))/scale,0.).rgb;
                texel.rgb=mix(texel.rgb,skin,fade*smoothstep(.545,.795,shut));
            }"""

def refine(rows):
    post='                texel.rgb=iris_local(TEXTURE,texel.rgb,p,i,shut);'
    for row in rows:
        if row['before']==post and row['files']==['paper.gdshader']:
            row['slots']=sorted(set(row['slots'])|{652,981,999})
            row['after']+='\n'+ANGLED+'\n'+TONE
        if 'vec3 clear_cheek=' in row['after']:
            a=row['after']
            a=a.replace('float outside=1.-smoothstep(266.+23.*t,272.+25.*t,px.x);',
                        '''float outside=1.-smoothstep(266.+23.*t,272.+25.*t,px.x);
  // Keep the stationary ear and its warm reflected band untouched.
  outside*=smoothstep(260.2,268.8,px.x-.18*(px.y-313.));''')
            assert a!=row['after']
            row['after']=a
    rows+=[insert('custom',[652,981],post,ANGLED,after=True),
           insert('basic',[991],post,HOOK,after=True),
           insert('soft_lids',[911],'            texel.rgb = finish_eye(TEXTURE,texel.rgb,p,i,shut);',FINE,after=True)]
    return rows
