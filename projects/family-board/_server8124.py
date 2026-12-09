# -*- coding: utf-8 -*-
"""YayaGame 本地静态服务器：只绑定 127.0.0.1，日志静默。

用 pythonw 无窗口常驻。只绑回环地址不会触发防火墙弹窗；
SimpleHTTPRequestHandler 默认往 stderr 写日志，pythonw 没有 stderr 会崩，
所以覆盖 log_message 静默。
"""
import http.server
import os
import socketserver

os.chdir(os.path.dirname(os.path.abspath(__file__)))


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True

if __name__ == "__main__":
    with socketserver.ThreadingTCPServer(("127.0.0.1", 8124), QuietHandler) as srv:
        srv.serve_forever()
