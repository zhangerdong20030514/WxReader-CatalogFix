"""Offline schedule/Windows tests. No real scheduled tasks are registered by these tests."""
from datetime import datetime, timedelta
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

from helper.ReadingPlan import Plan, Progress, Journal, clean_book, book_key, HISTORIES
from helper.WindowsPlan import triggers
from helper.DesktopPlan import save_plan


class TimerPlanTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.j = Journal(self.root / "history.json")
        self.at = datetime(2026, 12, 14, 20)
        self.today = self.at.date()
        self.p = Plan(enabled=True, book=HISTORIES, since=self.today.isoformat())

    def put(self, offset, minutes):
        self.j.data["days"][(self.today + timedelta(days=offset)).isoformat()] = {"seconds": minutes*60}
        self.j.dirty = True

    def test_safe_defaults(self):
        p = Plan()
        self.assertFalse(p.startup or p.enabled)
        self.assertEqual((p.speed, p.step, p.at), (1, 1, "20:00"))
        self.assertEqual(p.week_minutes(), 340)
        self.assertEqual(sum(p.slot(i)[1] for i in range(6)), 330)
        self.assertEqual(p.slot(6)[1], 10)
        self.assertFalse(p.due(self.at, self.j))

    def test_catchup_example(self):
        for i, m in enumerate([55, 55, 0]):
            self.put(i, m)
        for index, expected in [(3, 75), (4, 75), (5, 70), (6, 10)]:
            self.assertEqual(self.p.target(self.today+timedelta(days=index), self.j), expected)
            self.put(index, expected)
        self.assertEqual(self.j.weekly(self.today+timedelta(days=6)), 340*60)
        self.assertEqual(self.j.weekly(self.today+timedelta(days=7)), 0)

    def test_no_early_starts_or_duplicate_runs(self):
        self.assertFalse(self.p.due(self.at-timedelta(seconds=1), self.j))
        self.assertTrue(self.p.due(self.at, self.j))
        self.assertTrue(self.p.due(self.at+timedelta(hours=1), self.j))
        self.p.catch_up = False
        self.assertTrue(self.p.due(self.at+timedelta(seconds=59), self.j))
        self.assertFalse(self.p.due(self.at+timedelta(seconds=60), self.j))
        self.put(0, 55)
        self.assertFalse(self.p.due(self.at, self.j))

    def test_full_missed_week_is_capped(self):
        self.assertEqual(self.p.target(self.today+timedelta(days=5),self.j),90)
        self.p.catch_up=False
        self.assertEqual(self.p.target(self.today+timedelta(days=5),self.j),55)
        self.p.since=(self.today+timedelta(days=5)).isoformat()
        self.p.catch_up=True
        self.assertEqual(self.p.target(self.today+timedelta(days=5),self.j),55)

    def test_user_stop_survives_restart(self):
        self.j.event(self.at, "exit", "stopped")
        self.j.save()
        journal = Journal(self.j.path)
        self.assertFalse(self.p.due(self.at,journal))
        self.assertTrue(self.p.due(self.at+timedelta(days=1),journal))
        journal.event(self.at,"resume","")
        self.assertTrue(self.p.due(self.at,journal))
        self.assertIn("今天",self.p.next_time(self.at-timedelta(minutes=5),journal))

    def test_weekly_trigger_masks_and_custom(self):
        self.assertEqual(triggers(self.p), [{"time":"20:00","days":127}])
        self.p.mode=2
        self.p.days=[[False,"20:00",1] for _ in range(7)]
        with self.assertRaises(ValueError):
            self.p.validate()
        self.p.days[0]=[True,"08:01",5]
        self.p.days[2]=[True,"08:01",15]
        self.p.days[6]=[True,"23:00",45]
        self.p.validate()
        self.assertEqual(triggers(self.p),[{"time":"08:01","days":10},{"time":"23:00","days":1}])
        self.assertEqual(self.p.week_minutes(),65)
        self.assertFalse(self.p.due(self.at+timedelta(days=1),self.j))
        self.assertTrue(self.p.due(self.at,self.j))

    def test_reader_urls(self):
        for other in ("https://weread.qq.com.evil/web/reader/abc","http://weread.qq.com/web/reader/abc",
                      "https://weread.qq.com/web/reader/../../login","https://weread.qq.com/","file:///c:/sample"):
            self.assertFalse(clean_book(other))
        self.assertEqual(clean_book(HISTORIES+"?x=1#p"),HISTORIES)
        self.assertEqual(book_key(HISTORIES+"k34abcd"),book_key(HISTORIES))

    def test_scheduler_failure_rolls_back(self):
        pfile=self.root/"timer.json"
        save_plan(pfile,Plan(),self.p)
        self.assertEqual(Plan.load(pfile),self.p)
        with patch("helper.DesktopPlan.configure",side_effect=OSError("failed")):
            with self.assertRaises(OSError):
                save_plan(pfile,self.p,Plan(enabled=True,startup=True,book=HISTORIES))
        self.assertEqual(Plan.load(pfile),self.p)

    def test_consecutive_samples_only(self):
        p=Progress()
        def sample(i,pos,good=True,page="one",delta=0):
            return p.sample(self.at+timedelta(seconds=i+delta),i,page,pos,good)
        self.assertEqual(sample(0,0),0)
        self.assertEqual(sample(1,3),1)
        self.assertEqual(sample(2,3),0)
        self.assertEqual(sample(3,4,False),0)
        self.assertEqual(sample(4,5),0)
        self.assertEqual(sample(5,6,True,"two"),0)
        self.assertEqual(sample(123,7),0)
        self.assertEqual(sample(124,8),1)
        self.assertEqual(sample(125,9,True,delta=60),0)

    def test_pagination_does_not_count_the_jump_to_the_top(self):
        progress = Progress()
        def measure(t, y):
            return progress.sample(self.at + timedelta(seconds=t), t, "same-url", y, True)
        self.assertEqual(measure(0, 1400), 0)
        self.assertEqual(measure(1, 1412), 1)
        self.assertEqual(measure(2, 0), 0)
        self.assertEqual(measure(3, 0), 0)
        self.assertEqual(measure(4, 12), 1)

    def test_submillisecond_shortfall_stays_due_until_exact_goal(self):
        self.p.mode, self.p.minutes = 1, 1
        self.j.data["days"][self.today.isoformat()] = {"seconds":59.9994}
        self.assertTrue(self.p.due(self.at, self.j))
        self.j.add(self.today, 60 - self.j.seconds(self.today))
        self.assertEqual(self.j.seconds(self.today),60)
        self.assertEqual(self.j.weekly(self.today) // 60,1)
        self.assertFalse(self.p.due(self.at, self.j))

    def test_bad_times_and_limits(self):
        for bad in (dict(at="25:00"),dict(minutes=-1),dict(days=[]),dict(mode=4),dict(enabled=True),
                    dict(startup=True),dict(step=11),dict(speed=0),dict(at="13:70")):
            with self.assertRaises(ValueError):
                Plan(**bad).validate()

if __name__ == "__main__":
    unittest.main()
