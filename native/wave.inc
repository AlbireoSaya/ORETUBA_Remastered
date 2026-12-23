/* Restore reversible channel/byte planes with the original 44-byte RIFF
 * header. Delta accumulators wrap at the source bit depth. Never alter the
 * input buffer or decode outside the declared sample extent. */
static uint32_t read32(const uint8_t *p) {
    uint32_t x;
    memcpy(&x,p,sizeof x);
    return x;
}
#include <emmintrin.h>
static GDExtensionPtrConstructor wave_buffer;

/* Modulo 2^16 makes the two running sums associative even across a
 * wrap. Each block produces eight slopes, then eight PCM samples.
 * Biases carry the last lane to the next block, separately per channel. */
typedef struct {
    __m128i slope, value;
} WaveLane;

static inline __m128i wave_scan(__m128i x) {
    x=_mm_add_epi16(x,_mm_slli_si128(x,2));
    x=_mm_add_epi16(x,_mm_slli_si128(x,4));
    return _mm_add_epi16(x,_mm_slli_si128(x,8));
}
static inline __m128i wave_last(__m128i x) {
    return _mm_shuffle_epi32(_mm_shufflehi_epi16(x,255),255);
}
static inline __m128i wave_eight(const uint8_t *src,int count,WaveLane *lane) {
    __m128i lo=_mm_loadl_epi64((const __m128i*)src);
    __m128i hi=_mm_loadl_epi64((const __m128i*)(src+count));
    __m128i z=_mm_unpacklo_epi8(lo,hi);
    __m128i sign=_mm_sub_epi16(_mm_setzero_si128(),_mm_and_si128(z,_mm_set1_epi16(1)));
    __m128i delta=_mm_xor_si128(_mm_srli_epi16(z,1),sign);
    __m128i slope=_mm_add_epi16(wave_scan(delta),lane->slope);
    lane->slope=wave_last(slope);
    __m128i wave=_mm_add_epi16(wave_scan(slope),lane->value);
    lane->value=wave_last(wave);
    return wave;
}
static void wave_samples16(const uint8_t *src, uint8_t *dst, int channels, int count) {
    WaveLane lane[2]={0};
    int i=0;
    if(channels==2) {
        for(;i+8<=count;i+=8){
            __m128i l=wave_eight(src+i,count,lane);
            __m128i r=wave_eight(src+2*count+i,count,lane+1);
            _mm_storeu_si128((__m128i*)(dst+4*i),_mm_unpacklo_epi16(l,r));
            _mm_storeu_si128((__m128i*)(dst+4*i+16),_mm_unpackhi_epi16(l,r));
        }
    } else {
        for(;i+8<=count;i+=8){
            __m128i x=wave_eight(src+i,count,lane);
            _mm_storeu_si128((__m128i*)(dst+2*i),x);
        }
    }
    for(int c=0;c<channels && i<count;c++){
        const uint8_t *plane=src+c*2*count;
        uint32_t slope=(uint32_t)_mm_extract_epi16(lane[c].slope,7);
        uint32_t value=(uint32_t)_mm_extract_epi16(lane[c].value,7);
        for(int j=i;j<count;j++) {
            uint32_t z=(uint32_t)plane[j] | ((uint32_t)plane[j+count]<<8);
            slope+=(z>>1)^(0u-(z&1u));
            value+=slope;
            memcpy(dst+2*(j*channels+c),&value,2);
        }
    }
}
static void wave_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if (n!=1 || get_type(args[0])!=BYTE_ARRAY) return;
    void *packet=byte_ptr((void*)args[0]);
    int64_t size=0;
    byte_size(packet,NULL,&size,0);
    if(size<46 || size>64*1024*1024) return;
    const uint8_t *data=bytes_read(packet,0);
    if(!data || memcmp(data,"RIFF",4) || memcmp(data+8,"WAVEfmt ",8) || memcmp(data+36,"data",4) ||
       read32(data+4)!=size-8 || read32(data+16)!=16 || read32(data+40)!=size-44 ||
       data[20]!=1 || data[21] || data[23] || data[35]) return;
    const int channels=data[22];
    const int bits=data[34];
    if ((bits!=16 && bits!=32) || (channels!=1 && channels!=2)) return;
    const int width=bits/8;
    const int stride=channels*width;
    if((size-44)%stride || data[32]!=stride || data[33]) return;
    const int count=(int)(size-44)/stride;
    uintptr_t output[2];
    /* A fresh array avoids COW copying the entire compressed-order body
     * before replacing every sample. Fall back on the original ABI path. */
    int64_t actual=0;
    if(wave_buffer && byte_resize) {
        wave_buffer(output,NULL);
        GDExtensionConstTypePtr argv[]={&size};
        int64_t rc=-1;
        byte_resize(output,argv,&rc,1);
        if(rc==0) byte_size(output,NULL,&actual,0);
    } else {
        unpack_bytes(output,(void*)args[0]);
        actual=size;
    }
    uint8_t *dest=actual==size ? bytes_write(output,0) : NULL;
    if(dest && dest!=data) {
        memcpy(dest,data,44);
        if(width==2) {
            wave_samples16(data+44,dest+44,channels,count);
        } else for(int c=0;c<channels;c++){
            const uint8_t *plane=data+44+c*width*count;
            uint8_t *out=dest+44+c*width;
            uint32_t slope=0,value=0;
            for(int i=0;i<count;i++){
                uint32_t z=plane[i] | ((uint32_t)plane[i+count]<<8);
                z|=((uint32_t)plane[i+count*2]<<16)|((uint32_t)plane[i+count*3]<<24);
                slope+=(z>>1)^(0u-(z&1u));
                value+=slope;
                memcpy(out+(size_t)i*stride,&value,width);
            }
        }
        destroy(result);
        pack_bytes(result,output);
    }
    destroy_fn(BYTE_ARRAY)(output);
}
