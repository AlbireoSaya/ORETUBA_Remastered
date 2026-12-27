/* Keep horizontal values at 8.8 precision, then accumulate the two row
 * contributions in 32 bits. The only truncation is the final high half.
 * Sampling coordinates and cache sizing are shared with the SSE2 build. */
#include <arm_neon.h>

static inline uint16x4_t horizontal(const uint8_t *row,Axis x,int single) {
    uint8x8_t pair=single ? vreinterpret_u8_u32(vdup_n_u32(read32(row))) :
                            vld1_u8(row+4*x.offset);
    uint16x8_t wide=vmovl_u8(pair);
    uint16x4_t left=vget_low_u16(wide),right=vget_high_u16(wide);
    return vmla_n_u16(vshl_n_u16(left,8),vsub_u16(right,left),x.mix);
}

static inline uint16x4_t vertical(uint16x4_t a,uint16x4_t b,uint16_t mix) {
    return vshrn_n_u32(vmlal_n_u16(vmull_n_u16(a,256-mix),b,mix),16);
}

static const uint16_t *sampler_line(Sampler *s,int row) {
    int slot=row&1;
    uint16_t *out=(uint16_t *)s->plane[slot];
    if(s->from[slot]==row) return out;
    const uint8_t *p=s->src+s->pitch*row;
    for(int x=0;x<s->cols;x++)
        vst1_u16(out+4*x,horizontal(p,s->map[x],s->w==1));
    s->from[slot]=row;
    return out;
}

static void sampler_write(Sampler *s,uint8_t *dst,int first,int end) {
    for(int y=first;y<end;y++) {
        if(s->cols==s->w && s->rows==s->h) {
            memcpy(dst,s->src+s->pitch*y,(size_t)s->cols*4);
            dst+=4*s->cols;
            continue;
        }
        Axis py=at_center(y,s->h,s->rows);
        int bottom=py.offset+(s->h!=1);
        if(!s->cache) {
            const uint8_t *a=s->src+s->pitch*py.offset,*b=s->src+s->pitch*bottom;
            for(int x=0;x<s->cols;x++,dst+=4) {
                uint16x4_t p=horizontal(a,s->map[x],s->w==1);
                uint16x4_t q=horizontal(b,s->map[x],s->w==1);
                uint16x4_t v=vertical(p,q,py.mix);
                uint8x8_t pair=vmovn_u16(vcombine_u16(v,v));
                memcpy(dst,&pair,4);
            }
            continue;
        }
        const uint16_t *a=sampler_line(s,py.offset),*b=sampler_line(s,bottom);
        int x=0;
        for(;x+2<=s->cols;x+=2,dst+=8) {
            uint16x4_t p=vertical(vld1_u16(a+4*x),vld1_u16(b+4*x),py.mix);
            uint16x4_t q=vertical(vld1_u16(a+4*x+4),vld1_u16(b+4*x+4),py.mix);
            vst1_u8(dst,vmovn_u16(vcombine_u16(p,q)));
        }
        if(x<s->cols) {
            uint16x4_t v=vertical(vld1_u16(a+4*x),vld1_u16(b+4*x),py.mix);
            uint8x8_t pair=vmovn_u16(vcombine_u16(v,v));
            memcpy(dst,&pair,4);
            dst+=4;
        }
    }
}
