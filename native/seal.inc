/* Read-only registration of an already validated JSON tree.
 * Godot's make_read_only is shallow. Freeze each child before the parent.
 * Use only public variant/collection functions. Never inspect class layouts.
 * The caller owns the graph exclusively until this traversal has returned. */
#define TREE_ARRAY GDEXTENSION_VARIANT_TYPE_ARRAY
#define TREE_MAP GDEXTENSION_VARIANT_TYPE_DICTIONARY
static GDExtensionInterfaceVariantIterInit tree_begin;
static GDExtensionInterfaceVariantIterNext tree_next;
static GDExtensionInterfaceArrayOperatorIndexConst tree_at;
static GDExtensionInterfaceDictionaryOperatorIndexConst tree_value;
static GDExtensionVariantGetInternalPtrFunc tree_array, tree_map, tree_bool_value;
static GDExtensionPtrBuiltInMethod tree_count, seal_map, seal_array, map_sealed, array_sealed;
static GDExtensionVariantFromTypeConstructorFunc tree_boolean;

static int tree_setup(void) {
    tree_array=get_inside(TREE_ARRAY);
    tree_map=get_inside(TREE_MAP);
    tree_bool_value=get_inside(GDEXTENSION_VARIANT_TYPE_BOOL);
    uintptr_t key=0;
    new_name(&key,"size",0);
    tree_count=get_method(TREE_ARRAY,&key,3173160232LL);
    destroy_fn(NAME)(&key);
    new_name(&key,"make_read_only",0);
    seal_map=get_method(TREE_MAP,&key,3218959716LL);
    seal_array=get_method(TREE_ARRAY,&key,3218959716LL);
    destroy_fn(NAME)(&key);
    new_name(&key,"is_read_only",0);
    map_sealed=get_method(TREE_MAP,&key,3918633141LL);
    array_sealed=get_method(TREE_ARRAY,&key,3918633141LL);
    destroy_fn(NAME)(&key);
    return tree_boolean && tree_bool_value && tree_map && tree_array && tree_count &&
           seal_map && seal_array && map_sealed && array_sealed;
}
static int seal_node(GDExtensionConstVariantPtr node,int level,int *budget,int skip_done) {
    if(!node || --*budget < 0 || level>96)return 0;
    GDExtensionVariantType type=get_type(node);
    if(type!=TREE_ARRAY && type!=TREE_MAP)return 1;
    int array=type==TREE_ARRAY;
    void *container=(array?tree_array:tree_map)((void *)node);
    if(!container)return 0;
    if(skip_done) {
        GDExtensionBool frozen=0;
        (array?array_sealed:map_sealed)(container,NULL,&frozen,0);
        if(frozen)return 1;
    }
    if(array) {
        int64_t count=0;
        tree_count(container,NULL,&count,0);
        if(count<0 || count>*budget)return 0;
        for(int64_t i=0;i<count;i++) {
            if(!seal_node(tree_at(container,i),level+1,budget,skip_done))return 0;
        }
        seal_array(container,NULL,NULL,0);
    } else {
        /* init constructs the iterator for empty dictionaries too. Leave
         * the key and the collection untouched until the iterator is gone. */
        uintptr_t key[8];
        GDExtensionBool valid=0;
        int more=tree_begin(node,key,&valid);
        while(valid && more) {
            if(!seal_node(tree_value(container,key),level+1,budget,skip_done)){
                destroy(key);
                return 0;
            }
            more=tree_next(node,key,&valid);
        }
        destroy(key);
        if(!valid)return 0;
        seal_map(container,NULL,NULL,0);
    }
    return 1;
}
static void seal_call(void *user,GDExtensionClassInstancePtr instance,
        const GDExtensionConstVariantPtr *args,GDExtensionInt n,
        GDExtensionVariantPtr result,GDExtensionCallError *error) {
    (void)user;(void)instance;
    error->error=GDEXTENSION_CALL_OK;
    GDExtensionBool passed=0;
    int budget=8000000;
    if(n==1 || n==2) {
        GDExtensionVariantType type=get_type(args[0]);
        if((type==TREE_ARRAY || type==TREE_MAP) && (n==1 || get_type(args[1])==GDEXTENSION_VARIANT_TYPE_BOOL)) {
            int skip=n==2 && *(GDExtensionBool*)tree_bool_value((void *)args[1]);
            passed=(GDExtensionBool)seal_node(args[0],0,&budget,skip);
        }
    }
    destroy(result);
    tree_boolean(result,&passed);
}
#undef TREE_ARRAY
#undef TREE_MAP
