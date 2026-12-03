Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "C:\Users\abhishek\.gemini\antigravity\scratch\job-profile"
WshShell.Run "pythonw server.py --no-open", 0, False
