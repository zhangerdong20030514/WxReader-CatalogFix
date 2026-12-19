"""One user-scoped interactive Windows task per portable program, no saved password."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def task_name(exe):
    label = os.path.normcase(str(Path(exe).resolve())) + "|" + os.environ.get("USERNAME", "")
    return "WxReader-CatalogFix-" + hashlib.sha256(label.encode("utf8")).hexdigest()[:16]


def triggers(plan):
    grouped = {}
    for i in range(7):
        at, minutes = plan.slot(i)
        if minutes:
            grouped[at] = grouped.get(at, 0) | 1 << ((i + 1) % 7)
    return [{"time": key, "days": value} for key, value in sorted(grouped.items())]


# Only the fixed program below is interpreted. Paths and trigger data arrive via stdin.
_COMMAND = r"""
$ErrorActionPreference = 'Stop'
try {
    $inputData = [Console]::In.ReadToEnd() | ConvertFrom-Json
    $svc = New-Object -ComObject Schedule.Service
    $svc.Connect()
    $root = $svc.GetFolder('\')
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $name = $inputData.name
    $old = $null
    try { $old = $root.GetTask($name) } catch {
        if ($_.Exception.HResult -ne -2147024894 -and $_.Exception.InnerException.HResult -ne -2147024894) { throw }
    }
    if ($old) {
        $def = $old.Definition
        if ($def.RegistrationInfo.Source -ne 'WxReader.CatalogFix' -or
            $def.Actions.Count -ne 1 -or $def.Actions.Item(1).Path -ne $inputData.exe -or
            $def.Actions.Item(1).Arguments -ne $inputData.args) { throw 'Task name is already in use.' }
    }
    if (!$inputData.install) {
        if ($old) { $root.DeleteTask($name,0) }
        'REMOVED'
        exit 0
    }
    $d = $svc.NewTask(0)
    $d.RegistrationInfo.Author = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $d.RegistrationInfo.Source = 'WxReader.CatalogFix'
    $d.RegistrationInfo.Description = 'WxReader CatalogFix - scheduled reading, user session only'
    $d.Principal.UserId = $sid
    $d.Principal.LogonType = 3
    $d.Principal.RunLevel = 0
    $d.Settings.Enabled = $true
    $d.Settings.AllowDemandStart = $true
    $d.Settings.MultipleInstances = 2
    $d.Settings.StartWhenAvailable = [bool]$inputData.late
    $d.Settings.DisallowStartIfOnBatteries = $false
    $d.Settings.StopIfGoingOnBatteries = $false
    $d.Settings.WakeToRun = $false
    $d.Settings.ExecutionTimeLimit = 'PT0S'
    foreach ($item in $inputData.triggers) {
        $t = $d.Triggers.Create(3)
        $t.StartBoundary = (Get-Date).AddDays(-7).ToString('yyyy-MM-dd') + 'T' + $item.time + ':00'
        $t.WeeksInterval = 1
        $t.DaysOfWeek = [int]$item.days
        $t.Enabled = $true
    }
    $a = $d.Actions.Create(0)
    $a.Path = $inputData.exe
    $a.WorkingDirectory = [IO.Path]::GetDirectoryName($inputData.exe)
    $a.Arguments = $inputData.args
    $null = $root.RegisterTaskDefinition($name,$d,6,$sid,$null,3,$null)
    $saved = $root.GetTask($name)
    if (!$saved.Enabled -or $saved.Definition.Triggers.Count -ne $inputData.triggers.Count -or
        $saved.Definition.Actions.Item(1).Path -ne $inputData.exe) { throw 'Task verification failed.' }
    'INSTALLED'
} catch {
    [Console]::Error.WriteLine(('0x{0:X8}' -f $_.Exception.HResult))
    exit 1
}
"""


def configure(executable, plan, arguments=None):
    exe = Path(executable).resolve()
    arguments = arguments or ["--scheduled"]
    config = dict(exe=str(exe), name=task_name(exe), install=plan.enabled and plan.startup,
                  late=plan.catch_up, triggers=triggers(plan), args=subprocess.list2cmdline(arguments))
    if config["install"] and (not config["triggers"] or not exe.is_file() or arguments[-1] != "--scheduled"):
        raise ValueError("无法确认定时启动的程序位置。")
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    try:
        call = subprocess.run([str(shell), "-NoLogo", "-NoProfile", "-NonInteractive",
                               "-Command", _COMMAND], input=json.dumps(config).encode("ascii"),
                              capture_output=True, timeout=20, creationflags=subprocess.CREATE_NO_WINDOW)
    except subprocess.TimeoutExpired as error:
        raise OSError("Windows任务计划程序响应超时，请重试") from error
    expected = b"INSTALLED" if config["install"] else b"REMOVED"
    if call.returncode or expected not in call.stdout:
        detail = call.stderr.decode("ascii", "ignore").strip()[-48:]
        raise OSError("无法更新Windows计划任务。请检查任务计划程序服务及当前用户权限。 " + detail)
    return config["name"]
