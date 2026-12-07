"""Windows Task Scheduler bridge for reminders that survive app closure."""
from __future__ import annotations
import subprocess, sys
from pathlib import Path
from datetime import datetime

def schedule(task_id: int, title: str, due_at: str | None, recurrence: str, data_dir: Path) -> None:
    if sys.platform != "win32": return
    name = f"Arcana-Reminder-{task_id}"
    try:
        subprocess.run(["schtasks.exe","/Delete","/TN",name,"/F"],capture_output=True,timeout=8)
        if not due_at: return
        when = datetime.fromisoformat(due_at.replace("Z","+00:00"))
        if when.tzinfo: when=when.astimezone().replace(tzinfo=None)
        if when <= datetime.now(): return
        folder=data_dir/"reminders"
        folder.mkdir(parents=True,exist_ok=True)
        toast=folder/f"toast-{task_id}.ps1"
        register=folder/f"register-{task_id}.ps1"
        safe=title.replace("'","''").replace("&","and").replace("<","").replace(">","")[:180]
        toast.write_text(
            "Add-Type -AssemblyName System.Runtime.WindowsRuntime\n"
            "$null=[Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime]\n"
            "$xml=[Windows.Data.Xml.Dom.XmlDocument,Windows.Data.Xml.Dom.XmlDocument,ContentType=WindowsRuntime]::new()\n"
            f"$xml.LoadXml('<toast><visual><binding template=\"ToastGeneric\"><text>Arcana reminder</text><text>{safe}</text></binding></visual></toast>')\n"
            "$toast=[Windows.UI.Notifications.ToastNotification]::new($xml)\n"
            "$n=[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('Arcana')\n$n.Show($toast)\n",encoding="utf-8")
        action=f'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "{toast}"'
        days=["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"][when.weekday()]
        trigger = f"$trigger=New-ScheduledTaskTrigger -Once -At ([datetime]'{when:%Y-%m-%d %H:%M:%S}')"
        if recurrence=="Daily": trigger=f"$trigger=New-ScheduledTaskTrigger -Daily -At ([datetime]'{when:%Y-%m-%d %H:%M:%S}')"
        if recurrence=="Weekly": trigger=f"$trigger=New-ScheduledTaskTrigger -Weekly -DaysOfWeek {days} -At ([datetime]'{when:%Y-%m-%d %H:%M:%S}')"
        register.write_text(
            f"$action=New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File \"{toast}\"'\n"
            + trigger + "\n"
            + f"Register-ScheduledTask -TaskName '{name}' -Action $action -Trigger $trigger -Description 'Arcana reminder' -Force | Out-Null\n",
            encoding="utf-8")
        subprocess.run(["powershell.exe","-NoProfile","-ExecutionPolicy","Bypass","-File",str(register)],capture_output=True,timeout=15)
    except Exception as exc:
        print(f"Could not schedule Arcana reminder: {exc}",file=sys.stderr)

def remove(task_id: int) -> None:
    if sys.platform == "win32":
        subprocess.run(["schtasks.exe","/Delete","/TN",f"Arcana-Reminder-{task_id}","/F"],capture_output=True,timeout=8)
