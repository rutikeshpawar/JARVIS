' JARVIS OMEGA v2 Launcher
Set WshShell = CreateObject("WScript.Shell")
WshShell.Popup "JARVIS OMEGA v2 starting...", 2, "JARVIS", 64
batPath = Replace(WScript.ScriptFullName, "START_JARVIS.vbs", "START_JARVIS.bat")
WshShell.Run "cmd /c """ & batPath & """", 1, False
