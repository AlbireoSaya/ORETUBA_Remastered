/* 8-bit RGBA bilinear crop in one pass. The coordinate convention is
 * Godot 4.7 Image.INTERPOLATE_BILINEAR (core/io/image.cpp). Map pixel
 * centers once per axis. Each output pixel is the floor of four unsigned
 * weights summing to 65536. SSE2 is baseline for the x64 release.
 * Keep the original source, including any texture cache, read-only. */
#include <emmintrin.h>

typedef struct {int offset; uint16_t mix;} Axis;
static Axis at_center(int index,int src,int target) {
    int64_t u=((2LL*index+1)*128*src)/target-128;
    if(u<=0 || src==1)return (Axis){0,0};
    if(u>=(src-1)*256)return (Axis){src-2,256};
    return (Axis){(int)(u/256),(uint16_t)(u&255)};
}
static inline __m128i x_pair(const uint8_t *row, Axis pt,int single) {
    uint64_t pair;
    if(single) {
        uint32_t sample;
        memcpy(&sample,row,4);
        pair=(uint64_t)sample*0x100000001ull;
    } else {
        memcpy(&pair,row+4*pt.offset,8);
    }
    return _mm_cvtsi64_si128((int64_t)pair);
}
static void sample_rows(uint8_t *dst,const uint8_t *src,int pitch,int w,int h,int cols,int rows,const Axis *map,int first,int end) {
    const __m128i zero=_mm_setzero_si128();
    const __m128i bias=_mm_set1_epi16((int16_t)0x8000);
    for(int y=first;y<end;y++){
        const Axis py=at_center(y,h,rows);
        const uint8_t *a=src+pitch*py.offset;
        const uint8_t *b=h==1?a:a+pitch;
        const __m128i vert=_mm_set1_epi32((py.mix<<16)|(256-py.mix));
        for(int x=0;x<cols;x++,dst+=4){
            const Axis px=map[x];
            __m128i upper=x_pair(a,px,w==1);
            __m128i lower_row=x_pair(b,px,w==1);
            __m128i l=_mm_unpacklo_epi8(_mm_unpacklo_epi32(upper,lower_row),zero);
            __m128i r=_mm_unpacklo_epi8(_mm_unpacklo_epi32(_mm_srli_si128(upper,4),_mm_srli_si128(lower_row,4)),zero);
            __m128i u=_mm_mullo_epi16(_mm_sub_epi16(r,l),_mm_set1_epi16((int16_t)px.mix));
            /* Range 0..65280, translate to signed 16-bit for madd. */
            __m128i mid=_mm_xor_si128(_mm_add_epi16(_mm_slli_epi16(l,8),u),bias);
            __m128i lanes=_mm_unpacklo_epi16(mid,_mm_srli_si128(mid,8));
            __m128i values=_mm_srai_epi32(_mm_madd_epi16(lanes,vert),16);
            uint32_t actual=(uint32_t)_mm_cvtsi128_si32(_mm_packs_epi16(_mm_packs_epi32(values,zero),zero))^0x80808080u;
            memcpy(dst,&actual,4);
        }
    }
}

/* A small portrait underlay often covers four to six output rows for one
 * source row. Interpolate it once horizontally, retaining the full 16 bits.
 * Two rows stay live across strips. No intermediate byte rounding. */
typedef struct {
    const uint8_t *src;
    int pitch,w,h,cols,rows,padded,cache;
    int from[2];
    uint8_t *plane[2];
    Axis *map;
} Sampler;
static size_t sampler_size(int width) {
    return (size_t)width*sizeof(Axis)+((width+3u)&~3u)*16;
}
static void sampler_init(Sampler *s,const uint8_t *src,int pitch,int w,int h,int cols,int rows,void *workspace){
    s->src=src;s->pitch=pitch;s->w=w;s->h=h;s->cols=cols;s->rows=rows;
    s->cache=rows*4>5*h;
    s->map=workspace;
    s->padded=(cols+3)&~3;
    s->plane[0]=(uint8_t *)(s->map+cols);
    s->plane[1]=s->plane[0]+s->padded*8;
    s->from[0]=s->from[1]=-1;
    for(int x=0;x<cols;x++)s->map[x]=at_center(x,w,cols);
}
static const uint8_t *sampler_line(Sampler *s,int row){
    int slot=row&1;
    uint8_t *out=s->plane[slot];
    if(s->from[slot]==row)return out;
    s->from[slot]=row;
    const __m128i zero=_mm_setzero_si128(),bias=_mm_set1_epi16((int16_t)0x8000);
    const uint8_t *src=s->src+s->pitch*row;
    if(s->padded!=s->cols)memset(out+(s->padded-4)*8,0,32);
    for(int x=0;x<s->cols;x+=2) {
        Axis a=s->map[x],b=s->map[x+1<s->cols?x+1:x];
        __m128i both=_mm_unpacklo_epi32(x_pair(src,a,s->w==1),x_pair(src,b,s->w==1));
        __m128i left=_mm_unpacklo_epi8(both,zero),right=_mm_unpackhi_epi8(both,zero);
        __m128i u=_mm_unpacklo_epi64(_mm_set1_epi16((int16_t)a.mix),_mm_set1_epi16((int16_t)b.mix));
        __m128i delta=_mm_mullo_epi16(_mm_sub_epi16(right,left),u);
        __m128i mid=_mm_add_epi16(_mm_slli_epi16(left,8),delta);
        _mm_storeu_si128((__m128i*)(out+x*8),_mm_xor_si128(mid,bias));
    }
    return out;
}
static inline __m128i vertical_pair(const uint8_t *a,const uint8_t *b,__m128i v){
    __m128i top=_mm_loadu_si128((const __m128i*)a),bottom=_mm_loadu_si128((const __m128i*)b);
    __m128i lhs=_mm_madd_epi16(_mm_unpacklo_epi16(top,bottom),v);
    __m128i rhs=_mm_madd_epi16(_mm_unpackhi_epi16(top,bottom),v);
    return _mm_packs_epi32(_mm_srai_epi32(lhs,16),_mm_srai_epi32(rhs,16));
}
static void sampler_write(Sampler *s,uint8_t *dst,int first,int end){
    if(s->cols==s->w && s->rows==s->h){
        for(int y=first;y<end;y++,dst+=s->cols*4)
            memcpy(dst,s->src+s->pitch*y,(size_t)s->cols*4);
        return;
    }
    if(!s->cache){
        sample_rows(dst,s->src,s->pitch,s->w,s->h,s->cols,s->rows,s->map,first,end);
        return;
    }
    const __m128i bias=_mm_set1_epi8((char)0x80);
    for(int y=first;y<end;y++,dst+=s->cols*4){
        const Axis py=at_center(y,s->h,s->rows);
        const uint8_t *a=sampler_line(s,py.offset);
        const uint8_t *b=s->h==1?a:sampler_line(s,py.offset+1);
        const __m128i v=_mm_set1_epi32((py.mix<<16)|(256-py.mix));
        for(int x=0;x<s->cols;x+=4){
            __m128i first_two=vertical_pair(a+8*x,b+8*x,v);
            __m128i next_two=vertical_pair(a+8*x+16,b+8*x+16,v);
            __m128i rgba=_mm_xor_si128(_mm_packs_epi16(first_two,next_two),bias);
            if(x+4<=s->cols)_mm_storeu_si128((__m128i*)(dst+x*4),rgba);
            else memcpy(dst+x*4,&rgba,(size_t)(s->cols-x)*4);
        }
    }
}

static void scale_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(!byte_resize || n!=3 || get_type(args[0])!=BYTE_ARRAY || get_type(args[1])!=NUMBERS || get_type(args[2])!=BYTE_ARRAY) return;
    void *source=byte_ptr((void*)args[0]),*params=number_ptr((void*)args[1]);
    void *blank=byte_ptr((void*)args[2]);
    int64_t count=0,length=0,empty=0;
    byte_size(source,NULL,&length,0); number_size(params,NULL,&count,0); byte_size(blank,NULL,&empty,0);
    if(length<=0 || count!=8 || empty!=0)return;
    const double *p=numbers_read(params,0);
    if(!p)return;
    for(int i=0;i<8;i++)if(!(p[i]>=0 && p[i]<=8192) || (int)p[i]!=p[i])return;
    const int sw=p[0],sh=p[1],x=p[2],y=p[3],w=p[4],h=p[5],dw=p[6],dh=p[7];
    if(!w || !h || !dw || !dh || x+w>sw || y+h>sh || sw*sh*4!=length || dw*dh>16*1024*1024)return;
    const uint8_t *pixels=bytes_read(source,0);
    if(!pixels)return;
    Axis *map=(Axis*)HeapAlloc(GetProcessHeap(),0,sampler_size(dw));
    if(!map)return;
    uintptr_t buffer[4];
    unpack_bytes(buffer,(void*)args[2]);
    int64_t bytes=dw*dh*4,rc=-1,actual=0;
    GDExtensionConstTypePtr argv[]={&bytes};
    byte_resize(buffer,argv,&rc,1);
    byte_size(buffer,NULL,&actual,0);
    if(rc==0 && actual==bytes){
        uint8_t *out=bytes_write(buffer,0);
        if(out && out!=pixels){
            Sampler sampler;
            sampler_init(&sampler,pixels+4*(sw*y+x),sw*4,w,h,dw,dh,map);
            sampler_write(&sampler,out,0,dh);
            destroy(result);
            pack_bytes(result,buffer);
        }
    }
    destroy_fn(BYTE_ARRAY)(buffer);
    HeapFree(GetProcessHeap(),0,map);
}
