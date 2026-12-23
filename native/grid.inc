/* Legacy portrait samples. This is the CPU rule grid, distinct from the HD
 * drawing grid and from the engine's Image.resize convention. Match the old
 * script's float32 horizontal weights, double vertical weights, transparent
 * extension outside the source, half-up alpha and straight output color. */
typedef struct {int x; double dx;} NativeX;
static void sample_grid(uint8_t *out,const uint8_t *data, const double *spec, NativeX *columns) {
    const int sw=spec[0], sh=spec[1], dw=spec[2], dh=spec[3];
    const double ox=spec[4],oy=spec[5],rx=spec[6],ry=spec[7];
    for (int x=0;x<dw;x++) {
        const double u=ox+(x+0.5)*rx-0.5;
        const double low=floor(u);
        columns[x]=(NativeX){(int)low,(double)(float)(u-low)};
    }
    memset(out,0,4*(size_t)dw*dh);
    for(int y=0;y<dh;y++) {
        const double v=oy+(y+0.5)*ry-0.5;
        if(v<-1.0 || v>=sh) continue;
        const int iy=(int)floor(v);
        const double dy=v-iy;
        const uint8_t *top=data+4*sw*(iy<0?0:iy);
        const uint8_t *bottom=iy+1<sh ? data+4*sw*(iy+1):top;
        uint8_t *p=out+4*dw*y;
        for(int x=0;x<dw;x++,p+=4) {
            const int ix=columns[x].x;
            if(ix<-1 || ix>=sw) continue;
            int u=4*(ix<0?0:ix), r=ix+1<sw?4*(ix+1):u;
            const uint8_t *a=top+u,*b=top+r,*c=bottom+u,*d=bottom+r;
            if(!(a[3]|b[3]|c[3]|d[3]))continue;
            double dx=columns[x].dx;
            double w0=iy>=0 && ix>=0?(1.0-dx)*(1.0-dy)*a[3]:0.0;
            double w1=iy>=0 && ix+1<sw?dx*(1.0-dy)*b[3]:0.0;
            double w2=iy+1<sh && ix>=0?(1.0-dx)*dy*c[3]:0.0;
            double w3=iy+1<sh && ix+1<sw?dx*dy*d[3]:0.0;
            double sum=w0+w1+w2+w3;
            if(sum<0.5)continue;
            p[3]=(uint8_t)round(sum);
            for(int k=0;k<3;k++) {
                double f=(w0*a[k]+w1*b[k]+w2*c[k]+w3*d[k])/sum;
                p[k]=(uint8_t)round(f);
            }
        }
    }
}
static void grid_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(!byte_resize || n!=3 || get_type(args[0])!=BYTE_ARRAY || get_type(args[1])!=NUMBERS || get_type(args[2])!=BYTE_ARRAY) return;
    void *source=byte_ptr((void*)args[0]),*params=number_ptr((void*)args[1]),*blank=byte_ptr((void*)args[2]);
    int64_t count=0,length=0,empty=0;
    byte_size(source,NULL,&length,0); number_size(params,NULL,&count,0); byte_size(blank,NULL,&empty,0);
    if(length<=0 || count!=8 || empty!=0)return;
    const double *p=numbers_read(params,0);
    if(!p)return;
    for(int i=0;i<4;i++)if(!(p[i]>=1 && p[i]<=8192) || (int)p[i]!=p[i])return;
    for(int i=4;i<8;i++)if(!(p[i]>=-16384.0 && p[i]<=16384.0))return;
    const int sw=p[0],sh=p[1],dw=p[2],dh=p[3];
    if(sw*sh*4!=length || dw*dh>16*1024*1024 || p[6]<=0.0 || p[7]<=0.0)return;
    const uint8_t *pixels=bytes_read(source,0);
    if(!pixels)return;
    NativeX *columns=HeapAlloc(GetProcessHeap(),0,sizeof(NativeX)*dw);
    if(!columns)return;
    uintptr_t buffer[4];
    unpack_bytes(buffer,(void*)args[2]);
    int64_t bytes=dw*dh*4,rc=-1,actual=0;
    GDExtensionConstTypePtr argv[]={&bytes};
    byte_resize(buffer,argv,&rc,1);
    byte_size(buffer,NULL,&actual,0);
    if(rc==0 && actual==bytes){
        uint8_t *out=bytes_write(buffer,0);
        if(out && out!=pixels){
            sample_grid(out,pixels,p,columns);
            destroy(result);
            pack_bytes(result,buffer);
        }
    }
    destroy_fn(BYTE_ARRAY)(buffer);
    HeapFree(GetProcessHeap(),0,columns);
}
