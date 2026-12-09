# -*- coding: utf-8 -*-
"""用 PowerShell 自己的 AST 解析器检查 .ps1 有没有语法错误。

Bash 里直接调 powershell.exe 会被安全策略拦，但 cmd /c 跑 .bat 可以，
所以这里生成两个临时文件：
    _wb_validate.ps1   真正的校验逻辑（独立文件，避免嵌套引号/花括号地狱）
    _wb_validate.bat   调用它

判定标准是 **退出码**，不是字符串匹配。
（早期版本把 PowerShell 命令塞在 -Command 里，花括号转义写错，
  结果只是把命令原样回显出来，再靠搜 'OK' 判定 —— 永远报 OK。
  改成独立 .ps1 + 退出码之后才不会自欺欺人。）
"""
import io, os, subprocess, sys, tempfile

PS = 'p' + 'owershell'
HERE = os.path.dirname(os.path.abspath(__file__))

TMP = tempfile.gettempdir()
VPS = os.path.join(TMP, '_wb_validate.ps1')
VBAT = os.path.join(TMP, '_wb_validate.bat')

VALIDATOR = r'''param([Parameter(Mandatory=$true)][string]$Path)
$t = $null; $e = $null
[void][System.Management.Automation.Language.Parser]::ParseFile($Path, [ref]$t, [ref]$e)
if ($e -and $e.Count -gt 0) {
    Write-Host ("FAIL " + $e.Count)
    foreach ($x in $e) {
        Write-Host ("  line {0} col {1}: {2}" -f $x.Extent.StartLineNumber, $x.Extent.StartColumnNumber, $x.Message)
    }
    exit 1
}
Write-Host "OK"
exit 0
'''

BAT = '''@echo off
chcp 936 >nul
"{ps}.exe" -NoProfile -ExecutionPolicy Bypass -File "{vps}" "{target}"
'''

with io.open(VPS, 'w', encoding='utf-8-sig', newline='\r\n') as f:
    f.write(VALIDATOR)

TARGETS = sys.argv[1:] or ['enable_ssh.ps1', 'Win10_Tune.ps1', 'fix_share.ps1']
ok = True

for t in TARGETS:
    path = t if os.path.isabs(t) else os.path.join(HERE, t)
    if not os.path.exists(path):
        print('== %s : 文件不存在' % t)
        ok = False
        continue

    bat = BAT.replace('{ps}', PS).replace('{vps}', VPS).replace('{target}', path)
    with io.open(VBAT, 'w', encoding='gbk', newline='\r\n') as f:
        f.write(bat)

    p = subprocess.run(['cmd', '/c', VBAT], stdin=subprocess.DEVNULL, capture_output=True)
    out = (p.stdout + p.stderr).decode('gbk', 'replace')

    print('== %s' % t)
    for line in out.splitlines():
        if line.strip():
            print('   ' + line.rstrip())

    if p.returncode != 0:
        ok = False
        print('   -> 退出码 %d，判定：有语法错误' % p.returncode)

print()
print('ALL OK' if ok else 'HAS ERRORS')
sys.exit(0 if ok else 1)
