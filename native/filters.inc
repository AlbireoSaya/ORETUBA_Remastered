/* Lucifen OTA bitmap operations. Byte-based arithmetic follows the original
 * VM path, including the intentionally low 16.16 reciprocal for radius <= 4.
 * Inputs, masks and displacement tables stay immutable. */
static inline uint8_t limit_channel(int n) {
    return (uint8_t)(n<0 ? 0 : (n>255 ? 255 : n));
}
static void bitmap_tone(uint8_t *out,int len,int kind) {
    if(kind==5 || kind==6) {
        uint8_t red[256],green[256],blue[256];
        for(int k=0;k<256;k++){
            red[k]=limit_channel(kind==5 ? ((k*129)>>7)+15 : ((k*126)>>7)-7);
            green[k]=limit_channel(kind==5 ? k : k-7);
            blue[k]=limit_channel(kind==5 ? (k*120)>>7 : ((k*115)>>7)+25);
        }
        for(int at=0;at<len;at+=4){
            out[at]=red[out[at]];
            out[at+1]=green[out[at+1]];
            out[at+2]=blue[out[at+2]];
        }
    } else if(kind==10) {
        /* R chapter 06 uses its own RGBA fixture. OTA's two outer weights
         * are reversed. The other portrait program rounds a float. */
        for(int at=0;at<len;at+=4){
            uint8_t y=(uint8_t)((77*out[at]+150*out[at+1]+29*out[at+2])>>8);
            out[at]=out[at+1]=out[at+2]=y;
        }
    } else if(kind==3) {
        for(int at=0;at<len;at+=4) {
            out[at]^=255;
            out[at+1]^=255;
            out[at+2]^=255;
        }
    } else {
        for(int at=0;at<len;at+=4){
            int y=(out[at]*29+out[at+1]*150+out[at+2]*77)>>8;
            out[at]=kind==1?(uint8_t)y:limit_channel(((y*152)>>7)+24);
            out[at+1]=(uint8_t)y;
            out[at+2]=kind==1?(uint8_t)y:limit_channel(((y*107)>>7)-4);
        }
    }
}
#include "portrait_filter.inc"
static int bitmap_blur(uint8_t *out,const uint8_t *in,int w,int h,int radius){
    /* Bounded by width, not by the size of the image or the radius. */
    uint32_t *columns=HeapAlloc(GetProcessHeap(),HEAP_ZERO_MEMORY,(size_t)w*4*sizeof(uint32_t));
    if(!columns)return 0;
    int pitch=w*4;
    for(int y=0;y<=radius && y<h;y++)
        for(int k=0;k<pitch;k++) columns[k]+=in[y*pitch+k];
    for(int y=0;y<h;y++){
        uint32_t total[4]={0,0,0,0};
        int high=y+radius+1<h?y+radius+1:h,low=y>radius?y-radius:0;
        int ny=high-low;
        for(int x=0;x<=radius && x<w;x++)
            for(int c=0;c<4;c++) total[c]+=columns[4*x+c];
        for(int x=0;x<w;x++){
            int right=x+radius+1<w?x+radius+1:w,left=x>radius?x-radius:0;
            uint32_t count=(uint32_t)((right-left)*ny),bias=count/2;
            uint8_t *dst=out+y*pitch+x*4;
            if(radius<=4){
                uint32_t recip=65536u/count;
                for(int c=0;c<4;c++)dst[c]=(uint8_t)(((total[c]+bias)*recip)>>16);
            } else {
                for(int c=0;c<4;c++)dst[c]=(uint8_t)((total[c]+bias)/count);
            }
            if(x>=radius)for(int c=0;c<4;c++)total[c]-=columns[(x-radius)*4+c];
            if(x+radius+1<w)for(int c=0;c<4;c++)total[c]+=columns[(x+radius+1)*4+c];
        }
        if(y>=radius)for(int k=0;k<pitch;k++)columns[k]-=in[(y-radius)*pitch+k];
        if(y+radius+1<h)for(int k=0;k<pitch;k++)columns[k]+=in[(y+radius+1)*pitch+k];
    }
    HeapFree(GetProcessHeap(),0,columns);
    return 1;
}
static void bitmap_distort(uint8_t *out,const uint8_t *in,int w,int h,const uint8_t *rows,int wide,int horizontal,const uint8_t fill[4]){
    for(int y=0;y<h;y++){
        for(int x=0;x<w;x++){
            int column=horizontal ? 10 : (x<10?x:(x>=w-10?x-w+21:10));
            int i=y*21+column;
            int delta=wide ? ((int)rows[i*2]+(int)rows[i*2+1]*256-256) : (int)rows[i]-128;
            int u=x+delta,v=y+(horizontal?0:delta);
            const uint8_t *source=(u>=0 && u<w && v>=0 && v<h)?in+4*(v*w+u):fill;
            memcpy(out+4*(y*w+x),source,4);
        }
    }
}
static void filter_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user;(void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(n!=3 || get_type(args[0])!=BYTE_ARRAY || get_type(args[1])!=BYTE_ARRAY || get_type(args[2])!=NUMBERS)return;
    void *raw=byte_ptr((void*)args[0]),*table=byte_ptr((void*)args[1]);
    void *shape=number_ptr((void*)args[2]);
    int64_t len=0,length=0,count=0;
    byte_size(raw,NULL,&len,0);
    byte_size(table,NULL,&length,0);
    number_size(shape,NULL,&count,0);
    if(count!=8 || len<4 || len>256*1024*1024)return;
    const double *v=numbers_read(shape,0);
    if(!v)return;
    for(int i=0;i<8;i++)if(!(v[i]>=0 && v[i]<=(i<2?8192:255)) || (int)v[i]!=v[i])return;
    int w=(int)v[0],h=(int)v[1],kind=(int)v[2],option=(int)v[3];
    if(w*h*4!=len || kind<1 || kind==4 || kind>10)return;
    if(kind==10 && (option || length || v[4]!=0 || v[5]!=0 || v[6]!=0 || v[7]!=0))return;
    if(kind==8 && (option>1 || (length!=h*21 && length!=h*42)))return;
    if(kind==9 && (option>6 || length || ((v[4]==0)!=(v[5]==0)) || v[6]!=0 || v[7]!=0))return;
    const uint8_t *rows=kind==8?bytes_read(table,0):NULL,*src=bytes_read(raw,0);
    if(!src || (kind==8 && !rows))return;
    uintptr_t buffer[4];
    unpack_bytes(buffer,(void*)args[0]);
    uint8_t *dest=bytes_write(buffer,0);
    if(dest && dest!=src){
        int ok=1;
        if(kind==7)ok=bitmap_blur(dest,src,w,h,option);
        else if(kind==8){
            uint8_t fill[4]={(uint8_t)v[4],(uint8_t)v[5],(uint8_t)v[6],(uint8_t)v[7]};
            bitmap_distort(dest,src,w,h,rows,length==h*42,option,fill);
        }else if(kind==9){
            portrait_tone(dest,(int)len,option);
            if(v[4]>0)ok=portrait_blur(dest,w,h,(int)v[4],(int)v[5]);
        }else bitmap_tone(dest,(int)len,kind);
        if(ok){destroy(result);pack_bytes(result,buffer);}
    }
    destroy_fn(BYTE_ARRAY)(buffer);
}
