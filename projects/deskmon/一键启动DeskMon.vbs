Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
url = "http://127.0.0.1:8777/"
gui = "C:\Users\SKDD.I5-14600KF-SKDD\Desktop\workbuddy workspace\deskmon\deskmon_gui.py"
pyw = "C:\Users\SKDD.I5-14600KF-SKDD\.workbuddy-ai\binaries\python\versions\3.13.12\pythonw.exe"
startVbs = "C:\Users\SKDD.I5-14600KF-SKDD\AppData\Local\DeskMon\start_deskmon.vbs"

alive = False
Set http = CreateObject("MSXML2.ServerXMLHTTP.6.0")
On Error Resume Next
http.setOption 2, 13056
http.open "GET", "http://127.0.0.1:8777/health", False
http.setTimeouts 1500, 1500, 1500, 1500
http.send
If Err.Number = 0 Then
  If http.status = 200 Then alive = True
End If
On Error Goto 0

If Not alive Then
  If fso.FileExists(startVbs) Then
    sh.Run """" & startVbs & """", 0, False
    WScript.Sleep 3500
  End If
End If

sh.Run """" & pyw & """ """ & gui & """", 0, False
sh.Run """" & url & """", 1, False
