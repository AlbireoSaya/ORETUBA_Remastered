/* Plane inverse for little-endian ARM64. NEON is part of the base ABI.
 * Both scans wrap at 16 bits. Never read into the next plane at the tail. */
#include <arm_neon.h>
static GDExtensionPtrConstructor wave_buffer;

typedef struct {uint16x8_t slope,value;} WaveLane;

static inline uint16x8_t wave_sum(uint16x8_t x,uint16x8_t *carry) {
    uint16x8_t z=vdupq_n_u16(0);
    x=vaddq_u16(x,vextq_u16(z,x,7));
    x=vaddq_u16(x,vextq_u16(z,x,6));
    x=vaddq_u16(x,vextq_u16(z,x,4));
    x=vaddq_u16(x,*carry);
    *carry=vdupq_laneq_u16(x,7);
    return x;
}

static inline uint16x8_t wave_block(const uint8_t *p,int count,WaveLane *lane) {
    uint16x8_t lo=vmovl_u8(vld1_u8(p)),hi=vmovl_u8(vld1_u8(p+count));
    uint16x8_t word=vsliq_n_u16(lo,hi,8);
    uint16x8_t mask=vsubq_u16(vdupq_n_u16(0),vandq_u16(word,vdupq_n_u16(1)));
    uint16x8_t delta=veorq_u16(vshrq_n_u16(word,1),mask);
    return wave_sum(wave_sum(delta,&lane->slope),&lane->value);
}

static void wave_samples16(const uint8_t *src,uint8_t *dst,int channels,int count) {
    WaveLane lane[2]={0};
    int i=0;
    if(channels==2) {
        for(;i+8<=count;i+=8) {
            uint16x8x2_t stereo;
            stereo.val[0]=wave_block(src+i,count,lane);
            stereo.val[1]=wave_block(src+2*count+i,count,lane+1);
            vst2q_u16((uint16_t *)(dst+4*i),stereo);
        }
    } else {
        for(;i+8<=count;i+=8)
            vst1q_u16((uint16_t *)(dst+2*i),wave_block(src+i,count,lane));
    }
    for(int c=0;c<channels && i<count;c++) {
        const uint8_t *p=src+c*2*count;
        uint32_t slope=vgetq_lane_u16(lane[c].slope,7);
        uint32_t value=vgetq_lane_u16(lane[c].value,7);
        for(int j=i;j<count;j++) {
            uint32_t z=p[j] | ((uint32_t)p[j+count]<<8);
            slope+=(z>>1)^(0u-(z&1u));
            value+=slope;
            memcpy(dst+2*(j*channels+c),&value,2);
        }
    }
}
