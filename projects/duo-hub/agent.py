#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""双机控制台采集端：GDI 抓屏 + 帧差 + zlib，纯 ctypes，不依赖第三方库。

输出（stdout，每行一条）：
  F <w>x<h> <k|d> <base64>    k=全帧 d=与上一帧的异或差
  S {json}                    状态
  E <msg>                     错误
"""
import base64
import ctypes
import ctypes.wintypes as wt
import json
import os
import sys
import time
import zlib

u32 = ctypes.windll.user32
g32 = ctypes.windll.gdi32
k32 = ctypes.windll.kernel32
iphlp = ctypes.windll.iphlpapi

SRCCOPY = 0x00CC0020
HALFTONE = 4
DIB_RGB_COLORS = 0

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        u32.SetProcessDPIAware()
    except Exception:
        pass


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [('biSize', wt.DWORD), ('biWidth', wt.LONG), ('biHeight', wt.LONG),
                ('biPlanes', wt.WORD), ('biBitCount', wt.WORD), ('biCompression', wt.DWORD),
                ('biSizeImage', wt.DWORD), ('biXPelsPerMeter', wt.LONG),
                ('biYPelsPerMeter', wt.LONG), ('biClrUsed', wt.DWORD),
                ('biClrImportant', wt.DWORD)]


class MIB_IFROW(ctypes.Structure):
    _fields_ = [('wszName', ctypes.c_wchar * 256),
                ('dwIndex', wt.DWORD), ('dwType', wt.DWORD), ('dwMtu', wt.DWORD),
                ('dwSpeed', wt.DWORD), ('dwPhysAddrLen', wt.DWORD),
                ('bPhysAddr', ctypes.c_ubyte * 8),
                ('dwAdminStatus', wt.DWORD), ('dwOperStatus', wt.DWORD),
                ('dwLastChange', wt.DWORD), ('dwInOctets', wt.DWORD),
                ('dwInUcastPkts', wt.DWORD), ('dwInNUcastPkts', wt.DWORD),
                ('dwInDiscards', wt.DWORD), ('dwInErrors', wt.DWORD),
                ('dwInUnknownProtos', wt.DWORD), ('dwOutOctets', wt.DWORD),
                ('dwOutUcastPkts', wt.DWORD), ('dwOutNUcastPkts', wt.DWORD),
                ('dwOutDiscards', wt.DWORD), ('dwOutErrors', wt.DWORD),
                ('dwOutQLen', wt.DWORD), ('dwDescrLen', wt.DWORD),
                ('bDescr', ctypes.c_ubyte * 256)]


class MEMORYSTATUSEX(ctypes.Structure):
    _fields_ = [('dwLength', wt.DWORD), ('dwMemoryLoad', wt.DWORD),
                ('ullTotalPhys', ctypes.c_ulonglong), ('ullAvailPhys', ctypes.c_ulonglong),
                ('ullTotalPageFile', ctypes.c_ulonglong), ('ullAvailPageFile', ctypes.c_ulonglong),
                ('ullTotalVirtual', ctypes.c_ulonglong), ('ullAvailVirtual', ctypes.c_ulonglong),
                ('ullAvailExtendedVirtual', ctypes.c_ulonglong)]


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [('ACLineStatus', ctypes.c_ubyte), ('BatteryFlag', ctypes.c_ubyte),
                ('BatteryLifePercent', ctypes.c_ubyte), ('Reserved1', ctypes.c_ubyte),
                ('BatteryLifeTime', wt.DWORD), ('BatteryFullLifeTime', wt.DWORD)]


class FILETIME(ctypes.Structure):
    _fields_ = [('dwLowDateTime', wt.DWORD), ('dwHighDateTime', wt.DWORD)]


def grab(screen_w, screen_h, out_w, out_h):
    hdc_src = u32.GetDC(0)
    hdc = g32.CreateCompatibleDC(hdc_src)
    hbmp = g32.CreateCompatibleBitmap(hdc_src, out_w, out_h)
    g32.SelectObject(hdc, hbmp)
    g32.SetStretchBltMode(hdc, HALFTONE)
    g32.SetBrushOrgEx(hdc, 0, 0, None)
    g32.StretchBlt(hdc, 0, 0, out_w, out_h, hdc_src, 0, 0, screen_w, screen_h, SRCCOPY)

    bih = BITMAPINFOHEADER()
    bih.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bih.biWidth = out_w
    bih.biHeight = -out_h
    bih.biPlanes = 1
    bih.biBitCount = 24
    bih.biCompression = 0
    bih.biSizeImage = out_w * out_h * 3

    buf = ctypes.create_string_buffer(out_w * out_h * 3)
    g32.GetDIBits(hdc, hbmp, 0, out_h, buf, ctypes.byref(bih), DIB_RGB_COLORS)

    g32.DeleteObject(hbmp)
    g32.DeleteDC(hdc)
    u32.ReleaseDC(0, hdc_src)
    return buf.raw


def ft2i(ft):
    return (ft.dwHighDateTime << 32) | ft.dwLowDateTime


class Stats(object):
    def __init__(self):
        self.idle = FILETIME()
        self.kern = FILETIME()
        self.usr = FILETIME()
        k32.GetSystemTimes(ctypes.byref(self.idle), ctypes.byref(self.kern), ctypes.byref(self.usr))
        self.p_in = self.p_out = None
        self.p_t = time.time()

    def _net(self):
        size = wt.DWORD(0)
        iphlp.GetIfTable(None, ctypes.byref(size), False)
        buf = ctypes.create_string_buffer(size.value)
        if iphlp.GetIfTable(buf, ctypes.byref(size), False) != 0:
            return 0, 0
        n = ctypes.cast(buf, ctypes.POINTER(wt.DWORD)).contents.value
        rows = ctypes.cast(ctypes.byref(buf, 4), ctypes.POINTER(MIB_IFROW))
        total_in = total_out = 0
        for i in range(n):
            r = rows[i]
            if r.dwType == 24:      # loopback
                continue
            total_in += r.dwInOctets
            total_out += r.dwOutOctets
        return total_in, total_out

    def snapshot(self):
        now = time.time()
        idle, kern, usr = FILETIME(), FILETIME(), FILETIME()
        k32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern), ctypes.byref(usr))
        di = ft2i(idle) - ft2i(self.idle)
        dk = ft2i(kern) - ft2i(self.kern)
        du = ft2i(usr) - ft2i(self.usr)
        self.idle, self.kern, self.usr = idle, kern, usr
        total = dk + du
        cpu = int(round(100.0 * (total - di) / total)) if total > 0 else 0
        cpu = max(0, min(100, cpu))

        ms = MEMORYSTATUSEX()
        ms.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
        k32.GlobalMemoryStatusEx(ctypes.byref(ms))

        sp = SYSTEM_POWER_STATUS()
        k32.GetSystemPowerStatus(ctypes.byref(sp))

        nin, nout = self._net()
        dt = max(now - self.p_t, 0.001)
        if self.p_in is None:
            rx = tx = 0
        else:
            din, dout = nin - self.p_in, nout - self.p_out
            if din < 0:
                din += 2 ** 32
            if dout < 0:
                dout += 2 ** 32
            rx = int(din / dt / 1024)
            tx = int(dout / dt / 1024)
        self.p_in, self.p_out, self.p_t = nin, nout, now

        return {
            'host': os.environ.get('COMPUTERNAME', '?'),
            'cpu': cpu,
            'memPct': ms.dwMemoryLoad,
            'memTot': round(ms.ullTotalPhys / 2 ** 30, 1),
            'up': int(k32.GetTickCount64() / 1000),
            'rxRate': rx,
            'txRate': tx,
            'bat': sp.BatteryLifePercent if sp.BatteryLifePercent != 255 else -1,
            'ac': sp.ACLineStatus,
        }


def main():
    out_w = 960
    interval = 0.38
    full_every = 24
    for i, a in enumerate(sys.argv):
        if a == '--width':
            out_w = int(sys.argv[i + 1])
        elif a == '--interval':
            interval = float(sys.argv[i + 1])

    w = sys.stdout.buffer
    st = Stats()
    sw, sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)
    out_h = max(2, int(round(sh * out_w / float(sw))))

    prev = None
    frame = 0
    last_stat = 0.0

    while True:
        t0 = time.time()
        try:
            raw = grab(sw, sh, out_w, out_h)
            if prev is None or raw != prev:
                if prev is None or frame % full_every == 0:
                    payload = raw
                    mode = 'k'
                else:
                    a = int.from_bytes(raw, 'little')
                    b = int.from_bytes(prev, 'little')
                    payload = (a ^ b).to_bytes(len(raw), 'little')
                    mode = 'd'
                body = base64.b64encode(zlib.compress(payload, 1))
                w.write(b'F %dx%d %s ' % (out_w, out_h, mode.encode()) + body + b'\n')
                w.flush()
                prev = raw
                frame += 1
        except Exception as e:  # noqa
            try:
                w.write(b'E ' + str(e).encode('utf-8', 'replace') + b'\n')
                w.flush()
            except Exception:
                break

        now = time.time()
        if now - last_stat >= 2.0:
            last_stat = now
            try:
                w.write(b'S ' + json.dumps(st.snapshot(), ensure_ascii=False).encode('utf-8') + b'\n')
                w.flush()
            except Exception:
                break

        d = interval - (time.time() - t0)
        if d > 0.02:
            time.sleep(d)


if __name__ == '__main__':
    main()
