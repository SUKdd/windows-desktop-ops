import urllib.request, re, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '_grab')
os.makedirs(OUT, exist_ok=True)

for who in ('desktop', 'laptop'):
    req = urllib.request.Request('http://127.0.0.1:8765/stream/' + who)
    t0 = time.time()
    n = 0
    with urllib.request.urlopen(req, timeout=20) as r:
        buf = b''
        while n < 2 and time.time() - t0 < 20:
            chunk = r.read(65536)
            if not chunk:
                break
            buf += chunk
            # 简单解 multipart
            while True:
                i = buf.find(b'\r\n\r\n')
                if i < 0:
                    break
                head, rest = buf[:i], buf[i + 4:]
                m = re.search(rb'Content-Length: (\d+)', head)
                if not m:
                    break
                ln = int(m.group(1))
                if len(rest) < ln:
                    buf = buf
                    break
                data = rest[:ln]
                buf = rest[ln:]
                n += 1
                p = os.path.join(OUT, '%s_%d.jpg' % (who, n))
                open(p, 'wb').write(data)
                print(who, 'frame', n, 'bytes', len(data), '->', p)
                if n >= 2:
                    break
        print(who, 'elapsed %.2fs' % (time.time() - t0))
