/* Same registration as the per-image fallback, including gaps and later
 * patches overwriting earlier ones. Validate every view before allocating
 * or taking any destination pointer. Inputs are borrowed for this call only. */
#define PART_COUNT 48
#define PART_ROWS 16
typedef struct {
    int rect[6],x,y,w,h;
    const uint8_t *pixels;
    Sampler sample;
} PortraitPiece;

static void pieces_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user;(void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if(n!=3 || !wave_buffer || !byte_resize || get_type(args[0])!=BYTE_ARRAY ||
       get_type(args[1])!=GDEXTENSION_VARIANT_TYPE_ARRAY || get_type(args[2])!=NUMBERS)return;
    void *top=byte_ptr((void*)args[0]),*list=tree_array((void*)args[1]);
    void *params=number_ptr((void*)args[2]);
    int64_t length=0,count=0,num=0;
    byte_size(top,NULL,&length,0);
    tree_count(list,NULL,&count,0);
    number_size(params,NULL,&num,0);
    if(length<=0 || count<1 || count>PART_COUNT || num<16+10*count || num>16+128*12+10*count)return;
    const double *v=numbers_read(params,0);
    const uint8_t *upper_pixels=bytes_read(top,0);
    if(!v || !upper_pixels || !(v[1]>=1 && v[1]<=2048 && v[2]>=1 && v[2]<=2048))return;
    int fields=(int)(num-6-10*count),w=(int)v[1],h=(int)v[2],source[6];
    int64_t bytes=(int64_t)w*h*4;
    if((v[0]!=2 && v[0]!=3) || !valid(v,fields,bytes) || !subregion(v+fields,length,source))return;
    PortraitPiece pieces[PART_COUNT];
    size_t storage=sampler_size(w);
    int64_t remaining=(int64_t)w*h*4;
    for(int i=0;i<count;i++){
        GDExtensionConstVariantPtr item=tree_at(list,i);
        if(!item || get_type(item)!=BYTE_ARRAY)return;
        void *layer=byte_ptr((void*)item);
        int64_t len=0;
        byte_size(layer,NULL,&len,0);
        const double *row=v+fields+6+10*i;
        PortraitPiece *part=pieces+i;
        if(len<=0 || !subregion(row,len,part->rect))return;
        for(int k=6;k<10;k++)if(!(row[k]>=0 && row[k]<=2048) || (int)row[k]!=row[k])return;
        part->x=(int)row[6];part->y=(int)row[7];part->w=(int)row[8];part->h=(int)row[9];
        if(!part->w || !part->h || part->x+part->w>w || part->y+part->h>h)return;
        remaining-=(int64_t)part->w*part->h;
        if(remaining<0)return;
        part->pixels=bytes_read(layer,0);
        if(!part->pixels)return;
        storage+=sampler_size(part->w);
    }
    const size_t stripe=(size_t)PART_ROWS*w*4;
    uint8_t *memory=HeapAlloc(GetProcessHeap(),0,storage+stripe);
    if(!memory)return;
    uintptr_t buffer[4];
    wave_buffer(buffer,NULL);
    int64_t rc=-1,capacity=0;
    GDExtensionConstTypePtr requested[]={&bytes};
    byte_resize(buffer,requested,&rc,1);
    byte_size(buffer,NULL,&capacity,0);
    uint8_t *dest=(rc==0 && capacity==bytes)?bytes_write(buffer,0):NULL;
    if(dest){
        Sampler overlay;
        sampler_init(&overlay,upper_pixels+4*(source[3]*source[0]+source[2]),source[0]*4,
                      source[4],source[5],w,h,memory);
        size_t offset=sampler_size(w);
        for(int i=0;i<count;i++){
            PortraitPiece *part=pieces+i;
            const int *r=part->rect;
            sampler_init(&part->sample,part->pixels+4*(r[3]*r[0]+r[2]),r[0]*4,
                         r[4],r[5],part->w,part->h,memory+offset);
            offset+=sampler_size(part->w);
        }
        uint8_t *under=memory+storage;
        for(int y=0;y<h;y+=PART_ROWS){
            int stop=y+PART_ROWS<h?y+PART_ROWS:h;
            uint8_t *out=dest+4*y*w;
            int span=(stop-y)*w*4;
            sampler_write(&overlay,out,y,stop);
            memset(under,0,(size_t)span);
            for(int i=0;i<count;i++){
                PortraitPiece *part=pieces+i;
                int first=part->y>y?part->y:y;
                int last=part->y+part->h<stop?part->y+part->h:stop;
                if(first>=last)continue;
                uint8_t *at=under+4*((first-y)*w+part->x);
                if(part->w==w)sampler_write(&part->sample,at,first-part->y,last-part->y);
                else for(int row=first;row<last;row++)
                    sampler_write(&part->sample,at+4*(row-first)*w,row-part->y,row-part->y+1);
            }
            alpha_strip(out,under,v,fields,y,stop);
            merge_portrait(out,under,span,v[0]==3);
        }
        destroy(result);
        pack_bytes(result,buffer);
    }
    destroy_fn(BYTE_ARRAY)(buffer);
    HeapFree(GetProcessHeap(),0,memory);
}
#undef PART_COUNT
#undef PART_ROWS
