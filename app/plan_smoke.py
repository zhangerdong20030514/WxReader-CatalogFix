"""Exercise the packaged editor and check native schedule formats without changing OS jobs."""
from datetime import datetime
import json
import os
from pathlib import Path
import plistlib
from types import SimpleNamespace
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from qt_compat import QApplication, QWidget, QTime
from conf.Config import Config
from helper.DesktopPlan import launch_command, linux_definitions, mac_definition, save_plan, UNIT
from helper.ReadingPlan import Plan, Journal, HISTORIES
from helper.WindowsPlan import triggers
from ui.view.TimerDialog import TimerDialog


def check():
    app = QApplication.instance() or QApplication([])
    with TemporaryDirectory(prefix="wxreader-plan-") as tmp:
        root = Path(tmp)
        Config.StoragePath = tmp
        plan = Plan()
        log = Journal(root/"history.json")
        parent = QWidget()
        controller = SimpleNamespace(win=parent, plan=plan, journal=log, saved_plan=None, active=False,
                                     book=lambda: "", error="", stop_today=lambda: None)
        editor = TimerDialog(controller)
        assert not editor.enable.isChecked() and not editor.boot.isChecked() and not editor.pick.isEnabled()
        assert editor.collect().book == HISTORIES and editor.collect().week_minutes() == 340
        editor.enable.setChecked(True)
        editor.mode.setCurrentIndex(1)
        editor.minutes.setValue(17)
        assert editor.collect().week_minutes() == 119
        editor.mode.setCurrentIndex(2)
        for i,(enabled, at, duration, _) in enumerate(editor.days):
            enabled.setChecked(i in (0,2,6))
            at.setTime(QTime(9 if i < 6 else 18, 15))
            duration.setValue(10+i)
        custom = editor.collect()
        assert custom.week_minutes() == 38 and not custom.startup
        save_plan(root/"plan.json", plan, custom)
        assert Plan.load(root/"plan.json").days == custom.days
        assert custom.due(datetime(2026,12,14,9,15),log) and not custom.due(datetime(2026,12,15,9,15),log)
        assert triggers(custom) == [{"time":"09:15","days":10},{"time":"18:15","days":1}]
        command = launch_command()
        assert command[-1] == "--scheduled" and Path(command[0]).is_file()
        output = dict(ok=True, default_off=True, current_book_disabled_on_shelf=True,
                      preset_minutes=340, fixed_minutes=119, custom_minutes=38, days=[1,3,7],
                      registered=False, format="Windows Task Scheduler masks")
        if sys.platform=="darwin":
            raw=mac_definition(command,custom)
            plist=root/"wxreader.plist"
            plist.write_bytes(raw)
            subprocess.run(["/usr/bin/plutil","-lint",str(plist)],check=True)
            data=plistlib.loads(raw)
            argv=data["ProgramArguments"]
            if argv[0]=="/usr/bin/open":
                assert argv[1:3]==["-g","-n"] and Path(argv[3]).is_dir() and argv[-2:]==["--args","--scheduled"]
            else:
                assert argv==command
            assert [item["Weekday"] for item in data["StartCalendarInterval"]]==[1,3,0]
            output["format"]="launchd / plutil -lint"
        elif sys.platform.startswith("linux"):
            files=linux_definitions(command,custom)
            for name,data in files.items():
                (root/name).write_bytes(data)
            assert b"OnCalendar=Sun *-*-* 18:15:00" in files[UNIT+".timer"]
            assert b"--scheduled" in files[UNIT+".service"]
            output["format"]="systemd user timer"
            if shutil.which("systemd-analyze"):
                subprocess.run(["systemd-analyze","verify",str(root/(UNIT+".service")),str(root/(UNIT+".timer"))],
                               check=True,timeout=25)
                output["verified_by"]="systemd-analyze verify"
        editor.close()
        parent.close()
        text=json.dumps(output)
        if os.environ.get("WXREADER_SMOKE_REPORT"):
            Path(os.environ["WXREADER_SMOKE_REPORT"]).write_text(text+"\n",encoding="utf8")
        if sys.stdout:
            print(text)
        return 0
