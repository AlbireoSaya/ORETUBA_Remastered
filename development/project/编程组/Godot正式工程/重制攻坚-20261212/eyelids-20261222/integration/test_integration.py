"""Local regression and rejection cases. No files or runtime instances created."""
from collections import Counter
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble
import baseline as b
import scope
import tiles


class GuardTests(unittest.TestCase):
    def test_boolean_gate(self):
        self.assertIs(scope.truth('iris_slot==7', 7), True)
        self.assertIs(scope.truth('(iris_slot==8||iris_slot==9)&&i==2', 7), False)
        self.assertIsNone(scope.truth('(iris_slot==7||iris_slot==9)&&i==2', 7))
        self.assertIsNone(scope.truth('iris_slot==8||i==2', 7))

    def test_slot_scope_fails_closed(self):
        old = b.files['basic.gdshader']
        anchor = b'return mix(source,result,pigment.a*uncover);'
        self.assertEqual(old.count(anchor), 1)
        safe = old.replace(anchor, b'if(iris_slot==797 && i==0) { uncover*=.91; }\n    ' + anchor)
        exposed = old.replace(anchor, b'if(iris_slot==797 || i==0) { uncover*=.91; }\n    ' + anchor)
        slots = {0, 653, 797}
        self.assertEqual(scope.signatures('basic', old, safe, slots).keys(), {797})
        self.assertEqual(scope.signatures('basic', old, exposed, slots).keys(), slots)
        with self.assertRaises(AssertionError):
            scope.signatures('basic', old, safe.replace(b'void vertex()', b'void vertex( )'), slots)

    def test_no_expansion_to_other_route(self):
        proof = {'basic': {'998': 'story'}}
        delta = assemble.changed(proof, {})
        self.assertEqual(delta['gallery'], [])
        self.assertEqual(len(delta['story']), 1)
        self.assertEqual(delta['story'][0]['eyes'], 4)
        self.assertFalse(assemble.changed(proof, proof)['slots'])
        self.assertEqual(assemble.changed({}, proof)['uses'], delta['uses'])

    def test_same_slot_multiple_story_cards(self):
        delta = assemble.changed({'basic': {'615': 'effect'}}, {})
        self.assertEqual(delta['uses'], [59345, 69480])
        self.assertEqual(len(delta['story_cards']), 2)
        key = next(s['card'] for s in delta['story'] if s['use_id'] == 69480)
        partial = assemble.changed({'atlas': {key: 'patch'}}, {})
        self.assertEqual(partial['uses'], [69480])
        self.assertEqual(partial['gallery'], [])

    def test_rgba_merge_rejects_intersection(self):
        old = b'aaaa' + b'bbbb'
        a = b'cccc' + b'bbbb'
        d = b'aaaa' + b'dddd'
        body, touched = tiles.merge_pixel_edits(old, [('A', a), ('D', d)])
        self.assertEqual(body, b'ccccdddd')
        self.assertEqual(touched, [0, 4])
        self.assertEqual(tiles.merge_pixel_edits(old, [('A', a), ('B', a)])[0], a)
        with self.assertRaises(AssertionError):
            tiles.merge_pixel_edits(old, [('A', a), ('B', b'zzzabbbb')])

    def test_atlas_integrity(self):
        desc = b.cards['cg:cg_kob02a']['iris_patch']
        buf = b.files['iris.bin']
        expected = b.atlas_slice(buf, desc)
        self.assertEqual(len(expected), desc['bytes'])
        with self.assertRaises(AssertionError):
            b.atlas_slice(buf, desc | {'offset': desc['offset'] + 4})
        with self.assertRaises(AssertionError):
            b.atlas_slice(buf, desc | {'bytes': desc['bytes'] - 4})
        with self.assertRaises(AssertionError):
            b.atlas_slice(buf, desc | {'digest': '0' * 64})

    def test_body_and_contract_unchanged(self):
        for name in ('surface.gd', 'contract.gd', 'links.json', 'index.json', 'lids.json'):
            changed = b.files | {name: b.files[name] + b'\n'}
            with self.assertRaises(AssertionError):
                assemble.verify(changed, {})

    def test_original_panel_identity(self):
        slots = Counter(c['iris_patch']['offset'] for c in b.cards.values() if c.get('iris_patch'))
        self.assertEqual((sum(slots.values()), len(slots)), (194, 184))
        self.assertEqual(sum(n > 1 for n in slots.values()), 7)


if __name__ == '__main__':
    unittest.main()
