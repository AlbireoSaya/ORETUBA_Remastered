import copy
import json
from pathlib import Path
import tempfile
import unittest
from native_contracts import SHA,WORKSPACE,EXE,build_document,get_contract,validate_document,checked_pe
from semantic_slices import ROOTS,FL_PATH,slice_procedure,validate_slice,reachable,successors
from xvseg import Seg

class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=build_document()
        cls.slice=slice_procedure(SHA,0x2A150)

    def test_original_exe_and_registration(self):
        self.assertTrue(validate_document(self.doc))
        self.assertEqual(self.doc['registration_count'],798)
        self.assertEqual(self.doc['unique_handler_count'],789)
        self.assertEqual(self.doc['contracts']['5']['entry']['va'],0x4181B0)

    def test_wrongbuild(self):
        for value in ('ota','otv','0'*64):
            with self.assertRaises(ValueError):get_contract(value,5,0)
            with self.assertRaises(ValueError):slice_procedure(value,0x2A150)

    def test_all_selectors_widths_and_default(self):
        expected=[0xD74,0xE2D,0xD77,0xD75,0xE2F,0xE31,0xE33,0xEE4,0xEE5,0xEE6,0xEE7,0xEE8,0xEF0,0xE36]
        for i,o in enumerate(expected):
            s=get_contract(SHA,5,i)['selected_contract']
            self.assertEqual(s['return_field']['offset'],o)
            self.assertEqual(s['return_field']['width_bits'],16 if i in (3,6) else 8)
        for i in (14,0xFFFFFFFF):self.assertEqual(get_contract(SHA,5,i)['selected_contract']['return_value'],0)
        for i in (-1,0x100000000,True):
            with self.assertRaises(ValueError):get_contract(SHA,5,i)

    def test_missing_native_branch_and_corrupt_byte(self):
        for mutation in ('branch','byte','selector'):
            d=copy.deepcopy(self.doc)
            if mutation=='branch':d['contracts']['251']['cfg']['edges'].pop()
            elif mutation=='byte':d['contracts']['23']['cfg']['instructions'][0]['bytes']='90'
            else:del d['contracts']['5']['selectors']['13']
            with self.assertRaises(ValueError):validate_document(d)

    def test_native_not_first_ret(self):
        pcs={i['va'] for i in self.doc['contracts']['5']['cfg']['instructions']}
        self.assertIn(0x418271,pcs)
        self.assertIn(0x418268,pcs)
        pcs={i['va'] for i in self.doc['contracts']['253']['cfg']['instructions']}
        self.assertIn(0x427118,pcs) # Null subobject dereference is retained, not no-op.
        pcs={i['va'] for i in self.doc['contracts']['668']['callee_cfg']['instructions']}
        self.assertTrue({0x453863,0x45389B,0x4538B6,0x4538CF}<=pcs)

    def test_all_real_procedure_closures(self):
        # Cross-check graph completeness using a separate instruction worklist.
        seg=Seg(FL_PATH)
        for V in ROOTS:
            doc=slice_procedure(SHA,V);byv={p['V']:p for p in doc['procedures']}
            self.assertIn(V,byv)
            for proc in doc['procedures']:
                expected=set();queue=[proc['V']]
                while queue:
                    p=queue.pop()
                    if p in expected:continue
                    expected.add(p);op,ops,end=seg.by_pos[p]
                    targets,callees,bad=seg.targets_of(op,ops,p);self.assertFalse(bad)
                    if op not in (0,1,2):
                        queue.extend(targets)
                        if op not in (6,7) and end<seg.ss:queue.append(end)
                    for callee in callees:self.assertIn(callee,byv)
                self.assertEqual(expected,{i['offset'] for i in proc['instructions']})
                for i in proc['instructions']:
                    raw=seg.sob.d[i['fileoffset']:i['fileoffset']+len(bytes.fromhex(i['bytes']))]
                    self.assertEqual(raw.hex(),i['bytes'])

    def test_missing_callee_or_vm_byte_or_branch(self):
        for what in ('callee','byte','branch'):
            d=copy.deepcopy(self.slice)
            if what=='callee':d['procedures'].pop(0)
            elif what=='byte':d['procedures'][0]['instructions'][0]['bytes']='ffffffff'
            else:d['procedures'][-1]['instructions'][0]['successors']=[]
            with self.assertRaises(ValueError):validate_slice(d)

    def test_jump_has_no_false_fallthrough_but_halting_target_is_kept(self):
        seg=Seg(FL_PATH)
        self.assertEqual(successors(seg,0x2A300),[0x2A3B0])
        self.assertIn(0x2A308,reachable(seg,0x2A150)) # reached from JZ 2A2F4
        with self.assertRaises(ValueError):reachable(seg,0x2A151)
        old=seg.m4[0x2A304]
        try:
            seg.m4[0x2A304]=0x2A3B1
            with self.assertRaises(ValueError):reachable(seg,0x2A150)
        finally:seg.m4[0x2A304]=old

    def test_bad_exe_and_library_bytes(self):
        with tempfile.TemporaryDirectory(dir=WORKSPACE/'子代理工作区/ISSUE-20261010-06/module-b1') as temp:
            pe=Path(temp)/'changed.exe';data=bytearray(EXE.read_bytes());data[0x19290]^=1;pe.write_bytes(data)
            with self.assertRaises(ValueError):checked_pe(pe)
            sob=Path(temp)/'changed.sob';data=bytearray(Path(FL_PATH).read_bytes());data[-1]^=1;sob.write_bytes(data)
            with self.assertRaises(ValueError):slice_procedure(SHA,0x2A150,sob)

    def test_selector_provenance_and_pure_library_root(self):
        self.assertTrue(validate_slice(json.loads(json.dumps(self.slice))))
        p=next(p for p in self.slice['procedures'] if p['V']==0x2A150)
        h5=next(x for x in p['natives'] if x['handler_index']==5)
        self.assertEqual(h5['selector']['candidate_values'],[1])
        self.assertEqual(h5['selector']['status'],'static-proven')
        r=slice_procedure(SHA,0x1C43C)
        p=next(p for p in r['procedures'] if p['V']==0x1C43C)
        self.assertFalse(p['natives']);self.assertEqual(len(p['calls']),4)

if __name__=='__main__':unittest.main(verbosity=2)
