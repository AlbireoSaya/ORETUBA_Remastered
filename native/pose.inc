/* Point sampling for the existing 2-D portrait rigs. Input samples (including
 * trigonometry, neck/wrist offsets and clamping) are supplied by the original
 * GDScript. Keep every Vector2 operation in binary32 and do not fuse mul-adds. */
typedef struct { float x, y; } PoseXY;
static inline PoseXY pplus(PoseXY a,PoseXY b) { return (PoseXY){a.x+b.x,a.y+b.y}; }
static inline PoseXY pminus(PoseXY a,PoseXY b) { return (PoseXY){a.x-b.x,a.y-b.y}; }
static inline PoseXY ptimes(PoseXY a,float b) { return (PoseXY){a.x*b,a.y*b}; }
static inline PoseXY pget(const uint8_t *buf, size_t index) {
    PoseXY p;
    memcpy(&p,buf+index*sizeof p,sizeof p);
    return p;
}
static inline float pweight(const uint8_t *buf, size_t index) {
    float w;
    memcpy(&w,buf+index*sizeof w,sizeof w);
    return w;
}
static inline void pstore(uint8_t *buf,size_t index,PoseXY p) {
    memcpy(buf+index*sizeof p,&p,sizeof p);
}
static int wave_points(uint8_t *dst,uint32_t count,const uint8_t *input,uint32_t n,const double *gain) {
    if (n==0 || (gain[0]==0 && gain[1]==0 && gain[2]==0 && gain[3]==0 && gain[4]==0)) return 1;
    const uint8_t *terms=input+4*n;
    for (uint32_t j=0;j<n;j++) {
        uint32_t point=read32(input+4*j);
        if(point>=count)return 0;
        PoseXY delta=ptimes(pget(terms,j),(float)gain[0]);
        for (int k=1;k<5;k++) delta=pplus(delta,ptimes(pget(terms,k*n+j),(float)gain[k]));
        pstore(dst,point,pplus(pget(dst,point),delta));
    }
    return 1;
}
static inline PoseXY pinterpolate(PoseXY from,PoseXY to,float f) {
    return pplus(from,ptimes(pminus(to,from),f));
}
static int pose_eval(const uint8_t *src,uint8_t *dst,uint32_t count,const uint8_t *w,
                     int64_t size,const double *v,int64_t fields) {
    uint32_t kind=read32(w), hair=read32(w+4),cloth=read32(w+8),support=read32(w+12);
    if((kind!=1 && kind!=2) || hair>count || cloth>count || support>count)return 0;
    if (fields!=(kind==2 && support?27:24))return 0;
    const unsigned base_size=(kind==1?24:36)*count;
    if (size!=16+base_size+44*(hair+cloth)+(kind==1?12:20)*support)return 0;
    const uint8_t *head=w+16,*a=head+4*count,*b=a+8*count,*c=b+8*count;
    PoseXY neck={(float)v[0],(float)v[1]},anchor={(float)v[2],(float)v[3]};
    PoseXY ex={(float)v[4],(float)v[5]},ey={(float)v[6],(float)v[7]};
    PoseXY wrist={(float)v[8],(float)v[9]};
    const float breath=(float)v[10],lean=(float)v[11],elbow=(float)v[12],reaction=(float)v[13];
    for(uint32_t i=0;i<count;i++) {
        PoseXY val=pget(src,i);
        PoseXY offset=ptimes(pget(a,i),breath);
        if (kind==1) {
            offset=pplus(offset,ptimes(pget(b,i),lean));
            offset=pplus(offset,ptimes(wrist,pweight(c,i)));
        } else {
            offset=pplus(offset,ptimes(pget(b,i),elbow));
            offset=pplus(offset,ptimes(pget(c,i),lean));
            offset=pplus(offset,ptimes(pget(c+8*count,i),reaction));
        }
        const float mix=pweight(head,i);
        if(mix>0) {
            PoseXY rel=pminus(val,neck);
            PoseXY rotated=pplus(ptimes(ex,rel.x),ptimes(ey,rel.y));
            offset=pplus(offset,ptimes(pminus(pplus(anchor,rotated),val),mix));
        }
        pstore(dst,i,pplus(val,offset));
    }
    const uint8_t *stream=w+16+base_size;
    if (!wave_points(dst,count,stream,hair,v+14) ||
        !wave_points(dst,count,stream+44*hair,cloth,v+19))return 0;
    const uint8_t *foot=stream+(hair+cloth)*44;
    if (kind==2) {
        if (!support || !v[24])return 1;
        PoseXY lowered={(float)v[25],(float)v[26]};
        for (uint32_t j=0;j<support;j++) {
            uint32_t i=read32(foot+4*j);
            if(i>=count)return 0;
            PoseXY origin=pget(src,i),to=lowered;
            const uint8_t *weight=foot+4*support+16*j;
            if (pweight(weight,2)>0) {
                PoseXY r=pminus(origin,neck);
                PoseXY rot=pplus(ptimes(ex,r.x),ptimes(ey,r.y));
                to=pinterpolate(wrist,pminus(pplus(anchor,rot),origin),pweight(weight,1));
            }
            to.y*=pweight(weight,3);
            pstore(dst,i,pinterpolate(pget(dst,i),pplus(origin,to),pweight(weight,0)));
        }
        return 1;
    }
    for(uint32_t j=0;j<support;j++) {
        uint32_t i=read32(foot+4*j);
        if(i>=count)return 0;
        PoseXY origin=pget(src,i),d=pminus(pget(dst,i),origin);
        PoseXY wgt=pget(foot+4*support,j);
        pstore(dst,i,pplus(origin,(PoseXY){d.x*wgt.x,d.y*wgt.y}));
    }
    return 1;
}
static void pose_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(n!=3 || get_type(args[0])!=BYTE_ARRAY || get_type(args[1])!=BYTE_ARRAY || get_type(args[2])!=NUMBERS)return;
    void *base=byte_ptr((void*)args[0]),*shape=byte_ptr((void*)args[1]),*input=number_ptr((void*)args[2]);
    int64_t bytes=0,layout=0,fields=0;
    byte_size(base,NULL,&bytes,0);
    byte_size(shape,NULL,&layout,0);
    number_size(input,NULL,&fields,0);
    if(bytes<8 || (bytes%8) || bytes>8*16384 || layout<16 || layout>3*1024*1024 || (fields!=24 && fields!=27))return;
    const double *sample=numbers_read(input,0);
    const uint8_t *src=bytes_read(base,0),*weights=bytes_read(shape,0);
    if(!sample || !src || !weights)return;
    for(int i=0;i<fields;i++)if(!(sample[i]>-1.e6 && sample[i]<1.e6))return;
    uint64_t copy[4];
    unpack_bytes(copy,(void*)args[0]);
    uint8_t *dst=bytes_write(copy,0);
    if(dst && dst!=src && pose_eval(src,dst,(uint32_t)(bytes/8),weights,layout,sample,fields)) {
        destroy(result);
        pack_bytes(result,copy);
    }
    destroy_fn(BYTE_ARRAY)(copy);
}

/* Apply the sampled offsets to an independently padded original canvas. */
static void map_pose_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user; (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(n!=4 || get_type(args[3])!=NUMBERS)return;
    const uint8_t *data[3];
    int64_t bytes=0;
    for(int k=0;k<3;k++){
        if(get_type(args[k])!=BYTE_ARRAY)return;
        void *b=byte_ptr((void*)args[k]);
        int64_t length=0;
        byte_size(b,NULL,&length,0);
        if(length<8 || length>8*16384 || length%8 || (k && length!=bytes))return;
        bytes=length;
        data[k]=bytes_read(b,0);
        if (!data[k])return;
    }
    void *input=number_ptr((void*)args[3]);
    int64_t fields=0;
    number_size(input,NULL,&fields,0);
    if(fields!=1)return;
    const double *v=numbers_read(input,0);
    if(!v || !(v[0]>0 && v[0]<1024))return;
    const float ratio=(float)v[0];
    uint64_t copy[4];
    unpack_bytes(copy,(void*)args[0]);
    uint8_t *dst=bytes_write(copy,0);
    if(dst && dst!=data[0]){
        for(int64_t i=0;i<bytes/8;i++)
            pstore(dst,i,pplus(pget(data[0],i),ptimes(pminus(pget(data[2],i),pget(data[1],i)),ratio)));
        destroy(result);
        pack_bytes(result,copy);
    }
    destroy_fn(BYTE_ARRAY)(copy);
}
