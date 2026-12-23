"""Regression suite for this round. Reads pre-existing shots, never starts the engine."""
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent))
import baseline as b
import assemble as a
import inventory as inv
import checkpoints as c
import routes

prior=b.reuse('test_integration','8eadf8dc391746ab196db33cce518066d57d5cbc151c1e5f061a7997833242e3')
assert prior.assemble is a and prior.b is b
GuardTests=prior.GuardTests


class SweepTests(unittest.TestCase):
    def test_split_work_directory(self):
        a.check_output_directory(b.WORK/'r01/project/motion/events/iris.bin')
        for path in (b.HERE/'r01/project', b.T/'release', b.WORK/'../qa', b.ARCHIVE):
            with self.assertRaises(AssertionError):
                a.check_output_directory(path)

    def test_phase_guard_cannot_be_removed_by_an_updated_hash(self):
        script=b.files['surface.gd']
        edited=script.replace(b'age > .420',b'age > .402')
        self.assertNotEqual(script,edited)
        contract=b.files['contract.gd'].replace(b.sha(script).encode(),b.sha(edited).encode())
        with self.assertRaises(AssertionError):
            a.verify(b.files | {'contract.gd':contract,'surface.gd':edited},{})
        with self.assertRaises(AssertionError):
            a.verify(b.files | {'../events.gd':b.service},{})

    def test_signal_and_breath_routes(self):
        for slot in (194,206,207):
            self.assertEqual(b.modes[slot],'static')
            self.assertFalse(b.uses_by_slot[slot])
        for slot in (190,193,490,652,662,674,729,735,859,984):
            self.assertEqual(b.modes[slot],'breath')
            self.assertTrue(inv.USES[slot])
        self.assertEqual(set(inv.G)&inv.EXTRA,{998,1000})
        self.assertEqual(Counter(b.modes.values()),{'static':155,'breath':89,'motion':189})
        self.assertEqual(Counter(x['mode'] for x in b.story.values()),{'breath':144,'motion':367})

    def test_donor_and_soft_isolation(self):
        for program,marker in [('paired',b'return result;'),('soft_lids',b'return mix(source,result,fill.a*soft);')]:
            original=b.files[program+'.gdshader']
            head,body,tail=a.scope.source_box(program,original.decode())
            self.assertIn(marker.decode(),body)
            first=next(r['slot'] for r in b.grows if program in r['programs'])
            local='if(iris_slot==%d && i==0){result*=1.;}\n'%first
            new=(head+body.replace(marker.decode(),local+marker.decode(),1)+tail).encode()
            self.assertEqual(a.scope.signatures(program,original,new,a.old.SLOTS).keys(),{first})
            self.assertIn('if(shut>.0001)',tail)
            with self.assertRaises(AssertionError):
                a.scope.signatures(program,original,new.replace(b'if(shut>.0001)',b'if(shut>=.0)'),a.old.SLOTS)

    def test_alias_slots(self):
        offsets=Counter(c['iris_patch']['offset'] for c in b.cards.values() if 'iris_patch' in c)
        owners=[b.cards[inv.G[s]['card']]['iris_patch'] for s in range(18,22)]
        self.assertEqual(len({v['digest'] for v in owners}),1)
        self.assertEqual(len({v['offset'] for v in owners}),1)
        self.assertEqual(offsets[owners[0]['offset']],4)

    def test_reference_crosscheck(self):
        path=c.QA/'baseline.tsv'
        self.assertEqual(c.digest(path),'3042a1664ba5953f6d95ff697c73fef1c3cfcd545471e2c5b941c3b945be36aa')
        metadata=c.PREV.checked(c.QA/'baseline.json','0735e0062d984bb3ca964a381ce4e51431a6989b710467fe3b42a5567d5b50dc')
        self.assertEqual(metadata['pack'],b.PIN)
        self.assertEqual(metadata['table'],c.digest(path))
        table=inv.tsv(path)
        self.assertEqual(len(table),556)
        for kind in ('gallery','story'):
            expected=c.PREV.RECORDS[kind]
            wanted={c.equiv(kind, key) for key in expected}
            independently,_=c.base_shots(kind,wanted)
            self.assertEqual(len(independently),189 if kind=='gallery' else 197)
            seen=set()
            for r in table:
                if r['kind']!=kind:
                    continue
                key=r['picture'] if kind=='gallery' else r['uid']
                self.assertNotIn(key,seen)
                seen.add(key)
                entry=expected[key]
                self.assertEqual((entry['slot'],entry['card'],entry['eyes']),(int(r['slot']),r['card'],int(r['eyes'])))
                samples=independently[c.equiv(kind,key)]
                picked=[v for v in samples if v[1:4]==(r['job'],r['key'],r['tag'])]
                self.assertEqual(len(picked),1)
                frame=picked[0][-1]
                self.assertEqual((frame['source'],c.PROGRAM(frame)),(r['source'],r['shader']))
                folder=Path(r['folder'])
                self.assertEqual(c.digest(folder.parent/'complete.json'),r['receipt'])
                self.assertEqual(c.digest(folder/'result.json'),r['result'])
                self.assertEqual(b.load(folder.parent/'run.json')['pack'],r['pack'])
            self.assertEqual(expected.keys(),seen)

    def test_first_crop_pair(self):
        rows,stats,_=c.count('story','r01',False)
        self.assertEqual(stats['changed_entries'],19)
        self.assertFalse(rows['69480']['changed'])
        self.assertEqual(rows['59345']['changed_eyes'],[2])
        self.assertNotEqual(inv.config(59345),inv.config(69480))

    def test_distinct_cards_and_materials_on_unchanged_registration(self):
        meta,delta=a.read('r10')
        matrix=routes.lookup('r10',delta)
        two=Counter(s for s,_,_ in matrix)
        self.assertEqual({s for s,n in two.items() if n==2},{176,615,738})
        self.assertEqual(routes.route(615,59345),'source')
        self.assertEqual(routes.route(615,69480),'card')
        self.assertEqual(routes.route(490,25996),'story')
        self.assertEqual(routes.route(672,38569),'dual')
        self.assertEqual(routes.route(195,9285),'same')
        self.assertEqual(routes.route(967,None),'gallery')
        both=routes.check_tiles('r10',meta,delta)
        self.assertEqual({k['slot'] for k in both.values()},{487,489,738,892})
        self.assertEqual(len(both),5)
        self.assertTrue(all(k['shared_identical']==0 for k in both.values()))

    def test_code_delta_is_not_visual_evidence(self):
        for kind,key in [('gallery',inv.G[935]['picture_id']),('story','74223')]:
            first=c.count(kind,'r08',False)[0][key]
            next_=c.count(kind,'r09',False)[0][key]
            self.assertTrue(first['scope'] and next_['scope'])
            self.assertFalse(first['changed'])
            self.assertTrue(next_['changed_eyes'])

    def test_every_scoped_view_exposes_some_change_or_preserved_crop(self):
        for kind in ('gallery','story'):
            entries,stats,_=c.count(kind,'r10',True)
            self.assertEqual({k for k,r in entries.items() if r['scope'] and not r.get('changed')},
                             {'69480'} if kind=='story' else set())
            self.assertEqual(stats['code_or_atlas'],stats['sampled_entries'])
            for record in entries.values():
                if 'job' in record:
                    self.assertTrue(record['same_boxes'])
                    self.assertEqual(bool(record['changed']),bool(record['changed_eyes']))


if __name__=='__main__':
    unittest.main()
