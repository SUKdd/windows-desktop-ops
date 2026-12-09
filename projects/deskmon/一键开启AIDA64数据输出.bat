@echo off
chcp 936 >nul
title 开启 AIDA64 数据输出（只需做一次）
echo ============================================================
echo   让 AIDA64 把传感器数据写出来，笔记本就能看到台式机的温度
echo.
echo   会做的事：
echo     1. 关闭 AIDA64  -^>  修改配置  -^>  重新打开 AIDA64
echo     2. 自动备份原配置，并生成一键回滚脚本
echo     3. 给 8777 端口加一条「仅本地子网」的入站放行规则
echo.
echo   你只需要：在接下来弹出的 UAC 窗口点「是」
echo ============================================================
echo.
pause
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath 'powershell.exe' -Verb RunAs -Wait -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\Users\SKDD.I5-14600KF-SKDD\WorkBuddy AI\2026-09-16-20-46-10\deskmon\elevate_aida.ps1'"
echo.
echo ================== 执行结果 ==================
type "C:\Users\SKDD.I5-14600KF-SKDD\WorkBuddy AI\2026-09-16-20-46-10\deskmon\elevate_aida.result.txt" 2>nul
echo.
echo 完整日志： C:\Users\SKDD.I5-14600KF-SKDD\WorkBuddy AI\2026-09-16-20-46-10\deskmon\elevate_aida.log
echo.
echo 做完后回到 WorkBuddy 告诉我「好了」即可。
pause
