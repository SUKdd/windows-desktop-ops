@echo off
chcp 65001 >nul
schtasks /Delete /TN DeskMonShotOnly /F
schtasks /Create /TN DeskMonShotOnly /TR "C:\Users\SKDD\DeskMon\_laptop_shot_only.bat" /SC ONCE /ST 23:59 /IT /F
schtasks /Run /TN DeskMonShotOnly
echo TASK_CMDS_DONE
