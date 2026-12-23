"""Read-only regression checks for mouth-extra-r01, including known bad inputs."""
import json
import math
import unittest
from unittest.mock import Mock, patch

import calibrate as cal


def distance(m, u, v):
    """Conservative separation between a pixel center and the rotated support."""
    x, y, w, h = m["rect"]
    dx, dy = u+.5-x-w/2, v+.5-y-h/2
    c, s = math.cos(m["tilt"]), math.sin(m["tilt"])
    return max(abs(dx*c+dy*s)-w/2, abs(dy*c-dx*s)-h/2)


class CheckMouth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle, cls.summary = cal.calculate()
        cls.mouth = json.loads(cls.bundle["overrides.json"])
        cls.rows = [json.loads(line) for line in cls.bundle["decisions.jsonl"].splitlines()]

    def test_rebuild_matches_files(self):
        for name, content in self.bundle.items():
            self.assertEqual((cal.HERE / name).read_bytes(), content, name)
        obj = [json.loads(line) for line in self.bundle["overrides.jsonl"].splitlines()]
        self.assertEqual({r["id"]: r["mouth"] for r in obj}, self.mouth)
        self.assertEqual(len(obj), 75)
        self.assertEqual(len(set(r["id"] for r in self.rows)), 79)

    def test_holds_and_preserved_paint(self):
        self.assertEqual({r["id"] for r in self.rows if not r["mouth"]},
                         {"portrait:"+k for k in ("asu09", "hiy08", "kur04", "ten03")})
        for r in self.rows:
            if r["decision"] == "hold":
                self.assertNotIn(r["id"], self.mouth)
                continue
            m = r["mouth"]
            self.assertEqual(r["evidence"]["alpha_min"], 255)
            self.assertTrue(m.get("preserve") or m["opening"] >= .49)
            self.assertTrue(m.get("preserve") or r["method"] == "contour")
            if r["method"] == "contour" and r["evidence"]["contour"]["bright_below"]:
                self.assertTrue(m["preserve"])

    def test_contours_enclosed(self):
        # Both extrema are on the measured lip. The projected box is convex.
        for r in self.rows:
            if r.get("method") != "contour":
                continue
            contour = r["evidence"]["contour"]
            x, y = contour["origin"]
            for i, (a, b) in enumerate(zip(contour["upper"], contour["lower"], strict=True)):
                self.assertLessEqual(a, b)
                for j in (a, b):
                    self.assertLessEqual(distance(r["mouth"], x+i, y+j), -.50, r["id"])

    def test_cigarette_separation(self):
        # Project all four corners independently of calibrate.region's AABB formula.
        for k, values in cal.table("cigarettes.tsv", 3).items():
            m = self.mouth["portrait:"+k]
            self.assertTrue(m["preserve"])
            x, _, w, h = m["rect"]
            c, s = math.cos(m["tilt"]), math.sin(m["tilt"])
            edge = min(x+w/2+i*c-j*s for i in (-w/2, w/2) for j in (-h/2, h/2))
            self.assertGreaterEqual(edge - int(values[0]), 2, k)

    def test_fixed_landmarks(self):
        # Points on the beard, bangs, tongue tip, jaw and collar.
        checks = {
            "mar01 mar01b": [(446,328),(477,344),(411,384)],
            "mar01a": [(479,344),(407,386)],
            "mar01c mar01d": [(447,330),(412,383)],
            "dab01": [(343,381),(392,380),(366,399)],
            "dab01a": [(343,381),(393,381),(365,406)],
            "dai01": [(384,425),(446,406)],
            "dai01a": [(388,434),(450,416)],
            "dai01b": [(389,430),(445,402),(430,484)],
            "kyo01b": [(313,313),(309,333),(344,304)],
            "kab01g kab02g": [(381,396),(387,426)],
            "sak01c sak02c": [(212,379),(237,400)],
            "sak01i": [(459,429),(451,328)],
            "sak02i": [(465,429),(457,328)],
            "ten01e": [(424,388),(432,320)],
            "ten01g": [(423,390),(359,371),(482,372)],
        }
        for names, points in checks.items():
            for k in names.split():
                m = self.mouth["portrait:"+k]
                self.assertTrue(m["preserve"])
                for u, v in points:
                    self.assertGreater(distance(m, u, v), 2, (k, u, v))

    def test_aligned_pairs_move_their_own_rect(self):
        for a, b, dx, dy in (
            ("sak01i", "sak02i", 6, 0), ("ai_03n", "ai_04n", -100, 0),
            ("ai_04c", "ai_06c", 14, 0), ("eri02m", "eri03m", -12, 0),
            ("har01f", "har02f", 0, 8), ("kin02l", "kin03l", 20, 0),
        ):
            p, q = (self.mouth["portrait:"+k]["rect"] for k in (a, b))
            self.assertAlmostEqual(q[0]-p[0], dx, delta=.2)
            self.assertAlmostEqual(q[1]-p[1], dy, delta=.2)

    def test_reject_duplicate_missing_and_changed_consumer(self):
        records = [{"id": r["id"], "facial": {"mouth": r["mouth"]}} for r in self.rows]
        index = Mock()
        for broken in (records + [records[0]], records[1:]):
            index.read_bytes.return_value = json.dumps(broken).encode()
            with self.assertRaises(ValueError):
                cal.check_index(index, self.bundle)
        # A consumer discarding preserve or jaw must not pass.
        target = next(r for r in records if r["id"] == "portrait:mar01")
        target["facial"]["mouth"] = dict(target["facial"]["mouth"])
        target["facial"]["mouth"].pop("preserve")
        index.read_bytes.return_value = json.dumps(records).encode()
        with self.assertRaisesRegex(ValueError, "consumer mismatch"):
            cal.check_index(index, self.bundle)

    def test_reject_an_unguarded_reference(self):
        original = cal.table
        def bad_table(name, width):
            result = original(name, width)
            if name == "cigarettes.tsv":
                result.pop("chi01a")
            return result
        with patch.object(cal, "table", side_effect=bad_table):
            with self.assertRaisesRegex(ValueError, "unreviewed cigarette"):
                cal.calculate()


if __name__ == "__main__":
    unittest.main(verbosity=2)
