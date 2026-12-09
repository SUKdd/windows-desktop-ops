@echo off
chcp 65001 >nul
schtasks /Delete /TN DeskMonLaunchGUI /F
schtasks /Create /TN DeskMonLaunchGUI /TR "C:\Users\SKDD\DeskMon\_laptop_launch_gui.bat" /SC ONCE /ST 23:59 /IT /F
schtasks /Run /TN DeskMonLaunchGUI
echo LAUNCH_TASK_DONE
