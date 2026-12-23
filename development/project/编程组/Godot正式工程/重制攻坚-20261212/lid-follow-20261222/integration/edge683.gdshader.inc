    if(iris_slot==683) {
        // The edge is charted on the unwarped 800 x 600 plate. All numbers
        // below are distances in the same reference space as the crease.
        // After every other layer, return the exact original foreground UV.
        vec2 loc=UV*vec2(1440.5627441,1080.)-vec2(245.781357,249.5);
        if(loc.x<111. && loc.y>111. && loc.y<210.) {
            float row=loc.y;
            // The side lock runs through the jaw highlight. Keep both the
            // dark outline and its antialiased warm edge, including the
            // thin skin gap on the outer side of the open eyelash.
            float tail=max(0.,row-176.);
            float edge=38.39+.863*(row-170.)+.036*tail*tail;
            // Two separate diagonal locks overlap the outward turn of the
            // open lash. Limit each at its original contour before the lash.
            float upper=min(44.19+.912*(row-130.),44.19-.487*(row-131.));
            float lower=min(39.56+.883*(row-148.),39.18-.076*max(0.,row-156.));
            lower-=max(0.,row-157.)*.338;
            edge=max(edge,max(upper,lower));
            float foreground=1.-smoothstep(edge,edge+1.12,loc.x);
            texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,foreground);
            // The original folded ink crossed two dark strands before
            // meeting the eye. Inside each cross-section recover strand
            // colour from just upstream; never carry skin over its edge.
            float shut=cg_gesture[int(texelFetch(cg_lookup,ivec2(0,6),0).w)].w;
            if(shut>.0001 && loc.x>30. && loc.x<51. && loc.y>121. && loc.y<162.) {
                vec2 q=loc+vec2(485.,249.);
                float d=q.x-518.;
                float a=369.35+1.028*d;
                float b=384.51+.671*d-.00665*d*d;
                float d2=q.x-514.;
                float a2=389.1+.863*d2+.0061*d2*d2;
                float b2=402.15+.693*d2-.0116*d2*d2;
                float u=clamp((q.y-a)/max(.38,b-a),0.,1.);
                float v=clamp((q.y-a2)/max(.38,b2-a2),0.,1.);
                float w1=detail_span(q.y,a+.17,b-.39,1.32);
                float w2=detail_span(q.y,a2+.18,b2-.39,1.37);
                float at=smoothstep(518.58,522.74,q.x)*(1.-smoothstep(526.88,532.29,q.x));
                vec2 column=w1>w2 ? vec2(518.39,mix(369.54,382.49,u)) : vec2(515.1,mix(391.24,401.07,v));
                vec3 ink=textureLod(TEXTURE,(column-vec2(239.218643,-.5))/vec2(1440.5627441,1080.),0.).rgb;
                float depth=smoothstep(.0,.146,shut);
                float hair=1.-smoothstep(.4,.68,texel.r);
                float strength=max(w1,w2)*at*hair*depth;
                texel.rgb=mix(texel.rgb,min(ink,vec3(.441,.358,.41)),strength);
            }
        }
        // Opposite temple, separate from the crown of the upper lashes.
        if(loc.x>238. && loc.y>9. && loc.y<119.) {
            vec2 corner=loc-vec2(126.,-81.);
            float edge=132.65+.267*(corner.y-136.);
            float foreground=smoothstep(edge-1.27,edge,corner.x);
            texel.rgb=mix(texel.rgb,textureLod(TEXTURE,UV,0.).rgb,foreground);
        }
    }
