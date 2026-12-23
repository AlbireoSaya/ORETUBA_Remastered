/* Equivalent to RGBA8 Image.blend_rect over opaque transition pages.
 * Each channel uses the same float divisions, order and truncation as
 * the shipping engine. Do not enable reciprocal math or FMA contraction.
 * The caller can retry the standard renderer on any failed precondition. */
static void blend_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(n!=3 || get_type(args[0])!=BYTE_ARRAY || get_type(args[1])!=BYTE_ARRAY || get_type(args[2])!=NUMBERS) return;
    void *dst=byte_ptr((void*)args[0]),*src=byte_ptr((void*)args[1]);
    void *params=number_ptr((void*)args[2]);
    int64_t dl=0,sl=0,count=0;
    byte_size(dst,NULL,&dl,0);
    byte_size(src,NULL,&sl,0);
    number_size(params,NULL,&count,0);
    if(count!=11 || dl<4 || sl<4 || dl>128*1024*1024 || sl>256*1024*1024) return;
    const double *v=numbers_read(params,0);
    if(!v) return;
    for(int i=0;i<10;i++) if(!(v[i]>=0 && v[i]<=8192) || (int)v[i]!=v[i]) return;
    const int dw=(int)v[0],dh=(int)v[1],sw=(int)v[2],sh=(int)v[3];
    const int x=(int)v[4],y=(int)v[5],u=(int)v[6],z=(int)v[7],w=(int)v[8],h=(int)v[9];
    const double opacity=v[10];
    if(w<=0 || h<=0 || dw*dh*4!=dl || sw*sh*4!=sl ||
        x+w>dw || y+h>dh || u+w>sw || z+h>sh || !(opacity>0.0 && opacity<=1.0)) return;
    const uint8_t *old=bytes_read(dst,0), *pixels=bytes_read(src,0);
    if(!old || !pixels) return;
    uintptr_t buffer[4];
    unpack_bytes(buffer,(void*)args[0]);
    uint8_t *base=bytes_write(buffer,0);
    if(!base || base==old || base==pixels) goto done;
    uint8_t alpha[256];
    for(int i=0;i<256;i++) alpha[i]=weight((uint8_t)i,opacity);
    for(int row=0;row<h;row++) {
        uint8_t *d=base+4*((row+y)*dw+x);
        const uint8_t *s=pixels+4*((row+z)*sw+u);
        for(int col=0;col<w;col++,s+=4,d+=4) {
            if(d[3]!=255) goto done;
            int a=alpha[s[3]];
            if(a==0) continue;
            if(a==255) {
                memcpy(d,s,4);
                continue;
            }
            const float f=rgba_channel[a], b=1.0f-f;
            for(int c=0;c<3;c++) {
                const float value=rgba_channel[d[c]]*b+rgba_channel[s[c]]*f;
                d[c]=(uint8_t)(value*255.0f);
            }
        }
    }
    destroy(result);
    pack_bytes(result,buffer);
done:
    destroy_fn(BYTE_ARRAY)(buffer);
}
