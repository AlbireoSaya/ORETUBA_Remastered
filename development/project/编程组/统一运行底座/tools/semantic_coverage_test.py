"""Bounded tests of data reading, domain boundaries and generated relations."""
import collections,gzip,io,json,pathlib,sys,unittest
sys.dont_write_bytecode=True
from semantic_coverage_data import parse_at,assigned_data,dictionary_assignments,LiteralError
import semantic_coverage as c

class DataBoundaries(unittest.TestCase):
    def test_nested_generated_data(self):
        x,end=parse_at('%[a:0x10,b=>[true,false,void,null],c:("ab" + "cd")]',0)
        self.assertEqual(x,{'a':16,'b':[True,False,None,None],'c':'abcd'})
        self.assertEqual(end,51)
    def test_escape_is_data_only(self):
        self.assertEqual(parse_at(r'"\x3042\u3044"',0)[0],'あい')
    def test_unknown_expression_rejected(self):
        for text in ('factory()','global.foo','%[x:foo()]','("a"+foo())','[1,]','%[x:1,x:2]'):
            with self.subTest(text=text),self.assertRaises(LiteralError):parse_at(text,0)
    def test_existing_push_format(self):
        self.assertEqual(assigned_data('global.T=[];\nglobal.T.push(%[opcode:73]);','T'),[{'opcode':73}])
        self.assertEqual(dictionary_assignments('T["x"]=%[id:"x",hex:("ab"+"cd")];','T'),{'x':{'id':'x','hex':'abcd'}})
    def test_empty_is_not_unknown_dynamic(self):
        row=c.item_fact({'kind':'empty','tag':0,'selector':-1,'value':0})
        self.assertEqual(row['value_resolution'],'encoded_empty')
        self.assertNotIn('value',row)
    def test_wire_selector_is_separate(self):
        x=c.item_fact({'kind':'integer','tag':2,'selector':-1,'value':4294967295})
        self.assertEqual(x['value_resolution'],'literal');self.assertEqual(x['wire_selector'],-1)
        self.assertNotIn('native_selector',x)
    def test_expression_text_not_emitted(self):
        x=c.item_fact({'kind':'expression','data_hex':'abcdef','data_size':3})
        self.assertEqual(x['value_resolution'],'runtime_state_required');self.assertNotIn('data_hex',x)
    def test_locked_drift_is_hard_failure(self):
        b=object.__new__(c.Frozen);p=c.H2/'test-existing.json';b.lock={c.normalized(p.resolve()):{'sha256':'0'*64}};b.external_inputs={}
        with self.assertRaises(c.InputDrift):b.observe(p,b'changed')
    def test_parser_depth_limit(self):
        with self.assertRaises(LiteralError):parse_at('['*100+'0'+']'*100,0)
    def test_signed_hex_spelling_and_bits(self):
        for token,value,bits in [('-0x10000000',-268435456,'0xF0000000'),('-0x1000000',-16777216,'0xFF000000'),('-0x80000000',-2147483648,'0x80000000')]:
            self.assertEqual(c.numeric_disassembly_tokens(token),[token]);r=c.numeric_disassembly_fact(token)
            self.assertEqual((r['value'],r['i32_view'],r['u32_hex']),(value,value,bits))
    def test_signed_decimal_and_quoted_refusal(self):
        self.assertEqual(c.numeric_disassembly_tokens('-17, +0x2A, 0x20, 18'),['-17','+0x2A','0x20','18'])
        self.assertEqual(c.numeric_disassembly_tokens('"123 -0x10000000"'),[])
        self.assertEqual(c.numeric_disassembly_tokens("'0x10'"),[])
    def test_unknown_call_args_are_not_one_dynamic_item(self):
        w=object.__new__(c.UsageWriter);w.stream=io.StringIO();w.raw_stream=io.BytesIO();w.groups={};w.records=0;w.dynamic=0
        w.add({'source':'ot','domain':'native_vector','scene':'fixture','semantic_key':'ot:native_vector:0','family':'control.source_call','parameters':[],'offset':0,'site_id':'fixture0','dynamic_value_items':None,'product_scope':{'status':'OT_full_product_source_corpus'}})
        g=w.finish()[0]
        self.assertIsNone(g['dynamic_value_sites']);self.assertEqual(g['unresolved_call_argument_sites'],1);self.assertEqual(g['dynamic_value_sites_known'],0)

def verify_generated(path):
    """Independent stream counts, IDs and no direct story/byte payload fields."""
    path=pathlib.Path(path);report=[]
    manifest=c.read_json(path/'manifest.json')
    if manifest['baseline']['sha256']!=c.BASELINE_SHA:raise AssertionError('baseline')
    for source in manifest['sources']:
        name=source['source'];groups=c.read_json(path/(name+'-groups.json'));expected={x['semantic_key']:x['usage_count'] for x in groups};actual=collections.Counter();ids=set();dynamic=collections.Counter()
        with gzip.open(path/(name+'-usage.jsonl.gz'),'rt',encoding='utf-8') as stream:
            for line in stream:
                row=json.loads(line);key=row['semantic_key'];actual[key]+=1
                if row['site_id'] in ids:raise AssertionError('duplicate site '+row['site_id'])
                ids.add(row['site_id']);dynamic[key]+=int((row.get('dynamic_value_items',0) or 0)>0)
                if name=='ot' and (row.get('dynamic_value_items') is not None or not row.get('unresolved_call_arguments') or row.get('call_argument_count') is not None):raise AssertionError('OT unresolved call count masquerades as known dynamic count')
                if any(k in row for k in ('text','raw_hex','source_bytes_hex','data_hex')):raise AssertionError('story/byte payload emitted')
        if dict(actual)!=expected:raise AssertionError(name+' aggregate mismatch')
        for g in groups:
            if name=='ot':
                if g['dynamic_value_sites'] is not None or g['unresolved_call_argument_sites']!=g['usage_count'] or g['dynamic_value_sites_known']!=0:raise AssertionError('OT unknown aggregation')
            elif g['dynamic_value_sites']!=dynamic[g['semantic_key']]:raise AssertionError(name+' dynamic aggregation')
        report.append({'source':name,'sites':len(ids),'groups':len(groups),'aggregate_and_unique_id_checks':True})
    return {'schema':'s2901-data-selfcheck/1','result':'pass','sources':report,'scope':'data consistency, not original semantic conformance or product completion'}

if __name__=='__main__':
    if len(sys.argv)>1 and sys.argv[1]=='--generated':
        print(json.dumps(verify_generated(sys.argv[2]),ensure_ascii=False));raise SystemExit(0)
    unittest.main()
