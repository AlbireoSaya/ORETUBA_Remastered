"""Synthetic and deliberately corrupted fixtures. These never represent engine measurements."""
import unittest

import baseline
import burst
import frame_spans as fs
import eye_margin

COLUMNS = sorted(fs.REQUIRED)


def fixture():
    rows = []
    item = dict(id="asu20",previous_layer="101",first_post_us=9300,additional_posts=3,rows=rows)
    for i,edge in enumerate(("pick_down","pick_up","leave_down","leave_up")):
        item[edge+"_send_us"] = 50*i+1
        item[edge+"_return_us"] = 50*i+4
    def record(phase,us,post,clock=-1.):
        displayed = post>=3
        attached = post>=1
        row = dict(us=us,phase=phase,post_count=post,selection=item["id"],title_id="asu20",requested="asu20",
                   ticket=2 if not attached else -1,shown="asu20" if displayed else "",paused=False,
                   unfocused=False,layer="202" if attached else "",step=post,priming=post>=2,
                   primed=displayed,visible=displayed,visible_id="asu20" if displayed else "",
                   previous_alive=post==0,previous_visible=False,art=True,pressed=False,menu=True,
                   settings=False,base=not displayed,busy=False,decoded=int(attached),worker=not attached,
                   held=0,pending=0,callback_us=1,clock=clock)
        rows.append([row[k] for k in COLUMNS])
    record("process",170,0)
    record("hidden",180,0)
    for i,(pre,post,clock) in enumerate([(200,300,-1),(420,620,0),(900,9000,0),(9200,9300,0),
                                          (9600,9900,.7),(10100,10400,1.10),(10600,12200,1.16)]):
        if i:
            record("process",pre-50,i,clock)
        record("pre",pre,i,clock)
        record("post",post,i,clock)
    return item


def change(item,at,field,value):
    row = baseline.unique(r for r in item["rows"] if r[COLUMNS.index("us")]==at)
    row[COLUMNS.index(field)] = value


class TestLedger(unittest.TestCase):
    def test_timing(self):
        record = fs.one(fixture(), COLUMNS)
        self.assertEqual(record["offscreen"]["pre_to_post_us"],8100)
        self.assertEqual(record["visible"]["pre_to_post_us"],100)
        self.assertEqual(record["expected_first_delayed_shader"]["pre_to_post_us"],1600)
        self.assertEqual(record["menu_unpressed_posts_before_publish"],3)
        self.assertEqual(record["before_publish"]["total_us"],9120)
        self.assertEqual(sum(record["before_publish"]["by_phase_us"].values()),9120)
        self.assertEqual(record["before_publish"]["by_phase_us"]["unpaired"],0)
        self.assertTrue(record["before_publish"]["longest_portions"]["pre_to_post"]["us"]==8100)
        self.assertFalse(record["actual_probe_during_load"])

    def test_rejections(self):
        for loss in [(620,"previous_visible",True),(620,"base",False),(9000,"post_count",7),
                     (9000,"visible",True),(900,"primed",True),(9200,"visible",False),
                     (9300,"layer","101"),(9900,"visible_id","miy01"),(9900,"settings",True),
                     (12200,"previous_alive",True),(12200,"worker",True),(12200,"held",2),
                     (12200,"pending",1),(10400,"us",19800),(620,"busy",True)]:
            with self.subTest(corruption=loss):
                r = fixture()
                change(r,*loss)
                with self.assertRaises(ValueError):
                    fs.one(r,COLUMNS)

    def test_late_windows(self):
        self.assertFalse(fs.late_condition("kob28a",.75))
        self.assertFalse(fs.late_condition("kob28a",.94))
        self.assertTrue(fs.late_condition("kob28a",1.02))
        self.assertFalse(fs.late_condition("asu20",1.1))
        self.assertTrue(fs.late_condition("asu20",1.12))

    def test_scripted_late_duplicate_identity(self):
        run = burst.Trace()
        run.initialise(False)
        run.select("asu21")
        run.frame()
        run.frame()
        run.worker.run()
        token,key = run.worker.decoded.origin
        run.worker.decoded.origin = (token-1,key)
        with self.assertRaisesRegex(ValueError,"stale image upload"):
            run.frame()

    def test_unsigned_visibility(self):
        records = baseline.verified_ui(baseline.V,baseline.UI_SUMMARY,baseline.UI_INPUTS)[1]
        change_signal = next(e for e in records["domain-empty"]["events"]
                             if e[1:4]==["progress_signal","cleared",True])
        change_signal[4]="tl2_bg1"
        with self.assertRaisesRegex(ValueError,"permission and visibility"):
            baseline.retired(records["domain-empty"])

    def test_margin_not_hardcoded(self):
        alpha = eye_margin.alphas()
        p = eye_margin.mapped(True)
        m = eye_margin.align(p)
        before = eye_margin.envelope(p,m,alpha)[0]
        # Perturb coordinates only. The original menu data stays immutable.
        after = eye_margin.envelope(p+[0,20],m,alpha)[0]
        field = "visible_ink_and_garden_clearance"
        self.assertGreater(before[field]["garden"]["gap"],0)
        self.assertLess(after[field]["garden"]["gap"],0)


if __name__ == "__main__":
    unittest.main()
