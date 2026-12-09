import time, clipsync
a = '台式机复制→笔记本 %s' % time.strftime('%H:%M:%S')
clipsync.set_clip_text(a); time.sleep(2.2)
print('上行一致:', clipsync.remote_text() == a)
b = '笔记本复制→台式机 %s' % time.strftime('%H:%M:%S')
clipsync.oneshot('Set-Clipboard -Value "%s"' % b); time.sleep(2.2)
print('下行一致:', clipsync.get_clip_text() == b)
time.sleep(6)
print('六秒后仍在同步(本地):', (clipsync.get_clip_text() or '')[:24])
