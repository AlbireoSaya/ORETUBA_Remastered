/* Feed existing resource integrity checks to the Windows system provider.
 * No private data or keys, no alternative algorithms. On error, the engine
 * recomputes the same SHA-256 using its ordinary HashingContext. */
#include <bcrypt.h>
static BCRYPT_ALG_HANDLE sha_provider;
static GDExtensionVariantFromTypeConstructorFunc pack_string;
static void checksum_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,GDExtensionVariantPtr result,
        GDExtensionCallError *error) {
    (void)user; (void)instance;
    error->error=GDEXTENSION_CALL_OK;
    if (!sha_provider || !pack_string || n!=1 || get_type(args[0])!=BYTE_ARRAY) return;
    void *packet=byte_ptr((void*)args[0]);
    int64_t size=0;
    byte_size(packet,NULL,&size,0);
    if(size<1 || size>128*1024*1024) return;
    const uint8_t *data=bytes_read(packet,0);
    if(!data) return;
    UCHAR output[32];
    BCRYPT_HASH_HANDLE handle=NULL;
    if(!BCRYPT_SUCCESS(BCryptCreateHash(sha_provider,&handle,NULL,0,NULL,0,0))) return;
    int valid_hash=BCRYPT_SUCCESS(BCryptHashData(handle,(PUCHAR)data,(ULONG)size,0)) &&
        BCRYPT_SUCCESS(BCryptFinishHash(handle,output,sizeof output,0));
    BCryptDestroyHash(handle);
    if (!valid_hash) return;
    const char alphabet[]="0123456789abcdef";
    char text[65];
    for (int i=0;i<32;i++){
        text[i*2]=alphabet[output[i]>>4];
        text[i*2+1]=alphabet[output[i]&15];
    }
    text[64]=0;
    uintptr_t encoded=0;
    new_string(&encoded,text);
    destroy(result);
    pack_string(result,&encoded);
    destroy_fn(STRING)(&encoded);
}
