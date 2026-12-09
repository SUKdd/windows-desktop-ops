# -*- coding: utf-8 -*-
"""End-to-end check of the wake path through the running service.

Writes a marker with a stale tick so the service's watcher fires on its next
poll, then confirms the wake log reports success and the laptop recorded a
fresh wake. This exercises the deployed runtime copy, not the workspace one.
"""
import json
import os
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import show_on_laptop as s

RUNTIME = pathlib.Path(os.environ['LOCALAPPDATA']) / 'DeskMon'
MARKER = RUNTIME / 'display_off_marker.json'
LOG = RUNTIME / 'display_wake.log'

before_log = LOG.read_text(encoding='utf-8') if LOG.exists() else ''
before_lines = len(before_log.strip().splitlines())

record = HERE / '_laptop_wake_record.json'
try:
    record.unlink()
except OSError:
    pass
s.pull('C:/Users/SKDD/DeskMon/screen_wake_last.json', str(record))
before_record = json.loads(record.read_text(encoding='utf-8')) if record.exists() else None

MARKER.write_text(json.dumps({'off_at': time.time(), 'tick': 12345}), encoding='utf-8')
print('marker written with a stale tick; waiting for the service watcher...')

deadline = time.time() + 25
while time.time() < deadline:
    time.sleep(1)
    current = LOG.read_text(encoding='utf-8') if LOG.exists() else ''
    if len(current.strip().splitlines()) > before_lines:
        break

after_log = LOG.read_text(encoding='utf-8') if LOG.exists() else ''
new_lines = after_log.strip().splitlines()[before_lines:]
print('marker cleared by the watcher:', not MARKER.exists())
print('new wake log lines:')
for line in new_lines:
    print('   ', line)

# The marker is cleared before the SSH call, so the log line lands a few
# seconds later; wait for the laptop record rather than reading it immediately.
time.sleep(3)
for _ in range(10):
    s.pull('C:/Users/SKDD/DeskMon/screen_wake_last.json', str(record))
    after_record = json.loads(record.read_text(encoding='utf-8')) if record.exists() else None
    if after_record and after_record != before_record:
        break
    time.sleep(2)
print('laptop wake record before:', before_record)
print('laptop wake record after :', after_record)

ok = (not MARKER.exists()) and bool(new_lines) and 'ok=True' in new_lines[-1] \
     and after_record and after_record != before_record and after_record.get('session', 0) > 0 \
     and after_record.get('wake_sent') is True
print('WAKE PATH:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)
