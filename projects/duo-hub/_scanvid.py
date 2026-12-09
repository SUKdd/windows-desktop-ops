import subprocess, os

ES = os.path.join('工创', 'es.exe')

def q(query, n=30):
    r = subprocess.run([ES, '-p', '-n', str(n), '-sort', 'size', query], capture_output=True)
    out = r.stdout.decode('gbk', 'replace')
    return [l.strip() for l in out.splitlines() if l.strip()]

for label, query in [
    ('F 盘视频(按体积)', r'ext:mp4;mkv;avi;mov;webm;flv;ts;m4v F:\ '),
    ('含 youtube 字样', 'youtube'),
]:
    print('===', label, '===')
    rows = q(query, 25)
    for p in rows:
        try:
            sz = os.path.getsize(p)
        except Exception:
            sz = -1
        print('%9.1f MB  %s' % (sz / 1048576, p))
    print()
