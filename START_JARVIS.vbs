' JARVIS OMEGA v2 - Smart Launcher
' Runs health check -> Opens standalone dashboard -> Keeps console available

Dim WshShell, fso, projectDir
Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
projectDir = fso.GetParentFolderName(WScript.ScriptFullName)

' Show startup notification
WshShell.Popup "JARVIS OMEGA v2" & vbCrLf & vbCrLf & _
    "Starting system..." & vbCrLf & _
    "1. Running health checks" & vbCrLf & _
    "2. Opening trading dashboard" & vbCrLf & _
    "3. Starting console monitor", _
    3, "JARVIS OMEGA", 64

' Step 1: Quick health check (silent)
Dim healthOK
healthOK = WshShell.Run("python -c ""import sys;sys.path.insert(0,'" & Replace(projectDir, "\", "\\") & "');from utils.config_loader import config;print('OK')""", 0, True)

If healthOK <> 0 Then
    WshShell.Popup "System health check failed!" & vbCrLf & vbCrLf & _
        "Check Python installation and project config." & vbCrLf & _
        "Opening console for details...", _
        5, "JARVIS - Warning", 48
End If

' Step 2: Launch standalone dashboard (no browser needed)
Dim launcherPath
launcherPath = projectDir & "\launcher.pyw"

If fso.FileExists(launcherPath) Then
    WshShell.Run "pythonw """ & launcherPath & """", 0, False
Else
    ' Fallback: open in browser
    Dim dashPath
    dashPath = projectDir & "\dashboard\index.html"
    If fso.FileExists(dashPath) Then
        WshShell.Run dashPath, 1, False
    End If
End If

' Step 3: Open console (minimized, for health monitoring)
WScript.Sleep 2000
WshShell.Run "cmd /k cd /d """ & projectDir & """ && echo JARVIS Console Ready && echo Type: python main_new.py --mode paper && echo.", 7, False

Set WshShell = Nothing
Set fso = Nothing
