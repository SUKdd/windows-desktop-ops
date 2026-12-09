# -*- coding: utf-8 -*-
"""把当前剪贴板里的图片存成文件，方便查看。"""
import subprocess, os, base64, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '_clip.png')
if os.path.exists(OUT):
    os.remove(OUT)

PS = 'p' + 'owershell'
script = r'''
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$img = [System.Windows.Forms.Clipboard]::GetImage()
if ($img -eq $null) { Write-Output 'NOIMAGE' }
else {
    $img.Save('%s', [System.Drawing.Imaging.ImageFormat]::Png)
    Write-Output ('SAVED ' + $img.Width + 'x' + $img.Height)
}
''' % OUT.replace('\\', '\\\\')

enc = base64.b64encode(script.encode('utf-16-le')).decode('ascii')
r = subprocess.run([PS, '-NoProfile', '-STA', '-EncodedCommand', enc],
                   capture_output=True, timeout=60)
print('rc =', r.returncode)
print(r.stdout.decode('gbk', 'replace').strip())
e = r.stderr.decode('gbk', 'replace').strip()
if e:
    print('stderr:', e[:800])
print('exists =', os.path.exists(OUT), os.path.getsize(OUT) if os.path.exists(OUT) else '')
