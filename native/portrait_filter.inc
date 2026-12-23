/* OT and OTR portrait work images. Their coefficients, alpha and border
 * rules differ from the OTA work area. Use binary64 in source order for
 * luma; the other positive fractions have exact integer equivalents. */
static void portrait_tone(uint8_t *p,int n,int tone) {
    if(tone==0)return;
    if(tone==3){bitmap_tone(p,n,3);return;}
    if(tone==1 || tone==2){
        for(int i=0;i<n;i+=4){
            double l=0.299*p[i]+0.587*p[i+1]+0.114*p[i+2];
            int y=(int)l;
            y+=(l-y)>=0.5;
            p[i]=(tone==1)?(uint8_t)y:limit_channel(((y*152+64)>>7)+24);
            p[i+1]=(uint8_t)y;
            p[i+2]=(tone==1)?(uint8_t)y:limit_channel(((y*107+64)>>7)-4);
        }
        return;
    }
    uint8_t r[256],g[256],b[256];
    for(int i=0;i<256;i++){
        if(tone==4)r[i]=g[i]=b[i]=(uint8_t)((i*128+127)/255);
        else if(tone==5){
            r[i]=limit_channel(((i*129+64)>>7)+15);
            g[i]=(uint8_t)i;
            b[i]=limit_channel((i*120+64)>>7);
        }else{
            r[i]=limit_channel(((i*126+64)>>7)-7);
            g[i]=limit_channel(i-7);
            b[i]=limit_channel(((i*115+64)>>7)+25);
        }
    }
    for(int i=0;i<n;i+=4){
        p[i]=r[p[i]];
        p[i+1]=g[p[i+1]];
        p[i+2]=b[p[i+2]];
    }
}
static int portrait_blur(uint8_t *p,int w,int h,int rx,int ry){
    /* Premultiply, round each clamped box pass independently, then
     * unpremultiply. Two clipped rectangular sums would have different
     * colour near the silhouette and on the image boundary. */
    const int pitch=w*4,bytes=pitch*h;
    const int nx=rx*2+1,ny=ry*2+1;
    uint8_t *middle=HeapAlloc(GetProcessHeap(),0,(size_t)bytes+(size_t)pitch*sizeof(int));
    if(!middle)return 0;
    int *columns=(int*)(middle+bytes);
    for(int i=0;i<bytes;i+=4){
        int a=p[i+3];
        for(int c=0;c<3;c++)p[i+c]=(uint8_t)((p[i+c]*a+127)/255);
    }
    for(int y=0;y<h;y++){
        uint8_t *in=p+y*pitch,*out=middle+y*pitch;
        int s[4]={0,0,0,0};
        for(int d=-rx;d<=rx;d++){
            int x=d<0?0:(d>=w?w-1:d);
            for(int c=0;c<4;c++)s[c]+=in[4*x+c];
        }
        for(int x=0;x<w;x++){
            int lo=x>rx?x-rx:0,hi=x+rx+1<w?x+rx+1:w-1;
            for(int c=0;c<4;c++){
                out[4*x+c]=(uint8_t)((s[c]+rx)/nx);
                s[c]+=in[4*hi+c]-in[4*lo+c];
            }
        }
    }
    memset(columns,0,(size_t)pitch*sizeof(int));
    for(int d=-ry;d<=ry;d++){
        int y=d<0?0:(d>=h?h-1:d);
        for(int k=0;k<pitch;k++)columns[k]+=middle[pitch*y+k];
    }
    for(int y=0;y<h;y++){
        int lo=y>ry?y-ry:0,hi=y+ry+1<h?y+ry+1:h-1;
        uint8_t *out=p+pitch*y,*a=middle+pitch*lo,*b=middle+pitch*hi;
        for(int k=0;k<pitch;k++){
            out[k]=(uint8_t)((columns[k]+ry)/ny);
            columns[k]+=b[k]-a[k];
        }
        for(int k=0;k<pitch;k+=4){
            int alpha=out[k+3];
            for(int c=0;c<3;c++)out[k+c]=alpha?limit_channel((out[k+c]*255+alpha/2)/alpha):0;
        }
    }
    HeapFree(GetProcessHeap(),0,middle);
    return 1;
}
