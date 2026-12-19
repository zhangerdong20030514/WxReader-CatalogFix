"""Validate user schedule formats and rollback with isolated files and mock services."""
from pathlib import Path
import plistlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"app"))
from helper import DesktopPlan as desktop, WindowsPlan
from helper.ReadingPlan import HISTORIES, Plan


class StartupTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.plan = Plan(enabled=True, startup=True, book=HISTORIES, mode=2)
        self.plan.days = [[False,"20:00",55] for _ in range(7)]
        for i in [0,3,6]:
            self.plan.days[i] = [True,"08:35" if i!=6 else "22:17",30]
        self.plan.validate()
        self.cmd = ["/Applications/WxReader Test.app/Contents/MacOS/WxReader", "--scheduled"]

    def test_weekday_conversion_and_escaping(self):
        mac = plistlib.loads(desktop.mac_definition(self.cmd,self.plan))
        self.assertEqual(mac["ProgramArguments"],["/usr/bin/open","-g","-n",
                         "/Applications/WxReader Test.app","--args","--scheduled"])
        self.assertEqual([x["Weekday"] for x in mac["StartCalendarInterval"]],[1,4,0])
        self.assertFalse(mac["KeepAlive"])
        args = ['/home/user/带空 格/"name"/%test/$app', "--scheduled"]
        linux = desktop.linux_definitions(args,self.plan)
        timer = linux[desktop.UNIT+'.timer'].decode()
        self.assertEqual(timer.count("OnCalendar="),3)
        self.assertIn("OnCalendar=Thu *-*-* 08:35:00",timer)
        self.assertIn("OnCalendar=Sun *-*-* 22:17:00",timer)
        self.assertIn("Persistent=yes",timer)
        service = linux[desktop.UNIT+'.service'].decode()
        self.assertIn('%%test/$$app" "--scheduled"',service)
        self.assertIn(r'\"name\"',service)
        self.assertEqual(WindowsPlan.triggers(self.plan),[dict(time="08:35",days=18),dict(time="22:17",days=1)])
        with self.assertRaises(ValueError):
            desktop.systemd_quote('/bin/reader\nExecStart=/bin/sh')

    def test_mac_install_change_and_remove(self):
        with patch.object(desktop.sys,"platform","darwin"),patch.object(desktop.os,"getuid",return_value=501,create=True), \
                patch.object(Path,"home",return_value=self.root), patch.object(desktop,"_run",return_value=True) as run:
            desktop.configure(self.cmd,self.plan)
            file=self.root/"Library/LaunchAgents"/(desktop.LABEL+".plist")
            self.assertTrue(file.is_file())
            self.assertIn("bootstrap",run.call_args.args)
            self.plan.days[0][1]="21:03"
            desktop.configure(self.cmd,self.plan)
            self.assertEqual(plistlib.loads(file.read_bytes())["StartCalendarInterval"][0]["Hour"],21)
            desktop.configure(self.cmd, Plan())
            self.assertIn("bootout",run.call_args.args)
            self.assertFalse(file.exists())

    def test_linux_install_change_and_remove(self):
        with patch.object(desktop.sys,"platform","linux"),patch.dict(desktop.os.environ,{"XDG_CONFIG_HOME":str(self.root)}), \
                patch.object(desktop,"_run",return_value=True) as run:
            desktop.configure(self.cmd,self.plan)
            file=self.root/"systemd/user"/(desktop.UNIT+".timer")
            self.assertIn("Persistent=yes",file.read_text(encoding="utf8"))
            self.plan.catch_up=False
            desktop.configure(self.cmd,self.plan)
            self.assertIn("Persistent=no",file.read_text(encoding="utf8"))
            desktop.configure(self.cmd,Plan())
            self.assertFalse(file.exists() or file.with_suffix(".service").exists())
            self.assertTrue(all(c.args[1]=="--user" for c in run.call_args_list))

    def test_rollback_and_unrelated_jobs(self):
        path=self.root/"job.timer"
        managed=(desktop.MARKER+"\nold\n").encode()
        path.write_bytes(managed)
        calls=[]
        def start():
            calls.append("start")
            if len(calls)==1:
                raise OSError("rejected")
        with self.assertRaises(OSError):
            desktop._apply({path:b"new"},True,lambda:None,lambda:None,start)
        self.assertEqual(path.read_bytes(),managed)
        self.assertEqual(len(calls),2)
        path.write_bytes(b"unrelated")
        with self.assertRaises(ValueError):
            desktop._apply({path:b"new"},False,lambda:None,lambda:None,start)
        self.assertEqual(path.read_bytes(),b"unrelated")


if __name__=="__main__":
    unittest.main()
