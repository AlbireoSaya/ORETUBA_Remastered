/* Scale, protect and merge one complete underlay. The patch is written
 * directly into the result. Scratch is O(output width) and private per call.
 * The general piecewise atlas path stays available in GDScript. */
#define STRIP_LINES 16
static int subregion(const double *p,int64_t bytes,int out[6]) {
    for(int i=0;i<6;i++) {
        if(!(p[i]>=0 && p[i]<=8192) || (int)p[i]!=p[i])return 0;
        out[i]=(int)p[i];
    }
    if(out[4]<1 || out[5]<1 || out[2]+out[4]>out[0] || out[3]+out[5]>out[1])return 0;
    return bytes==(int64_t)out[0]*out[1]*4;
}
static void compose_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user;(void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(!byte_resize || n!=4 || get_type(args[0])!=BYTE_ARRAY || get_type(args[1])!=BYTE_ARRAY ||
        get_type(args[2])!=NUMBERS || get_type(args[3])!=BYTE_ARRAY)return;
    void *top=byte_ptr((void*)args[0]),*base=byte_ptr((void*)args[1]);
    void *params=number_ptr((void*)args[2]),*blank=byte_ptr((void*)args[3]);
    int64_t a=0,b=0,argc=0,empty=0;
    byte_size(top,NULL,&a,0); byte_size(base,NULL,&b,0);
    number_size(params,NULL,&argc,0); byte_size(blank,NULL,&empty,0);
    if(empty || a<=0 || b<=0 || argc<22 || argc>22+128*12)return;
    const double *v=numbers_read(params,0);
    if(!v || !(v[1]>=1 && v[1]<=2048 && v[2]>=1 && v[2]<=2048))return;
    int w=(int)v[1], h=(int)v[2], count=(int)argc-12;
    int64_t bytes=w*h*4;
    int u[6],d[6];
    if(!valid(v,count,bytes) || (v[0]!=2 && v[0]!=3) ||
       !subregion(v+count,a,u) || !subregion(v+count+6,b,d))return;
    const uint8_t *overlay=bytes_read(top,0),*underlay=bytes_read(base,0);
    if(!overlay || !underlay)return;
    size_t workspace=sampler_size(w);
    uint8_t *memory=HeapAlloc(GetProcessHeap(),0,workspace*2+(size_t)STRIP_LINES*w*4);
    if(!memory)return;
    uintptr_t buffer[4];
    unpack_bytes(buffer,(void*)args[3]);
    int64_t rc=-1,length=0;
    GDExtensionConstTypePtr size[]={&bytes};
    byte_resize(buffer,size,&rc,1);
    byte_size(buffer,NULL,&length,0);
    if(rc==0 && length==bytes){
        uint8_t *dest=bytes_write(buffer,0);
        if(dest && dest!=overlay && dest!=underlay){
            Sampler upper_layer,lower_layer;
            sampler_init(&upper_layer,overlay+4*(u[3]*u[0]+u[2]),u[0]*4,u[4],u[5],w,h,memory);
            sampler_init(&lower_layer,underlay+4*(d[3]*d[0]+d[2]),d[0]*4,d[4],d[5],w,h,memory+workspace);
            uint8_t *scratch=memory+2*workspace;
            for(int y=0;y<h;y+=STRIP_LINES) {
                int stop=y+STRIP_LINES<h?y+STRIP_LINES:h;
                uint8_t *out=dest+y*w*4;
                sampler_write(&upper_layer,out,y,stop);
                sampler_write(&lower_layer,scratch,y,stop);
                alpha_strip(out,scratch,v,count,y,stop);
                merge_portrait(out,scratch,(stop-y)*w*4,v[0]==3);
            }
            destroy(result);
            pack_bytes(result,buffer);
        }
    }
    destroy_fn(BYTE_ARRAY)(buffer);
    HeapFree(GetProcessHeap(),0,memory);
}
#undef STRIP_LINES
