import ast
import json
from pathlib import Path
import struct
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import source_ir as ir
import source_ir_operand_classification as opclass


def sob(words, maps=None, tail=b"", magic=b"SOB0"):
    maps=maps or [{} for _ in range(6)]
    tables=b"".join(struct.pack("<I",len(m))+b"".join(struct.pack("<II",k,v) for k,v in sorted(m.items())) for m in maps)
    code=struct.pack(f"<{len(words)}I",*words)
    return magic+struct.pack("<I",len(tables))+tables+struct.pack("<II",len(code),len(code)+len(tail))+code+tail


def module(words,maps=None,name="func_lib.sob",tail=b""):
    m=ir.parse_container(sob(words,maps,tail),name);ir.decode(m);return m


def classify(words,maps,name="scene.sob",role="scene"):
    m=module(words,maps,name=name)
    ir.link({name:m},{'vector':[]})
    ir.basic_blocks({name:m})
    return opclass.classify_module(name,m['items'],(),role)


class SourceIRTests(unittest.TestCase):
    def test_all_47_spec_widths(self):
        self.assertEqual(len(ir.WIDTHS),47)
        self.assertIsNone(ir.WIDTHS[7])
        self.assertEqual(ir.WIDTHS[5],4)

    def test_widths_match_existing_engine_evidence(self):
        path=Path(ir.__file__).resolve().parent.parent/'逆向引擎/xops.py'
        tree=ast.parse(path.read_text(encoding='utf-8'))
        table=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='VM_WORDS' for t in n.targets))
        self.assertEqual({i:w for i,w in enumerate(ir.WIDTHS) if w is not None},table)

    def test_truncated_fixed_instruction(self):
        with self.assertRaises(ir.InvalidSource):module([5,1])

    def test_unknown_opcode_fails(self):
        with self.assertRaises(ir.InvalidSource):module([47])

    def test_missing_sentinel(self):
        maps=[{} for _ in range(6)];maps[4][8]=0
        with self.assertRaises(ir.InvalidSource):module([7,0,16],maps)

    def test_valid_jump_table_preserves_sentinel(self):
        maps=[{} for _ in range(6)];maps[4][8]=16
        m=module([7,0,0x18000010,0xFFFFFFFF,1],maps,name='scene.sob')
        ir.link({m['name']:m},{'vector':[]})
        self.assertEqual(m['items'][0]['control_targets'][0]['codeoffset'],16)
        self.assertEqual(m['items'][0]['raw_operands'],[0,0x18000010,0xFFFFFFFF])

    def test_bad_jump_table_target(self):
        maps=[{} for _ in range(6)];maps[4][8]=4
        m=module([7,0,0x18000004,0xFFFFFFFF,1],maps)
        with self.assertRaises(ir.InvalidSource):ir.link({m['name']:m},{'vector':[]})

    def test_null_jump_slot_unresolved_not_offset_zero(self):
        maps=[{} for _ in range(6)];maps[4][12]=20
        m=module([7,0,0,0x18000014,0xFFFFFFFF,1],maps,name='scene.sob')
        ir.link({m['name']:m},{'vector':[]})
        item=m['items'][0]
        self.assertEqual(item['operands'][1]['class_status'],'unresolved_null_table_entry')
        self.assertEqual(len(item['unresolved_control_slots']),1)
        self.assertEqual([x['codeoffset'] for x in item['control_targets']],[20])

    def test_unmapped_nonzero_jump_slot_strict_failure(self):
        with self.assertRaises(ir.InvalidSource):module([7,0,20,0xFFFFFFFF,1])

    def test_mapped_outside_data_key(self):
        maps=[{} for _ in range(6)];maps[4][12]=0
        with self.assertRaises(ir.InvalidSource):module([1],maps)

    def test_truncated_table_header(self):
        with self.assertRaises(ir.InvalidSource):ir.parse_container(b"SOB0"+struct.pack("<I",24)+b"\0"*20)

    def test_duplicate_map_site(self):
        table=struct.pack("<I",2)+struct.pack("<IIII",4,1,4,2)+b"\0"*20
        data=b"SOB0"+struct.pack("<I",len(table))+table+struct.pack("<II",8,8)+struct.pack("<II",8,0)
        with self.assertRaises(ir.InvalidSource):ir.parse_container(data)

    def test_wrong_call_map(self):
        maps=[{} for _ in range(6)];maps[0][4]=0
        with self.assertRaises(ir.InvalidSource):module([4,0],maps)

    def test_native_preserved_and_unresolved(self):
        maps=[{} for _ in range(6)];maps[1][4]=0;maps[4][12]=8
        m=module([5,0x12340000,0,0x18000008,1],maps,name='scene.sob')
        registry={'vector':[{'handler_va':0x4221D0,'call_va':0x422382}], 'evidence_level':'fixture_static'}
        ir.link({m['name']:m},registry)
        call=m['items'][0]['call']
        self.assertEqual(call['native_index'],0)
        self.assertEqual(call['argument_status'],'unresolved')
        self.assertEqual(call['handler_va'],0x4221D0)
        self.assertEqual(m['items'][0]['raw_operands'],[0x12340000,0,0x18000008])

    def test_native_beyond_vector_fails(self):
        maps=[{} for _ in range(6)];maps[1][4]=7;maps[4][12]=8
        m=module([5,0,0,0,1],maps,name='scene.sob')
        with self.assertRaises(ir.InvalidSource):ir.link({m['name']:m},{'vector':[]})

    def test_bad_target_alignment(self):
        maps=[{} for _ in range(6)];maps[4][4]=4
        m=module([4,0,1],maps)
        with self.assertRaises(ir.InvalidSource):ir.link({m['name']:m},{'vector':[]})

    def test_bad_target_bounds(self):
        maps=[{} for _ in range(6)];maps[4][4]=12
        m=module([4,0,1],maps)
        with self.assertRaises(ir.InvalidSource):ir.link({m['name']:m},{'vector':[]})

    def test_SOB1_not_container(self):
        with self.assertRaises(ir.NonContainer):ir.parse_container(b"SOB1"+b"\0"*24)

    def test_table5_rejected(self):
        maps=[{} for _ in range(6)];maps[5][4]=0
        with self.assertRaises(ir.InvalidSource):module([8,0],maps)

    def test_disk_word_not_relocation_value(self):
        maps=[{} for _ in range(6)];maps[4][4]=8
        m=module([4,0x18000008,1],maps)
        ir.link({m['name']:m},{'vector':[]})
        self.assertEqual(m['items'][0]['raw_operands'],[0x18000008])
        self.assertEqual(m['items'][0]['call']['target']['codeoffset'],8)

    def test_string_unaligned_relocation_retained(self):
        maps=[{} for _ in range(6)];maps[4][5]=0
        m=module([1],maps,tail=b'\0'*5)
        self.assertEqual(m['maps'][4][5],0)

    def test_unreachable_and_call_args_preserved(self):
        maps=[{} for _ in range(6)];maps[4][4]=12
        m=module([4,0,1,1,8,123,1],maps)
        ir.link({m['name']:m},{'vector':[]})
        self.assertEqual(m['items'][0]['call']['argument_status'],'unresolved')
        self.assertEqual(m['starts'][16]['reachability_bucket'],'static_unreachable')

    def test_deterministic_decode(self):
        a=module([8,123,1]);b=module([8,123,1])
        self.assertEqual(json.dumps(a['items'],sort_keys=True),json.dumps(b['items'],sort_keys=True))

    def test_operand_classifier_folds_patched_jz_and_prunes_fallthrough(self):
        # [1F][0][dest=16] writes 0 into the JZ condition word at 16; JZ then
        # always jumps to 36, so the fallthrough operand at 32 is not executed.
        maps=[{} for _ in range(6)];maps[4]={8:16,20:36}
        r=classify([0x1F,0,0,0x1E,0,0,0x1F,0,0,0],maps)
        self.assertEqual(len(r['operands']),1)
        row=r['operands'][0]
        self.assertEqual(row['classification'],'statically_unreachable')
        self.assertEqual(row['resolution'],'resolved_static')
        self.assertEqual(row['ir_reachability'],'static_reachable')
        self.assertEqual(r['folded_jz_count'],1)

    def test_operand_classifier_resolves_module_buffer_pointer(self):
        # [1F][table4=20][dest=16] copies a module-buffer pointer into the
        # unresolved source word at 16; the offset is known (20).
        maps=[{} for _ in range(6)];maps[4]={4:20,8:16,20:24}
        r=classify([0x1F,0,0,0x20,0,0,0],maps)
        self.assertEqual(len(r['operands']),1)
        row=r['operands'][0]
        self.assertEqual(row['classification'],'resolved_module_buffer_pointer')
        self.assertEqual(row['resolution'],'resolved_static')
        self.assertEqual(row['pointer_space'],'module_buffer')
        self.assertEqual(row['buffer_offset'],20)
        self.assertEqual(row['value_kind'],'module_buffer_offset')

    def test_operand_classifier_keeps_stack_read_dynamic(self):
        # [23][8][dest=16] writes *(sp-8) to the unresolved source word at 16.
        maps=[{} for _ in range(6)];maps[4]={8:16,20:24}
        r=classify([0x23,8,0,0x20,0,0,0],maps)
        self.assertEqual(len(r['operands']),1)
        row=r['operands'][0]
        self.assertEqual(row['classification'],'dynamic_local_store')
        self.assertEqual(row['resolution'],'remaining_dynamic')
        self.assertEqual(row['store']['root']['kind'],'stack_read')
        self.assertIsNone(row['value'])

    def test_no_outputs_outside_workspace(self):
        with self.assertRaises(ir.InvalidSource):ir.workspace_path(r'D:\outside.json')


if __name__=='__main__':unittest.main()
