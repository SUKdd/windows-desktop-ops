import psutil, sys, os

# 用脚本文件执行，避免命令行自身含关键词而被误杀
target = sys.argv[1] if len(sys.argv) > 1 else 'hub'
me = os.getpid()
for p in psutil.process_iter(['pid', 'cmdline']):
    if p.info['pid'] == me:
        continue
    try:
        c = ' '.join(p.info['cmdline'] or [])
    except Exception:
        continue
    if 'duo_hub.py' in c and target == 'hub':
        print('kill hub', p.info['pid'], c[:90])
        p.kill()
    elif 'duo' in c and 'agent.py' in c and target == 'agent':
        print('kill agent', p.info['pid'], c[:90])
        p.kill()
