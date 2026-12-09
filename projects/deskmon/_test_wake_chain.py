# -*- coding: utf-8 -*-
"""Verify the wake chain without switching any display off.

Test 1 exercises the detection logic against a private marker file, so it does
not race the resident watcher inside the service.
Test 2 exercises the real remote call and checks the laptop's own record.
"""
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import display_wake

results = []

# ---- Test 1: detection fires once when the last-input tick changes ----------
private = pathlib.Path(display_wake.MARKER).with_name('_test_marker.json')
private.unlink(missing_ok=True)
display_wake.MARKER = private

baseline = display_wake.last_input_tick()
private.write_text(json.dumps({'off_at': time.time(), 'tick': baseline}), encoding='utf-8')

fired_calls = []
no_change = display_wake.watch(interval=0.1, iterations=3,
                               on_wake=lambda: fired_calls.append('unexpected'))
assert no_change == 0, 'Fired without any input change'
assert not fired_calls, 'Wake fired without any input change'
results.append('no-change: PASS (0 wakes)')

private.write_text(json.dumps({'off_at': time.time(), 'tick': (baseline or 0) - 5000}),
                   encoding='utf-8')
changed = display_wake.watch(interval=0.1, iterations=3,
                             on_wake=lambda: fired_calls.append('wake'))
assert changed == 1, 'Expected exactly one wake, got %s' % changed
assert len(fired_calls) == 1, fired_calls
assert not private.exists(), 'Marker was not cleared after firing'
results.append('tick-change: PASS (1 wake, marker cleared)')

# ---- Test 2: the real remote call reaches the laptop -----------------------
before = None
record_path = pathlib.Path(display_wake.__file__).parent / '_laptop_screen_wake_last.json'
try:
    record_path.unlink()
except OSError:
    pass
import show_on_laptop as s
s.pull('C:/Users/SKDD/DeskMon/screen_wake_last.json', str(record_path))
if record_path.exists():
    before = json.loads(record_path.read_text(encoding='utf-8'))

sent_at = time.time()
ok = display_wake.wake_laptop()
assert ok, 'Remote wake request failed'
time.sleep(3)
s.pull('C:/Users/SKDD/DeskMon/screen_wake_last.json', str(record_path))
after = json.loads(record_path.read_text(encoding='utf-8'))
assert after != before, 'Laptop record did not change; wake did not run'
assert after['session'] > 0, 'Wake ran in session 0, which cannot wake a display'
assert after['wake_sent'] is True, 'SendInput did not deliver both events'
assert abs(after['time'] - sent_at) < 60, 'Laptop record is stale'
results.append('remote wake: PASS (session %d, events delivered, fresh record)'
               % after['session'])

log_tail = ''
if display_wake.LOG.exists():
    log_tail = display_wake.LOG.read_text(encoding='utf-8').strip().splitlines()[-1]

print('\n'.join(results))
print('laptop record:', json.dumps(after))
print('desktop wake log tail:', log_tail)
print('NOTE: physical panel brightness is not verified by this test.')
