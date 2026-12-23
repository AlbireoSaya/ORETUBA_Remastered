"""Preserve the moving upper lid between the two dark tips in NAR01."""
from weave import ANGLED

# Keep the original edge and ink of the larger right lock. Only inset
# two small skin gaps when the lash has moved below each one.
right="""                    } else if(spot.x>118. && spot.x<168. && spot.y>19. && spot.y<49.) {
                        vec3 skin=textureLod(TEXTURE,(origin+vec2(161.,19.))/scale,0.).rgb;
                        float left=127.2+1.172*(spot.y-23.)-spot.x;
                        float edge=smoothstep(-1.45,.52,left)*(1.-smoothstep(8.7,13.,left));
                        edge*=smoothstep(22.,26.,spot.y)*(1.-smoothstep(33.9,37.1,spot.y));
                        edge*=smoothstep(122.,126.,spot.x)*smoothstep(.316,.482,shut);
                        float w=abs(spot.x-159.9-.109*(spot.y-34.));
                        float inset=1.-smoothstep(1.07,2.67,w);
                        inset*=smoothstep(29.,33.,spot.y)*(1.-smoothstep(43.1,46.6,spot.y));
                        inset*=smoothstep(.515,.708,shut);
                        texel.rgb=mix(texel.rgb,skin,max(inset,edge));
"""

def settle(rows):
    join=ANGLED.index('                    } else if(spot.x>117.')
    end=ANGLED.index('                    }\n                }\n                if(iris_slot==981',join)
    fresh=ANGLED[:join]+right+ANGLED[end:]
    fresh=fresh.replace('103.3+.667*h-.0015*h*h','103.3+.722*h-.0016*h*h')
    fresh=fresh.replace('114.0+.342*h','114.0+.345*h')
    fresh=fresh.replace('120.4+.380*h','120.4+.311*h')
    fresh=fresh.replace('smoothstep(30.,46.,spot.y)','smoothstep(47.,52.6,spot.y)')
    fresh=fresh.replace('float under=smoothstep(.075,.47,shut);','float under=28.6+19.95*shut+36.*shut*shut;')
    fresh=fresh.replace('zone*=mix(1.-smoothstep(24.,29.,spot.y),1.,under);',
                        'zone*=1.-smoothstep(under-4.2,under+1.25,spot.y);')
    fresh=fresh.replace('h=clamp(spot.y-17.,0.,34.)','h=clamp(spot.y-17.,0.,37.)')
    n=0
    for row in rows:
        if ANGLED in row['after']:
            row['after']=row['after'].replace(ANGLED,fresh)
            n+=1
    assert n==2
    return rows

def blend(rows):
    # The open brow sample was warmer than the eyelid, especially on the
    # original-resolution story plate. Let intact eyelid gradients show
    # through and restrict the adjacent skin donor to the old dark rim.
    old="vec3 tint=textureLod(TEXTURE,(origin+vec2(99.,23.))/scale,0.).rgb;"
    new="""vec3 temple=textureLod(TEXTURE,(origin+vec2(142.,26.))/scale,0.).rgb;
                            vec3 tint=mix(temple,texel.rgb,smoothstep(.614,.741,texel.g));"""
    count=0
    for r in rows:
        if old not in r['after']:continue
        assert 652 in r['slots'] and r['after'].count(old)==1
        r['after']=r['after'].replace(old,new)
        count+=1
    assert count==2
    return rows
