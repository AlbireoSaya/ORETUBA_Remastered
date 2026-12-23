"""ASU61: clear the copper halo of the open outer lash, leaving the
crossing strand, travelling pen and second eye untouched."""
from positions import *
import rimstop
def buildall():
    b,j,v=rimstop.buildall()
    b.code(779,1,"""        if(loc.x>84. && loc.x<111. && loc.y>89. && loc.y<111.) {
            float inner=100.85+.675*(loc.y-94.);
            float lock=1.-smoothstep(-1.32,.17,loc.x-inner);
            float upper=loc.y-96.21+.064*(loc.x-97.);
            float edge=loc.y-104.57-.018*(loc.x-98.);
            float crease=(1.-smoothstep(1.88,4.17,abs(upper)))*smoothstep(84.,95.,loc.x);
            float mist=(1.-smoothstep(1.63,4.37,abs(edge)))*smoothstep(91.,97.,loc.x);
            // Both clean banks are only a few pixels wide here. Sample
            // them separately so that the new pen never borrows the old.
            vec3 top=textureLod(lf_art,(panel.zw+vec2(91.12,92.03))/panel.xy,0.).rgb;
            vec3 low=textureLod(lf_art,(panel.zw+vec2(94.23,100.73))/panel.xy,0.).rgb;
            vec3 tint_side=mix(top,low,smoothstep(97.,103.,loc.y));
            colour=mix(colour,tint_side,lock*free_top*max(crease,mist)*.995);
        }""")
    return b,j,v
def compose(b,j,v):return rimstop.compose(b,j,v)
def edits():return compose(*buildall())