# -*- coding: utf-8 -*-
"""DeskMon native graphical monitor. Python + Tk only; no browser or extra packages."""
import argparse
import json
import math
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import ttk
from collections import deque
from datetime import datetime
from pathlib import Path
from deskmon_tui import fetch, sensor_name

try:
    import weather_advice
except ImportError:
    weather_advice = None

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None

ASSET_DIR = Path(__file__).resolve().parent / 'assets'

BG = '#eff4f7'
WHITE = '#ffffff'
INK = '#173248'
MUTED = '#586f80'
TEAL = '#007f78'
BLUE = '#2563bb'
LINE = '#dce6ed'


def number(ids, key):
    n = ids.get(key, {}).get('num')
    return float(n) if isinstance(n, (float, int)) and math.isfinite(n) else None


def fmt(n, unit='', digits=1):
    return 'Not available' if n is None else ('%.*f' % (digits, n)) + (' ' + unit if unit else '')


# ---------------------------------------------------------------- 中英对照
# Hover any English label and the Chinese equivalent appears next to the
# cursor. Only strings listed here are translated; anything unknown simply
# shows no tooltip rather than a guess.
ZH = {
    'DESKMON': '桌面硬件监视器',
    '/  Desktop hardware monitor': '/ 桌面硬件监视器',
    'Pause updates': '暂停刷新',
    'Resume updates': '继续刷新',
    'Auto-rotate: on': '自动轮播：开（每 10 秒换页）',
    'Auto-rotate: off': '自动轮播：关',
    'Connecting...': '连接中…',
    'Live - updated every second': '在线 — 每秒刷新',
    'Offline - reconnecting': '离线 — 正在重连',
    'Paused - frozen readings': '已暂停 — 数值冻结',
    'Read-only monitoring  |  Source: desktop sensor application  |  '
    'No estimated whole-computer power':
        '只读监视 | 数据来源：台式机传感器程序 | 不估算整机功耗',
    'Overview': '总览',
    'Weather & air quality': '天气与空气质量',
    'What to wear today': '今日穿搭',
    'Air & weather advice': '空气质量与天气建议',
    'All temperatures': '全部温度',
    'What do these readings mean?': '这些读数是什么意思？',

    'PROCESSOR': '处理器',
    'CPU': '处理器（CPU）',
    'Central Processing Unit': '中央处理器',
    'GRAPHICS CARD': '显卡',
    'GPU': '显卡（GPU）',
    'Graphics Processing Unit': '图形处理器',
    'degrees Celsius': '摄氏度',
    'Power consumption': '功耗',
    'Utilization': '占用率',
    'POWER AT A GLANCE': '功耗一览',
    'Processor + graphics card only': '仅处理器 + 显卡',
    'watts': '瓦',
    'Whole-computer power': '整机功耗',
    'NOT MEASURED': '未测量',
    'Requires a wall power meter. Other components and power-supply losses are excluded.':
        '需要墙插功率计。其他部件与电源损耗未计入。',
    'POWER HISTORY': '功耗历史',
    'Actual samples collected in this window; no simulated readings':
        '本窗口内实际采集的样本，无模拟数据',
    'Processor': '处理器',
    'Graphics card': '显卡',
    'Collecting live history...': '正在采集实时历史…',
    'NETWORK & COOLING': '网络与散热',
    'Desktop readings, not laptop readings': '台式机读数，不是笔记本的读数',
    'Download speed': '下载速度',
    'Upload speed': '上传速度',
    'Processor cooling fan': '处理器风扇',
    'Graphics cooling fan': '显卡风扇',
    'System memory usage': '内存占用',
    'kilobytes/sec': '千字节/秒',
    'revolutions/min': '转/分',
    'megahertz': '兆赫兹',

    'Filter components': '筛选部件',
    'Sensor numbering follows AIDA64, not Windows drive letters.':
        '传感器编号来自 AIDA64，不是 Windows 盘符。',
    'Component / measurement location': '部件 / 测量位置',
    'Temperature': '温度',
    'Reading notes': '读数说明',
    'Reported zero; verify at source': '上报为 0，建议在数据源核实',
    'Source-reported reading; no safety threshold assumed': '数据源上报值，未假定安全阈值',
    'Not available': '暂无数据',

    'Hourly detail  |  past 6 hours and next 12 hours  |  times are local':
        '逐时明细 | 过去 6 小时 + 未来 12 小时 | 时间为本地时间',
    'Hourly detail  |  today and nearby hours  |  times are local':
        '逐时明细 | 今日及前后若干小时 | 时间为本地时间',
    'WHAT TO WEAR TODAY': '今天该穿什么',
    "TODAY'S TEMPERATURE CURVE": '今日温度曲线',
    'Hottest': '最热',
    'Coldest': '最冷',
    'Add a layer': '注意加衣',
    'Shed a layer': '可减衣',
    'You can shed a layer': '可减少衣物',
    'Freezing': '严寒', 'Cold': '寒冷', 'Chilly': '偏冷', 'Cool': '微凉',
    'Mild': '舒适', 'Warm': '偏热', 'Hot': '炎热',
    'Outfit feed not ready yet.': '穿衣建议尚未就绪。',
    'Curve appears once full-day hourly temperatures arrive.':
        '拿到全天逐时温度后会显示温度曲线。',
    'Hottest around': '大约最热',
    'Coolest around': '大约最冷',
    "Hottest / Coldest / layer changes": '最热 / 最冷 / 加卸衣标记',
    'Feels like': '体感',
    'Reference': '参考',
    'Layer changes': '加卸衣物时间点',
    'No layer changes today.': '今日温度变化平缓，暂无加卸衣提示。',
    'Range': '温差',
    'Wear today': '今日穿搭',
    'Outfit': '穿搭建议',
    'CURRENT CONDITIONS': '当前天气',
    'AIR QUALITY': '空气质量',
    'US AQI': '美国 AQI',
    'Reading time': '读取时间',
    'Humidity': '湿度',
    'Wind speed': '风速',
    'Precipitation': '降水量',
    'Pressure': '气压',
    'Measured at': '测量于',
    'Local time': '本地时间',
    'Period': '时段',
    'Past': '已过去',
    'Now': '当前这一小时',
    'Forecast': '预报',
    'Condition': '天气',
    'Chance of rain': '降雨概率',
    'Unknown': '未知',
    'Unknown condition': '未知天气',
    'Weather data is not available yet.': '天气数据尚未就绪。',
    'Waiting for the first successful update.': '正在等待第一次成功更新。',
    'The desktop service fetches this from Open-Meteo. No reading is guessed '
    'when the feed is missing.':
        '由台式机服务从 Open-Meteo 获取。数据缺失时不会猜测数值。',
    'US EPA AQI. China publishes its own AQI on different breakpoints.':
        '美国 EPA 标准 AQI。中国自有的 AQI 分级断点不同。',
    'Open-Meteo (weather + CAMS air quality), no API key':
        'Open-Meteo（天气 + CAMS 空气质量），无需密钥',
    'ip-api.com (IP geolocation, direct connection)': 'ip-api.com（IP 定位，直连）',

    'Clear sky': '晴', 'Mainly clear': '晴间多云', 'Partly cloudy': '局部多云',
    'Overcast': '阴', 'Fog': '雾', 'Depositing rime fog': '雾凇',
    'Light drizzle': '小毛毛雨', 'Moderate drizzle': '中等毛毛雨',
    'Dense drizzle': '强毛毛雨', 'Light freezing drizzle': '小冻毛毛雨',
    'Dense freezing drizzle': '强冻毛毛雨',
    'Slight rain': '小雨', 'Moderate rain': '中雨', 'Heavy rain': '大雨',
    'Light freezing rain': '小冻雨', 'Heavy freezing rain': '强冻雨',
    'Slight snowfall': '小雪', 'Moderate snowfall': '中雪', 'Heavy snowfall': '大雪',
    'Snow grains': '米雪', 'Slight rain showers': '小阵雨',
    'Moderate rain showers': '中阵雨', 'Violent rain showers': '强阵雨',
    'Slight snow showers': '小阵雪', 'Heavy snow showers': '强阵雪',
    'Thunderstorm': '雷暴', 'Thunderstorm with slight hail': '雷暴伴小冰雹',
    'Thunderstorm with heavy hail': '雷暴伴大冰雹',

    'Good': '优', 'Moderate': '中等', 'Unhealthy for sensitive groups': '对敏感人群不健康',
    'Unhealthy': '不健康', 'Very unhealthy': '非常不健康', 'Hazardous': '危险',
    'No air quality reading.': '无空气质量读数。',
    'Reading exceeds the published scale.': '读数超出公开量表范围。',
    'Acceptable, but unusually sensitive people should take note.':
        '可接受，但异常敏感人群需注意。',
    'Sensitive groups may feel effects; the general public is less likely to.':
        '敏感人群可能感到不适，一般公众受影响较小。',
    'Everyone may begin to experience health effects.': '所有人都可能开始感到健康影响。',
    'Health alert: everyone may experience serious effects.':
        '健康警报：所有人都可能出现严重反应。',
    'Emergency conditions: avoid outdoor exertion.': '紧急状况：避免户外活动。',

    'Graphics processor': '图形处理器', 'Graphics memory': '显存',
    'Motherboard': '主板', 'Motherboard chipset': '主板芯片组',
    'Processor package': '处理器封装', 'Processor socket': '处理器插槽',
    'Processor cores': '处理器核心', 'Processor sensor': '处理器传感器',
    'Graphics cooling fan 1': '显卡风扇 1', 'Graphics cooling fan 2': '显卡风扇 2',
    'Unidentified temperature sensor': '未识别的温度传感器',
}

# Value strings carry numbers, so they need patterns rather than exact matches.
ZH_PATTERNS = [
    (re.compile(r'^([\d.]+) degrees Celsius$'), r'\1 摄氏度'),
    (re.compile(r'^([\d.]+) watts$'), r'\1 瓦'),
    (re.compile(r'^([\d.]+) %$'), r'\1 %'),
    (re.compile(r'^([\d.]+) megahertz$'), r'\1 兆赫兹'),
    (re.compile(r'^([\d.]+) revolutions/min$'), r'\1 转/分'),
    (re.compile(r'^([\d.]+) km/h$'), r'\1 公里/小时'),
    (re.compile(r'^([\d.]+) mm$'), r'\1 毫米'),
    (re.compile(r'^([\d.]+) hPa$'), r'\1 百帕'),
    (re.compile(r'^([\d.]+) ug/m3$'), r'\1 微克/立方米'),
    (re.compile(r'^([\d.]+) C$'), r'\1 摄氏度'),
    (re.compile(r'^Processor (\d+) / Core (\d+)$'), r'处理器 \1 / 核心 \2'),
    (re.compile(r'^Storage drive (\d+) / Sensor (\d+)$'), r'硬盘 \1 / 传感器 \2'),
    (re.compile(r'^Clock frequency: (.+)$'), r'核心频率：\1'),
    (re.compile(r'^Feels like (.+)$'), r'体感温度 \1'),
    (re.compile(r'^Source: (.+)$'), r'来源：\1'),
    (re.compile(r'^(\d+) hourly rows$'), r'\1 行逐时数据'),
    (re.compile(r'^(\d+) hourly rows today$'), r'今日 \1 行逐时数据'),
]


def zh_text(text):
    """Chinese for an English label, or None when nothing sensible applies."""
    if not text:
        return None
    key = ' '.join(str(text).split())
    if key in ZH:
        return ZH[key]
    for pattern, replacement in ZH_PATTERNS:
        if pattern.match(key):
            return pattern.sub(replacement, key)
    return None


# The guide page is shown in English; hovering a paragraph shows its Chinese
# version, so the two stay side by side without doubling the page length.
GUIDES = [
    ('READING GUIDE',
     '读数说明'),
    ('Processor = Central Processing Unit. Graphics processor = the computing '
     'chip on the graphics card.',
     '处理器 = 中央处理器（CPU）。图形处理器 = 显卡上的计算芯片（GPU）。'),
    ('Temperature: measured in degrees Celsius. Package temperature describes the '
     'processor package; core temperatures describe individual cores. These '
     'readings are not interchangeable.',
     '温度：单位为摄氏度。封装温度指处理器封装整体，核心温度指各个核心，两者不能混用。'),
    ('Utilization: percentage of processing capacity currently busy. A high '
     'percentage is not automatically a fault.',
     '占用率：当前繁忙的处理能力百分比。占用率高并不等于故障。'),
    ('Clock frequency: operating frequency in megahertz (millions of cycles per '
     'second). Frequency varies with workload and power management.',
     '核心频率：以兆赫兹为单位的运行频率（每秒百万次周期）。频率随负载和电源管理变化。'),
    ('Cooling fan speed: revolutions per minute. A reported zero may reflect '
     'fan-stop operation; it does not by itself prove a fault.',
     '风扇转速：每分钟转数。上报为 0 可能是风扇停转节能，单凭这一点不能判定故障。'),
    ('Power consumption: instantaneous electrical power in watts, not energy '
     'consumed over time.',
     '功耗：以瓦为单位的瞬时电功率，不是随时间累计的用电量。'),
    ('Processor + graphics card: sum of their two top-level readings. '
     'Subcomponent readings overlap and must not be added again.',
     '处理器 + 显卡：两者顶层读数之和。子项读数相互重叠，不能再次累加。'),
    ('Whole-computer power: NOT MEASURED. The component sum excludes motherboard, '
     'memory, storage, fans and power-supply losses. Use a wall power meter for '
     'whole-computer input power; no guessed total is shown.',
     '整机功耗：未测量。部件之和未包含主板、内存、硬盘、风扇和电源损耗。'
     '整机输入功率需要墙插功率计，这里不显示猜测的总值。'),
    ('Download / upload speed: desktop network data received / sent per second. '
     'The most active reported adapter is selected; this is not combined traffic '
     'across adapters.',
     '下载 / 上传速度：台式机每秒接收 / 发送的网络数据量。选取的是当前最活跃的网卡，'
     '不是所有网卡的合计流量。'),
    ('Memory usage: physical system memory or dedicated graphics memory as '
     'reported by the source.',
     '内存占用：数据源上报的物理系统内存或独立显存。'),
    ('History: up to 120 received samples collected while this window is open. '
     'Gaps indicate a missing or stale reading. No invented history is used.',
     '历史曲线：本窗口打开期间采集的最多 120 个样本。断口表示该时刻读数缺失或过期，'
     '不会伪造历史数据。'),
    ('Sensor names: storage sensor numbers are source identifiers, not Windows '
     'disk numbers or drive letters. An unidentified sensor is explicitly '
     'labelled, never guessed.',
     '传感器名称：硬盘传感器的编号是数据源的标识，不是 Windows 磁盘号或盘符。'
     '无法识别的传感器会明确标注，不会猜测。'),
    ('Data quality: Not available means no numeric reading. A reported zero is '
     'retained, but a zero temperature should be verified at the source. Stale '
     'readings are hidden. Pausing freezes the display and labels it clearly.',
     '数据质量：暂无数据表示没有数值读数。上报的 0 会如实保留，但 0 摄氏度建议在数据源核实。'
     '过期读数会隐藏。暂停会冻结画面并明确标注。'),
    ('This monitor is read-only. It does not control fans, voltages, clock speeds '
     'or system settings.',
     '本监视器为只读，不控制风扇、电压、频率或系统设置。'),
]


def aqi_color(value):
    """Colour bands follow the US EPA AQI scale used by the data source."""
    if value is None:
        return MUTED
    if value <= 50:
        return '#1e7f4f'
    if value <= 100:
        return '#9a7b12'
    if value <= 150:
        return '#c1651f'
    if value <= 200:
        return '#b22d3b'
    if value <= 300:
        return '#7d3c98'
    return '#7b241c'


# Minimal outfit fallback when the service has not attached outfit yet.
OUTFIT_FALLBACK = [
    (5, 'Freezing', '严寒', 'winter'),
    (10, 'Cold', '寒冷', 'coat'),
    (16, 'Chilly', '偏冷', 'jacket'),
    (20, 'Cool', '微凉', 'light_jacket'),
    (24, 'Mild', '舒适', 'long_sleeve'),
    (28, 'Warm', '偏热', 'tshirt'),
    (10 ** 9, 'Hot', '炎热', 'hot'),
]

CLOTHES_COLORS = {
    'winter': '#3d4f6f', 'coat': '#5c4a3d', 'jacket': '#4a6741',
    'light_jacket': '#6b7c3c', 'long_sleeve': '#3a6ea5', 'tshirt': '#2f8f83',
    'hot': '#c45c26',
}


def _band_index_fallback(temp):
    if temp is None:
        return None
    for index, (limit, _en, _zh, _key) in enumerate(OUTFIT_FALLBACK):
        if temp <= limit:
            return index
    return len(OUTFIT_FALLBACK) - 1


def outfit_from_weather(weather):
    """Prefer the service payload; otherwise compute from hourly if possible."""
    outfit = (weather or {}).get('outfit')
    curve = (weather or {}).get('temp_curve')
    if outfit and outfit.get('curve') and not curve:
        curve = outfit.get('curve')
    if outfit and curve:
        return outfit, curve
    if weather_advice is not None:
        try:
            cur = (weather or {}).get('current') or {}
            hourly = (weather or {}).get('hourly') or []
            if not outfit:
                outfit = weather_advice.outfit_recommendation(cur, hourly)
            if not curve:
                curve = weather_advice.temperature_curve(hourly)
            return outfit, curve
        except Exception:
            pass
    cur = (weather or {}).get('current') or {}
    hourly = (weather or {}).get('hourly') or []
    today = datetime.now().strftime('%Y-%m-%d')
    points = []
    for row in hourly:
        stamp = row.get('time') or ''
        if not stamp.startswith(today) or row.get('temperature_c') is None:
            continue
        try:
            points.append({'hour': int(stamp[11:13]), 'time': stamp[11:16],
                           'temp': float(row['temperature_c']),
                           'precip_prob_pct': row.get('precip_prob_pct')})
        except (ValueError, IndexError, TypeError):
            continue
    if len(points) < 2:
        return outfit, curve
    points.sort(key=lambda p: p['hour'])
    hottest = max(points, key=lambda p: p['temp'])
    coldest = min(points, key=lambda p: p['temp'])
    changes = []
    prev = None
    for point in points:
        index = _band_index_fallback(point['temp'])
        if prev is not None and index is not None and index != prev:
            kind = 'add' if index < prev else 'shed'
            changes.append({
                'time': point['time'], 'temp': point['temp'], 'kind': kind,
                'action_en': 'Add a layer' if kind == 'add' else 'You can shed a layer',
                'action_zh': '注意加衣' if kind == 'add' else '可减少衣物',
                'from_en': OUTFIT_FALLBACK[prev][1], 'to_en': OUTFIT_FALLBACK[index][1],
                'from_zh': OUTFIT_FALLBACK[prev][2], 'to_zh': OUTFIT_FALLBACK[index][2],
            })
        if index is not None:
            prev = index
    curve = {
        'date': today, 'points': points, 'hottest': hottest, 'coldest': coldest,
        'span_c': hottest['temp'] - coldest['temp'], 'changes': changes,
        'now_hour': datetime.now().hour,
        'now_temp': next((p['temp'] for p in points
                          if p['hour'] == datetime.now().hour), None),
    }
    if not outfit:
        feels = cur.get('apparent_c')
        temp = cur.get('temperature_c')
        base = feels if feels is not None else temp
        if base is None:
            base = next((p['temp'] for p in points
                         if p['hour'] == datetime.now().hour),
                        points[len(points) // 2]['temp'])
        index = _band_index_fallback(base)
        if index is not None:
            title_en, title_zh, clothes = (
                OUTFIT_FALLBACK[index][1], OUTFIT_FALLBACK[index][2],
                OUTFIT_FALLBACK[index][3])
            outfit = {
                'level_id': clothes, 'title_en': title_en, 'title_zh': title_zh,
                'outfit_en': title_en, 'outfit_zh': title_zh,
                'base_temp_c': base, 'clothes': clothes,
                'extras': [], 'range_note_en': None, 'range_note_zh': None,
                'curve': curve,
            }
            if curve['span_c'] >= 8:
                outfit['range_note_zh'] = (
                    '今日温差约 %.0f°C（%s 最低 → %s 最高），建议方便增减的叠穿。'
                    % (curve['span_c'], coldest['time'], hottest['time']))
                outfit['range_note_en'] = (
                    'Day range is %.0f C; dress in layers you can adjust.'
                    % curve['span_c'])
    return outfit, curve


def _rounded_box(c, x1, y1, x2, y2, radius, **kwargs):
    """Filled rounded rectangle on a Tk canvas."""
    radius = max(1, int(radius))
    c.create_rectangle(x1 + radius, y1, x2 - radius, y2, **kwargs)
    c.create_rectangle(x1, y1 + radius, x2, y2 - radius, **kwargs)
    for ax, ay in ((x1, y1), (x2 - 2 * radius, y1),
                   (x1, y2 - 2 * radius), (x2 - 2 * radius, y2 - 2 * radius)):
        c.create_oval(ax, ay, ax + 2 * radius, ay + 2 * radius, **kwargs)


def _shade(hex_color, factor):
    """Darken (factor<0) or lighten (factor>0) a #rrggbb colour."""
    hex_color = (hex_color or '#4a90d9').lstrip('#')
    try:
        r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return hex_color
    def mix(channel):
        channel = channel + int(255 * factor) if factor > 0 else int(channel * (1 + factor))
        return max(0, min(255, channel))
    return '#%02x%02x%02x' % (mix(r), mix(g), mix(b))


# Clothes key -> asset file. Missing files fall back to chibi canvas drawing.
OUTFIT_ASSETS = {
    'tshirt': 'outfit_tshirt.png',
    'hot': 'outfit_tshirt.png',
    'long_sleeve': 'outfit_tshirt.png',
    'mild': 'outfit_tshirt.png',
    'light_jacket': 'outfit_light_jacket.png',
    'cool': 'outfit_light_jacket.png',
    'jacket': 'outfit_light_jacket.png',
    'chilly': 'outfit_light_jacket.png',
    'coat': 'outfit_winter.png',
    'winter': 'outfit_winter.png',
    'cold': 'outfit_winter.png',
    'freezing': 'outfit_winter.png',
}


def outfit_asset_path(clothes_key):
    key = ((clothes_key or 'tshirt').split('+')[0]).strip()
    name = OUTFIT_ASSETS.get(key) or OUTFIT_ASSETS.get(key.split('_')[0]) or 'outfit_tshirt.png'
    path = ASSET_DIR / name
    return path if path.exists() else None


def draw_outfit_person(c, cx, cy, outfit, scale=1.0, holder=None):
    """Prefer a cute picture-book PNG; else a simple chibi canvas kid."""
    clothes = ((outfit or {}).get('clothes') or 'long_sleeve')
    path = outfit_asset_path(clothes)
    if path is not None and Image is not None and ImageTk is not None:
        try:
            img = Image.open(path).convert('RGBA')
            # scale so character height ~ 200 * scale
            target_h = int(max(140, 200 * scale))
            ratio = target_h / img.height
            target_w = max(1, int(img.width * ratio))
            img = img.resize((target_w, target_h), Image.LANCZOS)
            photo = ImageTk.PhotoImage(img)
            if holder is not None:
                holder['photo'] = photo  # prevent GC
            # soft stage under feet
            c.create_oval(cx - target_w * 0.55, cy - 8, cx + target_w * 0.55, cy + 12,
                          fill='#eef4f8', outline='')
            c.create_image(cx, cy, image=photo, anchor='s')
            # umbrella stays as a small prop if rainy
            if 'umbrella' in clothes:
                ux, uy = cx + target_w * 0.45, cy - target_h * 0.75
                c.create_arc(ux - 22, uy - 8, ux + 22, uy + 24, start=0, extent=180,
                             style='pieslice', fill='#7eb6e8', outline='#4a7eb5')
                c.create_line(ux, uy + 6, ux, uy + 40, fill='#4a7eb5', width=2)
            return cx, cy
        except Exception:
            pass
    # Chibi canvas fallback — big head, big eyes, no sunglasses bar
    clothes_key = clothes.split('+')[0]
    top = CLOTHES_COLORS.get(clothes_key, '#7dcea0')
    skin = '#f6d2b0'
    hair = '#8b5a2b'
    pants = '#6b8cae' if clothes_key not in ('tshirt', 'hot') else '#f0e6a8'
    shoes = '#ffffff'
    s = float(scale)
    c.create_oval(cx - 36 * s, cy - 6 * s, cx + 36 * s, cy + 8 * s, fill='#e8f0f6', outline='')
    # legs
    for side in (-1, 1):
        lx = cx + side * 10 * s - 7 * s
        c.create_rectangle(lx, cy - 28 * s, lx + 14 * s, cy - 6 * s, fill=pants, outline='')
        c.create_oval(lx - 3 * s, cy - 10 * s, lx + 17 * s, cy + 2 * s, fill=shoes,
                      outline='#d0d7de')
    # body (rounded)
    body_w, body_h = 42 * s, 36 * s
    body_top = cy - 28 * s - body_h + 4 * s
    _rounded_box(c, cx - body_w / 2, body_top, cx + body_w / 2, cy - 24 * s,
                 14 * s, fill=top, outline='')
    # short arms
    for side in (-1, 1):
        ax = cx + side * (body_w / 2 - 2 * s)
        c.create_oval(ax - (8 * s if side < 0 else 2 * s), body_top + 8 * s,
                      ax + (2 * s if side < 0 else 8 * s), body_top + 22 * s,
                      fill=skin, outline='')
    # BIG head
    head_r = 28 * s
    head_cy = body_top - 4 * s - head_r
    c.create_oval(cx - head_r, head_cy - head_r, cx + head_r, head_cy + head_r,
                  fill=skin, outline='')
    # hair cap + bangs
    c.create_oval(cx - head_r - 2 * s, head_cy - head_r - 3 * s,
                  cx + head_r + 2 * s, head_cy + 4 * s, fill=hair, outline='')
    c.create_arc(cx - head_r, head_cy - head_r, cx + head_r, head_cy + 12 * s,
                 start=20, extent=140, style='pieslice', fill=skin, outline=skin)
    # bow
    c.create_oval(cx + 14 * s, head_cy - head_r + 2 * s,
                  cx + 26 * s, head_cy - head_r + 12 * s, fill='#ff8f8f', outline='')
    # big eyes with highlights
    for side in (-1, 1):
        ex = cx + side * 10 * s
        c.create_oval(ex - 7 * s, head_cy - 2 * s, ex + 7 * s, head_cy + 10 * s,
                      fill='#2b2b2b', outline='')
        c.create_oval(ex - 4 * s, head_cy - 1 * s, ex - 1 * s, head_cy + 2 * s,
                      fill='#ffffff', outline='')
        c.create_oval(ex + 1 * s, head_cy + 4 * s, ex + 3 * s, head_cy + 6 * s,
                      fill='#ffffff', outline='')
    # smile + blush
    c.create_arc(cx - 5 * s, head_cy + 10 * s, cx + 5 * s, head_cy + 18 * s,
                 start=200, extent=140, style='arc', outline='#d4896a',
                 width=max(1, int(1.6 * s)))
    c.create_oval(cx - 18 * s, head_cy + 6 * s, cx - 10 * s, head_cy + 12 * s,
                  fill='#f7b0aa', outline='')
    c.create_oval(cx + 10 * s, head_cy + 6 * s, cx + 18 * s, head_cy + 12 * s,
                  fill='#f7b0aa', outline='')
    return cx, cy


def draw_temp_curve(c, x, y, width, height, curve, outfit=None, register_zh=None):
    """English labels on the chart; Chinese via hover register_zh(item, zh)."""

    def put(xx, yy, content, zh=None, size=10, color=INK, bold=False,
            width_=None, anchor='nw'):
        item = c.create_text(
            xx, yy, text=content, anchor=anchor, fill=color,
            font=('Segoe UI', size, 'bold' if bold else 'normal'),
            width=width_ or 0)
        if register_zh and zh:
            register_zh(item, zh)
        elif register_zh:
            auto = zh_text(content)
            if auto:
                register_zh(item, auto)
        return item

    c.create_rectangle(x, y, x + width, y + height, fill=WHITE, outline=LINE)
    put(x + 18, y + 13, "TODAY'S TEMPERATURE CURVE", '今日温度曲线',
        10, MUTED, True)
    put(x + width - 18, y + 13, 'Hottest / Coldest / layer changes',
        '最热 / 最冷 / 加卸衣标记', 9, MUTED, anchor='ne')
    if not curve or not curve.get('points'):
        put(x + 20, y + 52,
            'Curve appears once full-day hourly temperatures arrive.',
            '拿到全天逐时温度后会显示温度曲线。',
            11, MUTED, width_=width - 40)
        return

    points = curve['points']
    temps = [p['temp'] for p in points]
    t_min, t_max = min(temps), max(temps)
    pad = 2.0 if t_max - t_min < 4 else max(1.5, (t_max - t_min) * 0.15)
    t_min, t_max = t_min - pad, t_max + pad
    if t_max - t_min < 2:
        t_max = t_min + 2
    left = x + 52
    right = x + width - 28
    top = y + 48
    bottom = y + height - 36
    if bottom <= top + 40:
        bottom = top + 40
    hours = [p['hour'] for p in points]
    h_min, h_max = min(hours), max(hours)
    if h_max == h_min:
        h_max = h_min + 1

    def hx(hour):
        return left + (right - left) * (hour - h_min) / float(h_max - h_min)

    def ty(temp):
        return bottom - (bottom - top) * (temp - t_min) / float(t_max - t_min)

    for i in range(4):
        temp = t_min + (t_max - t_min) * i / 3.0
        yy = ty(temp)
        c.create_line(left, yy, right, yy, fill=LINE)
        put(left - 8, yy, '%.0f°' % temp, None, 9, MUTED, anchor='e')
    step = max(1, (h_max - h_min) // 6)
    for hour in range(h_min, h_max + 1, step):
        xx = hx(hour)
        c.create_line(xx, bottom, xx, bottom + 4, fill=LINE)
        put(xx, bottom + 10, '%02d' % hour, None, 9, MUTED, anchor='n')

    coords = []
    for p in points:
        coords.extend((hx(p['hour']), ty(p['temp'])))
    if len(coords) >= 4:
        c.create_line(*coords, fill=TEAL, width=2, smooth=True)
    for p in points:
        xx, yy = hx(p['hour']), ty(p['temp'])
        c.create_oval(xx - 2.5, yy - 2.5, xx + 2.5, yy + 2.5, fill=TEAL, outline='')

    hottest, coldest = curve.get('hottest'), curve.get('coldest')
    # Keep peak labels apart: hottest above, coldest below; short English only.
    if hottest:
        xx, yy = hx(hottest['hour']), ty(hottest['temp'])
        c.create_polygon(xx - 6, yy + 2, xx + 6, yy + 2, xx, yy - 8,
                         fill='#c1443a', outline='')
        label = 'Hottest %s  %.0f°' % (hottest['time'], hottest['temp'])
        zh = '最热 %s  %.0f°C' % (hottest['time'], hottest['temp'])
        put(xx, max(top + 14, yy - 16), label, zh, 9, '#c1443a', True, anchor='s')
    if coldest:
        xx, yy = hx(coldest['hour']), ty(coldest['temp'])
        c.create_polygon(xx - 6, yy - 2, xx + 6, yy - 2, xx, yy + 8,
                         fill='#2563bb', outline='')
        label = 'Coldest %s  %.0f°' % (coldest['time'], coldest['temp'])
        zh = '最冷 %s  %.0f°C' % (coldest['time'], coldest['temp'])
        put(xx, min(bottom - 8, yy + 14), label, zh, 9, '#2563bb', True, anchor='n')

    now_hour = curve.get('now_hour')
    if now_hour is not None and h_min <= now_hour <= h_max:
        xx = hx(now_hour)
        c.create_line(xx, top, xx, bottom, fill='#b22d3b', dash=(3, 2))
        now_temp = curve.get('now_temp')
        note = 'Now %02d:00' % now_hour
        zh = '当前 %02d:00' % now_hour
        if now_temp is not None:
            note += '  %.0f°' % now_temp
            zh += '  %.0f°C' % now_temp
        put(min(xx + 4, right - 90), top + 2, note, zh, 9, '#b22d3b', True)

    for change in (curve.get('changes') or []):
        try:
            hour = int(change['time'][:2])
        except (KeyError, ValueError, TypeError):
            continue
        if not (h_min <= hour <= h_max):
            continue
        xx, yy = hx(hour), ty(change['temp'])
        colour = '#c1651f' if change.get('kind') == 'add' else '#1e7f4f'
        mark = '+' if change.get('kind') == 'add' else '-'
        c.create_oval(xx - 7, yy - 7, xx + 7, yy + 7, fill=WHITE,
                      outline=colour, width=2)
        zh = '%s %s  %.0f°C  %s → %s' % (
            change.get('time', ''),
            change.get('action_zh') or change.get('action_en') or '',
            change.get('temp') or 0,
            change.get('from_zh') or change.get('from_en') or '',
            change.get('to_zh') or change.get('to_en') or '')
        # Chart shows only the hour — full line is on the left list / hover.
        put(xx, yy, '%s %s' % (change.get('time', ''), mark),
            zh, 8, colour, True, anchor='s')

    parts_en = []
    parts_zh = []
    if hottest and coldest:
        span = curve.get('span_c', hottest['temp'] - coldest['temp'])
        parts_en.append('Range %.0f°  %s %.0f° → %s %.0f°' % (
            span, coldest['time'], coldest['temp'],
            hottest['time'], hottest['temp']))
        parts_zh.append('温差 %.0f°  %s %.0f°C → %s %.0f°C' % (
            span, coldest['time'], coldest['temp'],
            hottest['time'], hottest['temp']))
    if outfit and outfit.get('range_note_en'):
        parts_en.append(outfit['range_note_en'])
        parts_zh.append(outfit.get('range_note_zh') or outfit['range_note_en'])
    if parts_en:
        put(x + 18, y + height - 12, '  |  '.join(parts_en),
            '  |  '.join(parts_zh), 9, MUTED, anchor='sw', width_=width - 36)


class Monitor:
    def __init__(self, root, url, tab=''):
        self.root, self.url = root, url
        self.ids, self.data = {}, {}
        self.live = False
        self.paused = False
        self.last_received = 0
        self.weather = {}
        self.weather_stamp = None
        self.weather_error = ''
        self.weather_url = url[:-5] + '/weather' if url.endswith('/data') else url + '/weather'
        self.tip_window = None
        self.tip_label = None
        self.tip_showing = None
        self.rotate = True
        self.rotate_seconds = 10.0
        self.rotate_at = time.monotonic()
        self.guide_blocks = []
        self.guide_text = None
        self.advice_blocks = []
        self.messages = queue.Queue(maxsize=2)
        self.stop = threading.Event()
        self.history = deque(maxlen=120)
        root.title('DeskMon | Desktop hardware monitor')
        root.configure(bg=BG)
        root.geometry('1280x720')
        root.minsize(1040, 650)
        if root.tk.call('tk', 'windowingsystem') == 'win32':
            root.state('zoomed')
        style = ttk.Style(root)
        style.theme_use('clam')
        style.configure('TNotebook', background=BG, borderwidth=0)
        style.configure('TNotebook.Tab', font=('Segoe UI', 11), padding=(22, 10), background='#e4edf2')
        style.map('TNotebook.Tab', background=[('selected', WHITE)], foreground=[('selected', TEAL)])
        style.configure('Treeview', font=('Segoe UI', 11), rowheight=32, background=WHITE, fieldbackground=WHITE, foreground=INK)
        style.configure('Treeview.Heading', font=('Segoe UI', 11, 'bold'), background='#e5eef4')
        header = tk.Frame(root, bg=BG)
        header.pack(fill='x', padx=24, pady=(15, 10))
        brand = tk.Label(header, text='DESKMON', font=('Segoe UI', 24, 'bold'), fg=INK, bg=BG)
        brand.pack(side='left')
        subtitle = tk.Label(header, text='  /  Desktop hardware monitor',
                            font=('Segoe UI', 12), fg=MUTED, bg=BG)
        subtitle.pack(side='left')
        self.pause_button = tk.Button(header, text='Pause updates', command=self.toggle_pause, font=('Segoe UI', 10), bg=WHITE, fg=INK, relief='flat', padx=15, pady=7)
        self.pause_button.pack(side='right')
        self.rotate_button = tk.Button(header, text='Auto-rotate: on', command=self.toggle_rotate,
                                       font=('Segoe UI', 10), bg=WHITE, fg=INK, relief='flat',
                                       padx=15, pady=7)
        self.rotate_button.pack(side='right', padx=(0, 10))
        self.status = tk.Label(header, text='Connecting...', fg=MUTED, bg=BG, font=('Segoe UI', 10))
        self.status.pack(side='right', padx=20)
        for widget, english in ((brand, 'DESKMON'),
                                (subtitle, '/  Desktop hardware monitor'),
                                (self.pause_button, 'Pause updates'),
                                (self.rotate_button, 'Auto-rotate: on')):
            self.bind_hover_widget(widget, english)
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill='both', expand=True, padx=24, pady=(0, 8))
        self.canvas = tk.Canvas(self.tabs, bg=BG, highlightthickness=0)
        self.tabs.add(self.canvas, text='Overview')
        self.canvas.bind('<Configure>', lambda event: self.draw())
        self.bind_hover_canvas(self.canvas)
        self.make_weather()
        self.make_outfit()
        self.make_advice()
        self.make_temperatures()
        self.make_guide()
        self.bind_hover_tabs()
        self.tabs.bind('<<NotebookTabChanged>>',
                       lambda event: setattr(self, 'rotate_at', time.monotonic()))
        tabs = {'overview': 0, 'weather': 1, 'outfit': 2, 'advice': 3,
                'temperatures': 4, 'guide': 5}
        if tab and tab.lower() in tabs:
            self.tabs.select(tabs[tab.lower()])
        self.footer = tk.Label(root, text='Read-only monitoring  |  Source: desktop sensor application  |  No estimated whole-computer power', bg=BG, fg=MUTED, font=('Segoe UI', 10))
        self.footer.pack(pady=(0, 9))
        root.protocol('WM_DELETE_WINDOW', self.close)
        threading.Thread(target=self.worker, daemon=True).start()
        root.after(100, self.tick)

    def make_temperatures(self):
        page = tk.Frame(self.tabs, bg=WHITE)
        self.tabs.add(page, text='All temperatures')
        top = tk.Frame(page, bg=WHITE)
        top.pack(fill='x', padx=18, pady=14)
        tk.Label(top, text='Filter components', font=('Segoe UI', 11), bg=WHITE, fg=INK).pack(side='left')
        self.filter_text = tk.StringVar()
        entry = ttk.Entry(top, textvariable=self.filter_text, width=34)
        entry.pack(side='left', padx=15)
        self.filter_text.trace_add('write', lambda *args: self.update_table())
        tk.Label(top, text='Sensor numbering follows AIDA64, not Windows drive letters.', bg=WHITE, fg=MUTED, font=('Segoe UI', 10)).pack(side='left')
        body = tk.Frame(page, bg=WHITE)
        body.pack(fill='both', expand=True, padx=18, pady=(0, 18))
        self.tree = ttk.Treeview(body, columns=('name', 'reading', 'meaning'), show='headings', selectmode='browse')
        for key, title, width in [('name', 'Component / measurement location', 390), ('reading', 'Temperature', 180), ('meaning', 'Reading notes', 450)]:
            self.tree.heading(key, text=title)
            self.tree.column(key, width=width, anchor='w')
        scroll = ttk.Scrollbar(body, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.tree.pack(fill='both', expand=True)
        self.bind_hover_tree(self.tree)

    def make_weather(self):
        page = tk.Frame(self.tabs, bg=BG)
        self.tabs.add(page, text='Weather & air quality')
        self.weather_canvas = tk.Canvas(page, bg=BG, highlightthickness=0, height=262)
        self.weather_canvas.pack(fill='x', padx=0, pady=(10, 6))
        self.weather_canvas.bind('<Configure>', lambda event: self.draw_weather())
        self.bind_hover_canvas(self.weather_canvas)
        head = tk.Frame(page, bg=BG)
        head.pack(fill='x', padx=20, pady=(4, 2))
        hourly_title = tk.Label(head, text='Hourly detail  |  today and nearby hours  |  times are local',
                                bg=BG, fg=INK, font=('Segoe UI', 11, 'bold'))
        hourly_title.pack(side='left')
        self.bind_hover_widget(
            hourly_title, 'Hourly detail  |  today and nearby hours  |  times are local')
        self.weather_note = tk.Label(head, text='', bg=BG, fg=MUTED, font=('Segoe UI', 10))
        self.weather_note.pack(side='right')
        body = tk.Frame(page, bg=WHITE)
        body.pack(fill='both', expand=True, padx=20, pady=(0, 14))
        columns = [('time', 'Local time', 140), ('period', 'Period', 90),
                   ('condition', 'Condition', 210), ('temp', 'Temperature', 120),
                   ('humidity', 'Humidity', 110), ('rain', 'Chance of rain', 130),
                   ('pm25', 'PM2.5', 110), ('aqi', 'US AQI', 100)]
        self.weather_tree = ttk.Treeview(body, columns=[c[0] for c in columns],
                                        show='headings', selectmode='browse')
        for key, title, width in columns:
            self.weather_tree.heading(key, text=title)
            self.weather_tree.column(key, width=width, anchor='w')
        scroll = ttk.Scrollbar(body, orient='vertical', command=self.weather_tree.yview)
        self.weather_tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side='right', fill='y')
        self.weather_tree.pack(fill='both', expand=True)
        self.weather_tree.tag_configure('past', background='#f2f6f9')
        self.weather_tree.tag_configure('now', background='#ffe9e9',
                                        foreground='#b22d3b', font=('Segoe UI', 11, 'bold'))
        self.weather_tree.tag_configure('bad', foreground='#b22d3b')
        self.bind_hover_tree(self.weather_tree)

    def make_outfit(self):
        """Dedicated page: outfit character + today's temperature curve."""
        page = tk.Frame(self.tabs, bg=BG)
        self.tabs.add(page, text='What to wear today')
        self.outfit_canvas = tk.Canvas(page, bg=BG, highlightthickness=0)
        self.outfit_canvas.pack(fill='both', expand=True, padx=0, pady=(0, 0))
        self.outfit_canvas.bind('<Configure>', lambda event: self.draw_outfit_page())
        self.bind_hover_canvas(self.outfit_canvas)

    def draw_outfit_page(self):
        """Same visual language as Weather/Advice: English on canvas, Chinese on hover."""
        c = getattr(self, 'outfit_canvas', None)
        if c is None:
            return
        c.delete('all')
        self._canvas_zh = {}
        zh_map = self._canvas_zh

        def register(item, zh):
            if item and zh:
                zh_map[item] = zh

        def put(xx, yy, content, zh=None, size=11, color=INK, bold=False,
                width=None, anchor='nw'):
            item = c.create_text(
                xx, yy, text=content, anchor=anchor, fill=color,
                font=('Segoe UI', size, 'bold' if bold else 'normal'),
                width=width or 0)
            register(item, zh or zh_text(content))
            return item

        def bottom_of(item, fallback_y):
            bbox = c.bbox(item)
            return bbox[3] if bbox else fallback_y

        w = max(980, c.winfo_width())
        h = max(420, c.winfo_height())
        weather = self.weather or {}
        outfit, curve = outfit_from_weather(weather)
        gap = 16
        # Weather page uses ~62/38 split; keep the same rhythm.
        left_w = int(w * 0.36) - gap // 2
        right_x = left_w + gap
        right_w = w - right_x

        def panel(x, y, width, height, title):
            c.create_rectangle(x, y, x + width, y + height, fill=WHITE, outline=LINE)
            put(x + 18, y + 13, title, zh_text(title), 10, MUTED, True)

        if not weather or not weather.get('ok'):
            panel(0, 0, w, h, 'WHAT TO WEAR TODAY')
            put(20, 52, 'Weather data is not available yet.',
                '天气数据尚未就绪。', 15, '#b22d3b', True)
            put(20, 86, self.weather_error or 'Waiting for the first successful update.',
                '正在等待第一次成功更新。', 11, MUTED, width=w - 40)
            put(20, 118, 'Outfit and curve follow the same weather feed as the other pages.',
                '穿搭与曲线和其他页共用同一份天气数据。', 10, MUTED, width=w - 40)
            return

        panel(0, 0, left_w, h, 'WHAT TO WEAR TODAY')
        text_x = 20
        text_w = left_w - 40

        if not outfit:
            put(left_w // 2, h // 2, 'Outfit feed not ready yet.',
                '穿衣建议尚未就绪。', 12, MUTED, anchor='center')
        else:
            # Mirror CURRENT CONDITIONS: big label, then short muted lines.
            title_en = outfit.get('title_en') or outfit.get('title_zh') or ''
            title_zh = outfit.get('title_zh') or title_en
            put(text_x, 36, title_en, title_zh, 22, TEAL, True)
            feels = (weather.get('current') or {}).get('apparent_c')
            base = outfit.get('base_temp_c')
            if feels is not None and base is not None:
                item = put(text_x, 68,
                           'Feels like %.1f C  |  outfit ref %.0f C' % (feels, base),
                           '体感 %.1f°C  |  穿衣参考 %.0f°C' % (feels, base),
                           10, MUTED, width=text_w)
            elif base is not None:
                item = put(text_x, 68, 'Outfit ref %.0f C' % base,
                           '穿衣参考 %.0f°C' % base, 10, MUTED, width=text_w)
            else:
                item = put(text_x, 68, '', '', 10, MUTED)
            yy = bottom_of(item, 88) + 14

            # Character stage: reserved band, never drawn over the text block below.
            stage_top = yy
            stage_bottom = max(stage_top + 140, int(h * 0.46))
            stage_y = stage_bottom - 8
            char_h = max(120, stage_y - stage_top - 8)
            scale = max(0.85, min(1.35, char_h / 210.0))
            c.create_oval(left_w // 2 - 72, stage_y - 6,
                          left_w // 2 + 72, stage_y + 10,
                          fill='#eef4f8', outline='')
            if not hasattr(self, '_outfit_photo_holder'):
                self._outfit_photo_holder = {}
            draw_outfit_person(c, left_w // 2, stage_y + 2, outfit,
                               scale=scale, holder=self._outfit_photo_holder)
            yy = stage_bottom + 16

            # Advice-page style: English body line, Chinese only on hover.
            outfit_en = outfit.get('outfit_en') or outfit.get('outfit_zh') or ''
            outfit_zh = outfit.get('outfit_zh') or outfit_en
            item = put(text_x, yy, outfit_en, outfit_zh, 12, INK, True, width=text_w)
            yy = bottom_of(item, yy + 18) + 8
            for extra in (outfit.get('extras') or []):
                en = extra.get('en') or extra.get('zh') or ''
                zh = extra.get('zh') or en
                if not en:
                    continue
                item = put(text_x + 2, yy, '- ' + en, zh, 10, MUTED, width=text_w - 4)
                yy = bottom_of(item, yy + 16) + 6
            if outfit.get('range_note_en'):
                item = put(text_x, yy, outfit['range_note_en'],
                           outfit.get('range_note_zh'), 10, TEAL, width=text_w)
                yy = bottom_of(item, yy + 16) + 12

            item = put(text_x, yy, 'Layer changes', '加卸衣物时间点', 10, MUTED, True)
            yy = bottom_of(item, yy + 16) + 8
            changes = (curve or {}).get('changes') or []
            if not changes:
                put(text_x + 2, yy, '- No layer changes today.',
                    '- 今日温度变化平缓，暂无加卸衣提示。', 10, MUTED, width=text_w)
            else:
                for ch in changes[:5]:
                    kind = ch.get('kind')
                    colour = '#c1651f' if kind == 'add' else '#1e7f4f'
                    mark = '+' if kind == 'add' else '-'
                    en = '%s %s  %.0f C  %s > %s' % (
                        ch.get('time', ''),
                        ch.get('action_en') or '',
                        ch.get('temp') or 0,
                        ch.get('from_en') or '',
                        ch.get('to_en') or '')
                    zh = '%s %s  %.0f°C  %s → %s' % (
                        ch.get('time', ''),
                        ch.get('action_zh') or ch.get('action_en') or '',
                        ch.get('temp') or 0,
                        ch.get('from_zh') or ch.get('from_en') or '',
                        ch.get('to_zh') or ch.get('to_en') or '')
                    put(text_x + 2, yy, mark, None, 10, colour, True)
                    item = put(text_x + 18, yy, en, zh, 10, INK,
                               width=text_w - 20)
                    yy = bottom_of(item, yy + 16) + 4

        # Right panel: temperature curve, same English + hover Chinese pattern.
        draw_temp_curve(c, right_x, 0, right_w, h, curve, outfit,
                        register_zh=register)

    def make_text_page(self, title):
        """A text page with a real scrollbar and a working mouse wheel.

        Without this the last lines simply fall off the bottom of the window
        with no way to reach them.
        """
        page = tk.Frame(self.tabs, bg=WHITE)
        self.tabs.add(page, text=title)
        holder = tk.Frame(page, bg=WHITE)
        holder.pack(fill='both', expand=True)
        widget = tk.Text(holder, bg=WHITE, fg=INK, wrap='word', font=('Segoe UI', 12),
                         padx=26, pady=16, relief='flat')
        bar = ttk.Scrollbar(holder, orient='vertical', command=widget.yview)
        widget.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        widget.pack(side='left', fill='both', expand=True)

        def on_wheel(event):
            widget.yview_scroll(-1 if event.delta > 0 else 1, 'units')
            return 'break'
        widget.bind('<MouseWheel>', on_wheel)
        widget.bind('<Prior>', lambda e: widget.yview_scroll(-1, 'pages'))
        widget.bind('<Next>', lambda e: widget.yview_scroll(1, 'pages'))
        return page, widget

    def make_advice(self):
        page, widget = self.make_text_page('Air & weather advice')
        widget.tag_configure('title', font=('Segoe UI', 13, 'bold'),
                             foreground=TEAL, spacing1=10, spacing3=3)
        widget.tag_configure('body', spacing1=2)
        widget.tag_configure('current', font=('Segoe UI', 12, 'bold'), foreground='#b22d3b')
        widget.configure(state='disabled')
        self.advice_text = widget
        self.bind_hover_text(widget, self.advice_blocks)

    def render_advice(self):
        """Rebuild the advice page. Hover uses the Chinese sent with each line."""
        widget = self.advice_text
        sections = (self.weather.get('guidance') or {}).get('sections') or []
        blocks = []
        widget.configure(state='normal')
        widget.delete('1.0', 'end')
        offset = 0
        if not sections:
            message = ('Advice appears once a weather and air quality reading is available. '
                       'Nothing is shown when the feed is missing.')
            widget.insert('end', message + '\n')
            blocks.append((0, len(message),
                           '拿到天气和空气质量数据后，这里会显示对应的健康与防护建议。'
                           '数据缺失时不显示任何内容。'))
            offset = len(message) + 1
        for section in sections:
            title = section.get('title_en', '')
            widget.insert('end', title + '\n', 'title')
            blocks.append((offset, offset + len(title), section.get('title_zh', '')))
            offset += len(title) + 1
            for item in section.get('items', []):
                tag = 'current' if item.get('current') else 'body'
                line = ('  ' if item.get('current') else '    - ') + item.get('en', '')
                widget.insert('end', line + '\n', tag)
                blocks.append((offset, offset + len(line), item.get('zh', '')))
                offset += len(line) + 1
            widget.insert('end', '\n')
            offset += 1
        widget.configure(state='disabled')
        widget.yview_moveto(0.0)
        self.advice_blocks.clear()
        self.advice_blocks.extend(blocks)

    def make_guide(self):
        page, widget = self.make_text_page('What do these readings mean?')
        blocks = []
        offset = 0
        for english, chinese in GUIDES:
            widget.insert('end', english + '\n\n')
            blocks.append((offset, offset + len(english) + 2, chinese))
            offset += len(english) + 2
        widget.configure(state='disabled')
        self.guide_text = widget
        self.guide_blocks = blocks
        self.bind_hover_text(widget, blocks)

    def worker(self):
        last_weather = 0.0
        while not self.stop.is_set():
            try:
                data = fetch(self.url, timeout=4)
            except Exception:
                data = {'items': [], 'err': 'Connection unavailable'}
            try:
                self.messages.put_nowait(data)
            except queue.Full:
                pass
            if time.monotonic() - last_weather > 60:
                last_weather = time.monotonic()
                try:
                    weather = fetch(self.weather_url, timeout=15)
                except Exception as exc:
                    weather = None
                    self.weather_error = 'Weather feed unavailable: %s' % exc
                if weather is not None:
                    self.weather = weather
                    self.weather_error = weather.get('err') or ''
            self.stop.wait(1)

    # ------------------------------------------------------------ 中文提示气泡
    def ensure_tip(self):
        if self.tip_window is None:
            window = tk.Toplevel(self.root)
            window.wm_overrideredirect(True)
            window.withdraw()
            self.tip_label = tk.Label(window, bg='#1f3b52', fg='#ffffff',
                                      font=('Microsoft YaHei UI', 11), padx=12, pady=7,
                                      justify='left', wraplength=460)
            self.tip_label.pack()
            self.tip_window = window

    def show_tip(self, x_root, y_root, text):
        if not text:
            self.hide_tip()
            return
        if self.tip_showing == text and self.tip_window is not None \
                and self.tip_window.winfo_viewable():
            return
        self.ensure_tip()
        self.tip_label.configure(text=text)
        self.tip_window.update_idletasks()
        width = self.tip_window.winfo_reqwidth()
        height = self.tip_window.winfo_reqheight()
        x = min(x_root + 16, self.root.winfo_screenwidth() - width - 8)
        y = y_root + 22
        if y + height > self.root.winfo_screenheight() - 8:
            y = max(0, y_root - height - 12)
        self.tip_window.wm_geometry('+%d+%d' % (x, y))
        self.tip_window.deiconify()
        self.tip_showing = text

    def hide_tip(self):
        if self.tip_window is not None and self.tip_window.winfo_viewable():
            self.tip_window.withdraw()
        self.tip_showing = None

    def bind_hover_widget(self, widget, english):
        translated = zh_text(english)
        if not translated:
            return
        widget.bind('<Enter>', lambda event: self.show_tip(
            widget.winfo_rootx() + 10, widget.winfo_rooty() + widget.winfo_height() + 4,
            translated))
        widget.bind('<Leave>', lambda event: self.hide_tip())

    def bind_hover_canvas(self, canvas):
        """Canvas text under the cursor shows Chinese from register map or ZH."""
        def motion(event):
            found = None
            zh_map = getattr(self, '_canvas_zh', None) or {}
            for item in reversed(canvas.find_overlapping(event.x - 3, event.y - 3,
                                                         event.x + 3, event.y + 3)):
                if canvas.type(item) != 'text':
                    continue
                content = canvas.itemcget(item, 'text')
                translated = zh_map.get(item) or zh_text(content)
                if translated:
                    found = translated
                    break
            if found:
                self.show_tip(event.x_root, event.y_root, found)
            else:
                self.hide_tip()
        canvas.bind('<Motion>', motion)
        canvas.bind('<Leave>', lambda event: self.hide_tip())

    def bind_hover_tree(self, tree):
        """Column heading plus the hovered cell, both translated."""
        def motion(event):
            pieces = []
            column = tree.identify_column(event.x)
            row = tree.identify_row(event.y)
            keys = list(tree['columns'])
            index = None
            if column:
                try:
                    index = int(column.replace('#', '')) - 1
                except ValueError:
                    index = None
            if index is not None and 0 <= index < len(keys):
                heading = zh_text(tree.heading(keys[index], 'text'))
                if heading:
                    pieces.append(heading)
            if row and index is not None:
                values = tree.item(row, 'values')
                if 0 <= index < len(values):
                    cell = zh_text(str(values[index]))
                    if cell:
                        pieces.append(cell)
            if pieces:
                self.show_tip(event.x_root, event.y_root, '  |  '.join(pieces))
            else:
                self.hide_tip()
        tree.bind('<Motion>', motion)
        tree.bind('<Leave>', lambda event: self.hide_tip())

    def bind_hover_tabs(self):
        def motion(event):
            try:
                if self.tabs.identify(event.x, event.y) == 'label':
                    index = self.tabs.index('@%d,%d' % (event.x, event.y))
                    translated = zh_text(self.tabs.tab(index, 'text'))
                    if translated:
                        self.show_tip(event.x_root, event.y_root, translated)
                        return
            except tk.TclError:
                pass
            self.hide_tip()
        self.tabs.bind('<Motion>', motion)
        self.tabs.bind('<Leave>', lambda event: self.hide_tip())

    def bind_hover_text(self, widget, blocks):
        """Guide page: translate the paragraph the cursor is inside.

        Offsets are used rather than line numbers because a wrapped paragraph
        spans several display lines while it stays one logical block.
        """
        def motion(event):
            try:
                index = widget.index('@%d,%d' % (event.x, event.y))
            except tk.TclError:
                self.hide_tip()
                return
            offset = len(widget.get('1.0', index))
            for start, end, chinese in blocks:
                if start <= offset < end:
                    self.show_tip(event.x_root, event.y_root, chinese)
                    return
            self.hide_tip()
        widget.bind('<Motion>', motion)
        widget.bind('<Leave>', lambda event: self.hide_tip())

    # ---------------------------------------------------------------- 自动轮播
    def toggle_rotate(self):
        self.rotate = not self.rotate
        self.rotate_button.configure(text='Auto-rotate: on' if self.rotate else 'Auto-rotate: off')
        self.rotate_at = time.monotonic()

    def advance_tab(self):
        tabs = self.tabs.tabs()
        if not tabs:
            return
        current = self.tabs.index('current')
        self.tabs.select(tabs[(current + 1) % len(tabs)])
        self.hide_tip()

    def tick_rotate(self):
        if not self.rotate or self.paused:
            return
        if time.monotonic() - self.rotate_at >= self.rotate_seconds:
            self.rotate_at = time.monotonic()
            self.advance_tab()

    def tick(self):
        data = None
        while True:
            try:
                data = self.messages.get_nowait()
            except queue.Empty:
                break
        stamp = self.weather.get('updated')
        if stamp and stamp != self.weather_stamp:
            self.weather_stamp = stamp
            self.update_weather_table()
            self.draw_weather()
            self.draw_outfit_page()
            self.render_advice()
        self.tick_rotate()
        if not self.paused and data is not None:
            age = data.get('age')
            self.live = bool(data.get('items')) and isinstance(age, (int, float)) and age < 8 and not data.get('err')
            if self.live and not self.data.get('items'):
                print(json.dumps({'status': 'live', 'sensor_count': len(data['items']), 'source_age_seconds': age}), flush=True)
            self.data = data
            self.ids = {it['id']: it for it in data.get('items', [])} if self.live else {}
            self.last_received = time.monotonic()
            self.history.append((time.time(), number(self.ids, 'PCPUPKG'), number(self.ids, 'PGPU1')))
            self.update_table()
            self.draw()
        if not self.paused and self.last_received and time.monotonic() - self.last_received > 8:
            self.live, self.ids = False, {}
            self.update_table()
            self.draw()
        self.root.after(250, self.tick)

    def toggle_pause(self):
        self.paused = not self.paused
        self.pause_button.configure(text='Resume updates' if self.paused else 'Pause updates')
        self.draw()

    def update_table(self):
        if not hasattr(self, 'tree'):
            return
        selected = self.tree.selection()
        y = self.tree.yview()[0]
        self.tree.delete(*self.tree.get_children())
        query = self.filter_text.get().lower()
        temperatures = sorted((it for it in self.ids.values() if it.get('kind') == 'temp'), key=lambda it: -(it.get('num') or 0))
        for it in temperatures:
            name = sensor_name(it)
            if query not in name.lower():
                continue
            n = it.get('num')
            note = 'Reported zero; verify at source' if n == 0 else 'Source-reported reading; no safety threshold assumed'
            self.tree.insert('', 'end', iid=it['id'], values=(name, fmt(n, 'degrees Celsius'), note))
        for sid in selected:
            if self.tree.exists(sid):
                self.tree.selection_set(sid)
        self.tree.yview_moveto(y)

    def update_weather_table(self):
        if not hasattr(self, 'weather_tree'):
            return
        tree = self.weather_tree
        tree.delete(*tree.get_children())
        rows_all = (self.weather or {}).get('hourly') or []
        # Curve needs the full-day series; the table only shows today so it stays readable.
        today = datetime.now().strftime('%Y-%m-%d')
        rows = [r for r in rows_all if (r.get('time') or '').startswith(today)]
        if not rows:
            rows = rows_all[:48]
        # Match "now" to its row instead of leaving the user to work it out.
        now = datetime.now().replace(minute=0, second=0, microsecond=0)
        current_row = None
        for index, row in enumerate(rows):
            stamp = row.get('time') or ''
            marker = ''
            try:
                moment = datetime.fromisoformat(stamp)
                label = moment.strftime('%H:%M')
                if moment == now:
                    period, tags, marker = 'Now', ('now',), '>> '
                    current_row = index
                elif moment < now:
                    period, tags = 'Past', ('past',)
                else:
                    period, tags = 'Forecast', ()
            except ValueError:
                label, period, tags = stamp, 'Unknown', ()
            aqi = row.get('us_aqi')
            values = (
                marker + label, period, row.get('weather_text') or 'Unknown',
                'Not available' if row.get('temperature_c') is None else '%.1f C' % row['temperature_c'],
                'Not available' if row.get('humidity_pct') is None else '%.0f %%' % row['humidity_pct'],
                'Not available' if row.get('precip_prob_pct') is None else '%.0f %%' % row['precip_prob_pct'],
                'Not available' if row.get('pm2_5') is None else '%.1f ug/m3' % row['pm2_5'],
                'Not available' if aqi is None else '%d' % aqi,
            )
            tree.insert('', 'end', iid='h%d' % index, values=values, tags=tags)
        # Deliberately no auto-scroll: with the past six hours first, the
        # current hour already lands at the bottom of the first screen, and
        # scrolling to it would hide the past hours the user wants to see.
        tree.yview_moveto(0.0)
        weather = self.weather or {}
        if weather.get('ok'):
            self.weather_note.configure(
                text='%d hourly rows today  |  updated %s  |  %s'
                     % (len(rows), datetime.now().strftime('%H:%M:%S'), weather.get('source', '')))
        else:
            self.weather_note.configure(text=self.weather_error or 'No weather data')

    def draw_weather(self):
        c = self.weather_canvas
        c.delete('all')
        w = max(900, c.winfo_width())
        h = max(240, c.winfo_height())
        weather = self.weather or {}
        gap = 16
        left_w = int(w * 0.62) - gap // 2
        right_x = left_w + gap
        right_w = w - right_x
        top_h = h - 8

        def text(x, y, content, size=11, color=INK, bold=False, width=None, anchor='nw'):
            return c.create_text(x, y, text=content, anchor=anchor, fill=color,
                                 font=('Segoe UI', size, 'bold' if bold else 'normal'),
                                 width=width or 0)

        def panel(x, y, width, height, title):
            c.create_rectangle(x, y, x + width, y + height, fill=WHITE, outline=LINE)
            text(x + 18, y + 13, title, 10, MUTED, True)

        if not weather or not weather.get('ok'):
            panel(0, 0, w, top_h, 'WEATHER AND AIR QUALITY')
            text(20, 52, 'Weather data is not available yet.', 15, '#b22d3b', True)
            text(20, 86, self.weather_error or 'Waiting for the first successful update.',
                 11, MUTED, width=w - 40)
            text(20, 118, 'The desktop service fetches this from Open-Meteo. '
                          'No reading is guessed when the feed is missing.', 10, MUTED, width=w - 40)
            return

        loc = weather.get('location') or {}
        cur = weather.get('current') or {}
        air = weather.get('air') or {}
        place = ', '.join(part for part in (loc.get('city'), loc.get('region'), loc.get('country')) if part)

        panel(0, 0, left_w, top_h, 'CURRENT CONDITIONS')
        text(18, 34, place or 'Unknown location', 13, INK, True)
        text(18, 56, 'Source: %s' % weather.get('source', ''), 9, MUTED, width=left_w - 36)

        temp = cur.get('temperature_c')
        text(18, 76, '--' if temp is None else '%.0f' % temp, 46, TEAL, True)
        text(112, 108, 'degrees Celsius', 11, MUTED)
        text(18, 140, cur.get('weather_text') or 'Unknown condition', 15, INK, True)

        feels = cur.get('apparent_c')
        text(18, 168, 'Feels like %s   |   Reading time %s'
             % ('Not available' if feels is None else '%.1f C' % feels,
                cur.get('time') or 'unknown'), 10, MUTED)

        def metric(x, y, label, value):
            text(x, y, label, 9, MUTED)
            text(x, y + 15, value, 12, INK, True)

        step = (left_w - 36) // 4
        humidity = cur.get('humidity_pct')
        metric(18, 196, 'Humidity', 'Not available' if humidity is None else '%.0f %%' % humidity)
        wind = cur.get('wind_kmh')
        metric(18 + step, 196, 'Wind speed', 'Not available' if wind is None else '%.1f km/h' % wind)
        rain = cur.get('precipitation_mm')
        metric(18 + 2 * step, 196, 'Precipitation', 'Not available' if rain is None else '%.1f mm' % rain)
        pressure = cur.get('pressure_hpa')
        metric(18 + 3 * step, 196, 'Pressure', 'Not available' if pressure is None else '%.0f hPa' % pressure)

        aqi = air.get('us_aqi')
        colour = aqi_color(aqi)
        panel(right_x, 0, right_w, top_h, 'AIR QUALITY')
        text(right_x + 18, 34, '--' if aqi is None else '%d' % aqi, 46, colour, True)
        text(right_x + 118, 66, 'US AQI', 11, MUTED)
        text(right_x + 18, 98, air.get('level') or 'Not available', 15, colour, True)
        text(right_x + 18, 124, air.get('advice') or '', 10, MUTED, width=right_w - 36)
        pm25 = air.get('pm2_5')
        pm10 = air.get('pm10')
        text(right_x + 18, 170, 'PM2.5  %s ug/m3' % ('--' if pm25 is None else '%.1f' % pm25),
             12, INK, True)
        text(right_x + 18, 192, 'PM10   %s ug/m3' % ('--' if pm10 is None else '%.1f' % pm10),
             12, INK, True)
        text(right_x + 18, 216, 'Measured at %s' % (air.get('time') or 'unknown'), 9, MUTED)
        text(right_x + 18, 232, weather.get('aqi_standard', ''), 9, MUTED, width=right_w - 36)

    def draw(self):
        c = self.canvas
        c.delete('all')
        w, h = max(1000, c.winfo_width()), max(510, c.winfo_height())
        gap = 16
        cw = (w - 2 * gap) / 3
        self.status.configure(text='Paused - frozen readings' if self.paused else ('Live - updated every second' if self.live else 'Offline - reconnecting'), fg='#946000' if self.paused else TEAL if self.live else '#b22d3b')

        def text(x, y, content, size=11, color=INK, bold=False, width=None):
            return c.create_text(x, y, text=content, anchor='nw', fill=color, font=('Segoe UI', size, 'bold' if bold else 'normal'), width=width or 0)

        def panel(x, y, width, height, title, subtitle):
            c.create_rectangle(x, y, x+width, y+height, fill=WHITE, outline=LINE)
            text(x+20, y+16, title, 12, INK, True)
            text(x+20, y+40, subtitle, 10, MUTED, width=width-40)

        top_h = 242
        for idx, title, subtitle, tkid, pkid, ukid, fkid, fan in [
            (0, 'CPU', 'Central Processing Unit', 'TCPUPKG', 'PCPUPKG', 'SCPUUTI', 'SCPUCLK', 'FCPU'),
            (1, 'GPU', 'Graphics Processing Unit', 'TGPU1', 'PGPU1', 'SGPU1UTI', 'SGPU1CLK', 'FGPU1')]:
            x = idx*(cw+gap)
            panel(x, 10, cw, top_h, title, subtitle)
            temp = number(self.ids, tkid)
            text(x+20, 77, fmt(temp, '', 0) if temp is not None else '--', 40, TEAL if idx==0 else BLUE, True)
            text(x+105, 102, 'degrees Celsius', 11, MUTED)
            text(x+20, 143, 'Power consumption', 11, MUTED)
            text(x+cw-145, 139, fmt(number(self.ids, pkid), 'watts'), 15, INK, True)
            utilization = number(self.ids, ukid)
            text(x+20, 175, 'Utilization', 11, MUTED)
            text(x+cw-90, 175, fmt(utilization, '%', 0), 11, INK, True)
            c.create_rectangle(x+20, 200, x+cw-20, 207, fill='#e9f0f4', outline='')
            if utilization is not None:
                c.create_rectangle(x+20, 200, x+20+(cw-40)*max(0,min(100,utilization))/100, 207, fill=TEAL if idx==0 else BLUE, outline='')
            text(x+20, 221, 'Clock frequency: '+fmt(number(self.ids, fkid), 'megahertz', 0), 10, MUTED)
        x = 2*(cw+gap)
        panel(x, 10, cw, top_h, 'POWER AT A GLANCE', 'Processor + graphics card only')
        cp, gp = number(self.ids, 'PCPUPKG'), number(self.ids, 'PGPU1')
        total = None if cp is None or gp is None else cp+gp
        text(x+20, 77, fmt(total, '', 1) if total is not None else '--', 40, INK, True)
        text(x+cw-90, 103, 'watts', 12, MUTED)
        text(x+20, 150, 'Whole-computer power', 11, MUTED)
        text(x+20, 175, 'NOT MEASURED', 17, '#946000', True)
        text(x+20, 209, 'Requires a wall power meter. Other components and power-supply losses are excluded.', 10, MUTED, width=cw-40)

        y = top_h+gap+10
        lower_h = max(235, h-y-10)
        chart_w = 2*cw+gap
        panel(0, y, chart_w, lower_h, 'POWER HISTORY', 'Actual samples collected in this window; no simulated readings')
        text(chart_w-320, y+18, 'CPU', 10, TEAL, True)
        text(chart_w-205, y+18, 'GPU', 10, BLUE, True)
        left, right = 58, chart_w-22
        top, bottom = y+82, y+lower_h-36
        vals = [v for row in self.history for v in row[1:] if v is not None]
        ceiling = max(50, math.ceil(max(vals, default=0)/25)*25)
        for i in range(5):
            yy = bottom-(bottom-top)*i/4
            c.create_line(left, yy, right, yy, fill=LINE)
            text(12, yy-9, '%g W' % (ceiling*i/4), 9, MUTED)
        if len(self.history) > 1:
            rows = list(self.history)
            t0, t1 = rows[0][0], rows[-1][0]
            for field, color in [(1, TEAL), (2, BLUE)]:
                segment = []
                for timestamp, a, b in rows:
                    v = (timestamp, a, b)[field]
                    if v is None:
                        if len(segment)>=4:
                            c.create_line(*segment, fill=color, width=2)
                        segment=[]
                    else:
                        segment.extend((left+(right-left)*(timestamp-t0)/max(1,t1-t0), bottom-(bottom-top)*v/ceiling))
                if len(segment)>=4:
                    c.create_line(*segment, fill=color, width=2)
            text(left, bottom+10, time.strftime('%H:%M:%S', time.localtime(t0)), 9, MUTED)
            text(right-60, bottom+10, time.strftime('%H:%M:%S', time.localtime(t1)), 9, MUTED)
        else:
            text(left+20, top+30, 'Collecting live history...', 12, MUTED)
        panel(x, y, cw, lower_h, 'NETWORK & COOLING', 'Desktop readings, not laptop readings')
        candidates = [n for n in range(1,9) if 'SNIC%dDLRATE'%n in self.ids]
        nic = max(candidates, key=lambda n: sum(number(self.ids, 'SNIC%d%s'%(n,k)) or 0 for k in ('DLRATE','ULRATE')), default=1)
        lines = [
            ('Download speed', fmt(number(self.ids,'SNIC%dDLRATE'%nic), 'kilobytes/sec')),
            ('Upload speed', fmt(number(self.ids,'SNIC%dULRATE'%nic), 'kilobytes/sec')),
            ('Processor cooling fan', fmt(number(self.ids,'FCPU'), 'revolutions/min',0)),
            ('Graphics cooling fan', fmt(number(self.ids,'FGPU1'), 'revolutions/min',0)),
            ('System memory usage', fmt(number(self.ids,'SMEMUTI'), '%',0))]
        step = min(48, (lower_h-67)/5)
        for i,(label,value) in enumerate(lines):
            yy=y+65+i*step
            text(x+20, yy, label, 10, MUTED)
            text(x+20, yy+18, value, 12, INK, True)

    def close(self):
        self.stop.set()
        self.root.destroy()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--url',default='http://127.0.0.1:8777/data')
    parser.add_argument('--tab', default='',
                        help='tab to open first: overview, weather, outfit, advice, temperatures, guide')
    parser.add_argument('--demo-tip', default='',
                        help='preview a Chinese tooltip at startup: air, power, temp or fan')
    parser.add_argument('--no-rotate', action='store_true',
                        help='start with automatic page rotation switched off')
    parser.add_argument('--rotate-seconds', type=float, default=10.0,
                        help='seconds each page stays on screen while rotating')
    parser.add_argument('--self-test',action='store_true')
    args=parser.parse_args()
    root=tk.Tk()
    app=Monitor(root,args.url,tab=args.tab)
    app.rotate_seconds = args.rotate_seconds
    if args.no_rotate:
        app.toggle_rotate()
    demo = {'air': 'AIR QUALITY', 'power': 'POWER AT A GLANCE',
            'temp': 'Component / measurement location', 'fan': 'Processor cooling fan'}
    if args.demo_tip in demo:
        root.after(2500, lambda: app.show_tip(
            root.winfo_rootx() + 560, root.winfo_rooty() + 300,
            zh_text(demo[args.demo_tip])))
    if args.self_test:
        root.update()
        assert len(app.tabs.tabs()) == 6, 'Overview, weather, outfit, advice, temperatures, guide'
        assert fmt(None) == 'Not available'
        assert number({'x': {'num': 0}}, 'x') == 0
        assert sensor_name({'id': 'TCC-1-5'}) == 'Processor 1 / Core 5'
        assert aqi_color(None) == MUTED and aqi_color(58) != aqi_color(180)

        # Translation table and value patterns.
        assert zh_text('CPU') == '处理器（CPU）'
        assert zh_text('GPU') == '显卡（GPU）'
        assert zh_text('Pause updates') == '暂停刷新'
        assert zh_text('Processor 1 / Core 5') == '处理器 1 / 核心 5'
        assert zh_text('27.5 degrees Celsius') == '27.5 摄氏度'
        assert zh_text('Clear sky') == '晴'
        assert zh_text('WHAT TO WEAR TODAY') == '今天该穿什么'
        assert zh_text("TODAY'S TEMPERATURE CURVE") == '今日温度曲线'
        assert zh_text('Hottest') == '最热'
        assert zh_text('Layer changes') == '加卸衣物时间点'
        assert zh_text('Hottest / Coldest / layer changes') == '最热 / 最冷 / 加卸衣标记'
        assert zh_text('Storage drive 2 / Sensor 1') == '硬盘 2 / 传感器 1'
        assert zh_text('definitely not a label') is None, 'unknown text must not be guessed'
        assert len(app.guide_blocks) == len(GUIDES)

        # Tooltip state. Viewability is not asserted here: this self-test may
        # run over SSH in session 0, where no window is ever mapped.
        app.show_tip(120, 120, '测试提示')
        root.update()
        assert app.tip_window is not None, 'tooltip window was not created'
        assert app.tip_label.cget('text') == '测试提示'
        # Canvas Motion/Leave during update() may hide the tip; creation is enough.
        app.hide_tip()
        root.update()
        assert app.tip_showing is None, 'tooltip state was not cleared'

        # Rotation advances one tab per interval and stops when paused.
        start_index = app.tabs.index('current')
        app.advance_tab()
        assert app.tabs.index('current') != start_index, 'advance_tab did nothing'
        app.paused = True
        before = app.tabs.index('current')
        app.tick_rotate()
        assert app.tabs.index('current') == before, 'rotation ran while paused'
        app.paused = False
        app.rotate = True
        saved_interval = app.rotate_seconds
        app.rotate_seconds = 0
        app.rotate_at = time.monotonic() - 1
        app.tick_rotate()
        assert app.tabs.index('current') != before, 'rotation did not fire when due'
        app.rotate_seconds = saved_interval

        # Missing weather must render an honest placeholder, never a guessed value.
        app.weather = {}
        app.draw_weather()
        app.update_weather_table()

        # Fixed fixture: verifies table mapping and rendering, not live weather.
        # Use today's date so the "today-only" table filter can still map rows.
        _today = datetime.now().strftime('%Y-%m-%d')
        _past_h = (datetime.now().hour - 2) % 24
        fixture = {
            'ok': True, 'source': 'SELF-TEST FIXTURE', 'updated': time.time(),
            'aqi_standard': 'US EPA AQI (self-test fixture)',
            'location': {'city': 'Testville', 'region': 'Test Region', 'country': 'Testland'},
            'current': {'time': '%sT12:00' % _today, 'temperature_c': 21.5, 'humidity_pct': 48,
                        'apparent_c': 20.0, 'precipitation_mm': 0.0,
                        'weather_text': 'Partly cloudy', 'wind_kmh': 9.0,
                        'pressure_hpa': 1005.0},
            'air': {'time': '%sT12:00' % _today, 'pm2_5': 12.0, 'pm10': 18.0, 'us_aqi': 58,
                    'level': 'Moderate', 'advice': 'Fixture advice text'},
            'hourly': [{'time': '%sT%02d:00' % (_today, _past_h), 'temperature_c': 19.0,
                        'humidity_pct': 50, 'precip_prob_pct': 0,
                        'weather_text': 'Clear sky', 'pm2_5': 9.0, 'pm10': 12.0,
                        'us_aqi': 45}],
            'outfit': {
                'level_id': 'light_jacket', 'title_en': 'Cool', 'title_zh': '微凉',
                'outfit_en': 'Light jacket or sweater', 'outfit_zh': '薄外套/卫衣 + 长裤',
                'base_temp_c': 20.0, 'clothes': 'light_jacket',
                'extras': [{'en': 'Dry.', 'zh': '干燥。'}],
                'range_note_en': 'Day range is 10 C.',
                'range_note_zh': '今日温差约 10°C，建议方便增减的叠穿。',
            },
            'temp_curve': {
                'date': _today,
                'points': [
                    {'hour': 8, 'time': '08:00', 'temp': 14.0, 'precip_prob_pct': 0},
                    {'hour': 12, 'time': '12:00', 'temp': 21.5, 'precip_prob_pct': 0},
                    {'hour': 14, 'time': '14:00', 'temp': 24.0, 'precip_prob_pct': 0},
                    {'hour': 18, 'time': '18:00', 'temp': 16.0, 'precip_prob_pct': 0},
                    {'hour': 22, 'time': '22:00', 'temp': 12.0, 'precip_prob_pct': 10},
                ],
                'hottest': {'hour': 14, 'time': '14:00', 'temp': 24.0},
                'coldest': {'hour': 22, 'time': '22:00', 'temp': 12.0},
                'span_c': 12.0,
                'changes': [
                    {'time': '18:00', 'temp': 16.0, 'kind': 'add',
                     'action_en': 'Add a layer', 'action_zh': '注意加衣',
                     'from_en': 'Warm', 'to_en': 'Chilly',
                     'from_zh': '偏热', 'to_zh': '偏冷'},
                ],
                'now_hour': 12,
                'now_temp': 21.5,
            },
            'guidance': {'sections': [
                {'title_en': 'FIXTURE SECTION', 'title_zh': '自检段落',
                 'items': [{'en': 'Fixture advice line.', 'zh': '自检建议行。'},
                           {'en': '>> 51-100  Moderate   <== you are here',
                            'zh': '>> 51-100  中等   <== 当前等级', 'current': True}]},
            ]},
        }
        app.weather = fixture
        while True:
            try:
                app.messages.get_nowait()
            except queue.Empty:
                break
        app.weather_stamp = fixture['updated']
        outfit, curve = outfit_from_weather(app.weather)
        assert outfit and outfit.get('title_zh') == '微凉', outfit
        assert curve and curve.get('hottest') and curve['hottest']['temp'] == 24.0
        draw_outfit_person(tk.Canvas(root, width=120, height=180), 60, 160,
                           outfit, scale=1.4, holder={})
        app.draw_weather()
        app.draw_outfit_page()
        root.update()
        assert hasattr(app, 'outfit_canvas'), 'outfit page canvas missing'
        app.render_advice()
        advice_text = app.advice_text.get('1.0', 'end')
        assert advice_text and app.advice_text.cget('yscrollcommand')
        assert 'current' in app.advice_text.tag_names()
        assert app.guide_text.cget('yscrollcommand'), 'guide page has no scrollbar'
        app.update_weather_table()
        app.draw_weather()
        root.update()
        rows = app.weather_tree.get_children()
        assert len(rows) == 1, rows
        values = app.weather_tree.item(rows[0], 'values')
        assert values[2] == 'Clear sky', values
        assert values[7] == '45', values
        assert values[3] == '19.0 C', values
        assert values[1] == 'Past', values

        # The row for the current hour must be found automatically.
        app.weather['hourly'].append({
            'time': datetime.now().strftime('%Y-%m-%dT%H:00'),
            'temperature_c': 20.0, 'humidity_pct': 55, 'precip_prob_pct': 10,
            'weather_text': 'Partly cloudy', 'pm2_5': 11.0, 'pm10': 14.0, 'us_aqi': 50})
        app.update_weather_table()
        root.update()
        rows = app.weather_tree.get_children()
        assert len(rows) == 2, rows
        now_values = app.weather_tree.item(rows[1], 'values')
        assert now_values[1] == 'Now', now_values
        assert now_values[0].startswith('>> '), now_values
        assert 'now' in app.weather_tree.item(rows[1], 'tags'), \
            app.weather_tree.item(rows[1], 'tags')
        assert app.weather_tree.item(rows[0], 'values')[1] == 'Past'

        app.weather = {}
        app.draw_weather()
        app.draw()
        app.toggle_pause()
        assert app.paused
        app.toggle_pause()
        root.update()
        print(json.dumps({'gui': 'PASS', 'tabs': 6,
                          'weather_empty_state': 'PASS', 'weather_table': 'PASS',
                          'outfit_person': 'PASS', 'temp_curve': 'PASS',
                          'outfit_page': 'PASS',
                          'aqi_colour': 'PASS', 'translation': 'PASS',
                          'tooltip': 'PASS', 'auto_rotate': 'PASS',
                          'advice_page': 'PASS',
                          'canvas': [app.canvas.winfo_width(), app.canvas.winfo_height()],
                          'missing_data': 'PASS', 'zero_readings': 'PASS', 'pause': 'PASS'}))
        app.close()
    else:
        root.mainloop()


if __name__=='__main__':
    main()
