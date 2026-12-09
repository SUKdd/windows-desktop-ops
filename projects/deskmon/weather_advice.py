# -*- coding: utf-8 -*-
"""Health and weather guidance derived from the current readings.

Every item carries both an English line and its Chinese translation, so the
laptop can show English and reveal Chinese on hover without a second lookup
table. Only guidance that applies to the current readings is returned; nothing
is shown for conditions that are not present.

Air quality bands follow the US EPA AQI scale, which is the scale the data
source reports. China publishes its own AQI on different breakpoints, so the
standard is always named rather than left implicit.
"""
from datetime import datetime

PM25_EXPLAINER = {
    'en': 'PM2.5 means particles smaller than 2.5 micrometres, about one '
          'thirtieth the width of a human hair. They pass the nose\'s filters, '
          'reach the lungs and can enter the bloodstream.',
    'zh': 'PM2.5 指直径小于 2.5 微米的颗粒物，约为头发丝直径的三十分之一。'
          '它们能穿过鼻腔的过滤，进入肺部，并可能进入血液。',
}

# upper bound, English level, Chinese level, effect lines, action lines
AIR_BANDS = [
    (50, 'Good', '优',
     [('Air pollution poses little or no risk.', '空气污染几乎没有风险。'),
      ('Air quality is satisfactory for outdoor activity.', '空气质量适合户外活动。')],
     [('Normal outdoor exercise and ventilation are fine.', '可以正常户外运动和开窗通风。')]),
    (100, 'Moderate', '中等',
     [('Air quality is acceptable, but a few pollutants may affect unusually '
       'sensitive people.', '空气质量可接受，但少数污染物可能影响异常敏感的人群。'),
      ('Unusually sensitive people may notice mild throat or eye irritation.',
       '异常敏感的人可能会感到轻微的咽喉或眼睛不适。')],
     [('Most people can keep normal outdoor activity.',
       '大多数人可以照常进行户外活动。'),
      ('Unusually sensitive people should shorten long or intense outdoor exertion.',
       '异常敏感的人应缩短长时间或高强度的户外活动。')]),
    (150, 'Unhealthy for sensitive groups', '对敏感人群不健康',
     [('Sensitive groups may feel effects; the general public is less likely to.',
       '敏感人群可能感到不适，一般公众受影响的可能性较小。'),
      ('People with asthma, heart or lung disease, older adults, children and '
       'pregnant women may notice coughing, throat irritation or shortness of breath.',
       '哮喘、心脏或肺部疾病患者、老年人、儿童和孕妇，可能出现咳嗽、咽喉不适或气短。'),
      ('Fine particles can aggravate existing heart and lung conditions.',
       '细颗粒物会加重已有的心脏和肺部疾病。')],
     [('Sensitive groups should reduce or reschedule outdoor exertion.',
       '敏感人群应减少或改期户外活动。'),
      ('Keep windows closed when outdoor air is dirtier than indoor air.',
       '当室外空气比室内脏时，关好窗户。'),
      ('A fitted N95 or KN95 filters fine particles well; cloth and surgical '
       'masks filter them poorly.',
       '贴合面部的 N95 或 KN95 口罩对细颗粒物过滤效果较好；布口罩和医用外科口罩效果较差。')]),
    (200, 'Unhealthy', '不健康',
     [('Everyone may begin to experience health effects.',
       '所有人都可能开始出现健康影响。'),
      ('Expect eye, nose and throat irritation, coughing, chest tightness and '
       'reduced lung function.', '可能出现眼、鼻、咽喉刺激、咳嗽、胸闷和肺功能下降。'),
      ('People with heart or lung disease may find their symptoms get worse.',
       '心脏或肺部疾病患者的症状可能加重。')],
     [('Reduce prolonged or heavy outdoor exertion; move exercise indoors.',
       '减少长时间或剧烈户外活动，把锻炼改到室内。'),
      ('Close windows and run an air purifier with a HEPA filter.',
       '关窗，并使用带 HEPA 滤网的空气净化器。'),
      ('Wear a fitted N95 or KN95 if you have to go outside.',
       '必须外出时佩戴贴合面部的 N95 或 KN95 口罩。'),
      ('Avoid exercising beside busy roads during rush hour.',
       '避免在高峰时段沿繁忙道路运动。')]),
    (300, 'Very unhealthy', '非常不健康',
     [('Health alert: everyone may experience more serious health effects.',
       '健康警报：所有人都可能出现更严重的健康影响。'),
      ('The whole population is likely to be affected, not only sensitive groups.',
       '受影响的不只是敏感人群，而是整个人群。'),
      ('The risk of aggravated heart and lung disease rises sharply.',
       '心脏和肺部疾病急性加重的风险明显上升。')],
     [('Avoid outdoor exertion; stay indoors with windows closed.',
       '避免户外活动，留在室内并关好窗户。'),
      ('Run a HEPA air purifier and keep indoor air clean: no smoking, less frying.',
       '使用 HEPA 净化器并保持室内空气清洁：不要吸烟，减少煎炸。'),
      ('Wear a fitted N95 or KN95 if going outside is unavoidable.',
       '确实需要外出时，佩戴贴合面部的 N95 或 KN95 口罩。'),
      ('People with heart or lung disease should follow their doctor\'s plan and '
       'seek care if symptoms worsen.',
       '心脏或肺部疾病患者应遵循医嘱，症状加重时及时就医。')]),
    (10 ** 9, 'Hazardous', '危险',
     [('Emergency conditions: the entire population is likely to be affected.',
       '紧急状况：整个人群都可能受到影响。'),
      ('Serious aggravation of heart and lung disease is likely, and emergency '
       'visits rise measurably.', '心脏和肺部疾病很可能严重加重，急诊就诊量明显上升。')],
     [('Stay indoors and keep windows closed; seal obvious draughts.',
       '留在室内、关好窗户，封住明显的漏风处。'),
      ('Run a HEPA air purifier continuously.',
       '持续开启 HEPA 空气净化器。'),
      ('Avoid all outdoor exertion. Wear a fitted N95 or KN95 if you must go out.',
       '避免一切户外体力活动。必须外出时佩戴贴合面部的 N95 或 KN95 口罩。'),
      ('Seek medical help for chest pain, severe breathlessness or palpitations.',
       '若出现胸痛、严重气短或心悸，请及时就医。')]),
]

AQI_SCALE = [
    ('0-50', 'Good', '优'),
    ('51-100', 'Moderate', '中等'),
    ('101-150', 'Unhealthy for sensitive groups', '对敏感人群不健康'),
    ('151-200', 'Unhealthy', '不健康'),
    ('201-300', 'Very unhealthy', '非常不健康'),
    ('301+', 'Hazardous', '危险'),
]

# WMO weather codes to practical advice.
WEATHER_TIPS = {
    0: ([('Clear skies and no rain expected.', '晴空，无降雨。')]),
    1: ([('Mostly clear, generally comfortable.', '以晴为主，总体舒适。')]),
    2: ([('Partly cloudy and generally comfortable.', '局部多云，总体舒适。')]),
    3: ([('Overcast, but ultraviolet light still passes through cloud.',
          '阴天，但紫外线仍能穿透云层。')]),
    45: ([('Low visibility: drive slowly, use fog lights and keep a longer gap.',
           '能见度低：减速慢行，开雾灯，加大车距。'),
          ('Wear bright or reflective clothing if walking or cycling.',
           '步行或骑行时穿亮色或反光衣物。')]),
    48: ([('Rime fog can leave a slippery film on roads and pavements.',
           '雾凇可能在路面和人行道上留下一层薄冰。'),
          ('Low visibility: drive slowly and use fog lights.',
           '能见度低：减速慢行并开启雾灯。')]),
    51: ([('Roads turn slippery in the first minutes of rain, before oil washes away.',
           '刚开始下雨的前几分钟路面最滑，油污还没被冲走。')]),
    53: ([('Take an umbrella; the ground will be damp and slippery.',
           '带把伞，地面会潮湿发滑。')]),
    55: ([('Dense drizzle reduces visibility and makes surfaces slippery.',
           '毛毛雨较密，能见度下降且路面湿滑。')]),
    56: ([('Freezing drizzle: pavements can be icy even when they look wet.',
           '冻毛毛雨：人行道看着是湿的，实际可能已经结冰。')]),
    57: ([('Freezing drizzle: icy surfaces, allow longer braking distance.',
           '冻毛毛雨：路面结冰，请延长刹车距离。')]),
    61: ([('Take an umbrella and wear shoes with grip.',
           '带伞，穿防滑的鞋。')]),
    63: ([('Moderate rain: allow more time to travel and watch for spray from traffic.',
           '中雨：出行多留时间，注意车辆溅起的水花。')]),
    65: ([('Heavy rain can flood underpasses and low-lying roads.',
           '大雨可能让地下通道和低洼路段积水。'),
          ('Do not drive through standing water of unknown depth.',
           '不要驶过深度不明的积水。')]),
    66: ([('Freezing rain: black ice risk, avoid sudden braking or turning.',
           '冻雨：有暗冰风险，避免急刹和急打方向。')]),
    67: ([('Heavy freezing rain: consider postponing travel.',
           '强冻雨：建议推迟出行。')]),
    71: ([('Light snow: surfaces may be slippery; walk with short steps.',
           '小雪：路面可能打滑，走路步幅小一些。')]),
    73: ([('Moderate snow: keep warm and dry, and allow extra travel time.',
           '中雪：注意保暖防潮，出行多留时间。')]),
    75: ([('Heavy snow: travel may be disrupted; avoid unnecessary journeys.',
           '大雪：交通可能受阻，非必要不外出。')]),
    77: ([('Snow grains make surfaces slippery without much depth.',
           '米雪不厚，但会让路面发滑。')]),
    80: ([('Showers start and stop suddenly; keep an umbrella with you.',
           '阵雨说来就来，随身带伞。')]),
    81: ([('Moderate showers: surfaces become slippery quickly.',
           '中阵雨：路面很快变滑。')]),
    82: ([('Violent showers: avoid low-lying roads and open ground.',
           '强阵雨：避开低洼路段和空旷地带。')]),
    85: ([('Snow showers can reduce visibility quickly.',
           '阵雪可能让能见度迅速下降。')]),
    86: ([('Heavy snow showers: take care driving and keep warm.',
           '强阵雪：谨慎驾驶，注意保暖。')]),
    95: ([('Stay away from tall trees, poles, open ground and water.',
           '远离高大树木、电线杆、空旷地带和水面。'),
          ('Move indoors and unplug sensitive electronics.',
           '进入室内，拔掉敏感电器的插头。')]),
    96: ([('Thunderstorm with hail: stay indoors and shelter vehicles if you can.',
           '雷暴伴冰雹：尽量留在室内，有条件把车停进遮蔽处。')]),
    99: ([('Severe thunderstorm with large hail: do not go outside.',
           '强雷暴伴大冰雹：不要外出。')]),
}

WIND_TIPS = [
    (40, [('Strong wind: secure loose items and take care on bridges and open ground.',
           '大风：固定好易被吹动的物品，在桥梁和空旷地带注意安全。')]),
    (25, [('Breezy: cycling and walking on exposed ground feel noticeably harder.',
           '风较大：骑行和在空旷处行走会明显吃力。')]),
]
UV_TIPS = [
    (8, [('UV index very high: avoid direct sun between 10:00 and 16:00, use SPF 50+.',
          '紫外线指数很高：10:00 至 16:00 避免直晒，使用 SPF 50+ 防晒。')]),
    (6, [('UV index high: sunscreen, a hat and sunglasses are recommended.',
          '紫外线指数较高：建议涂防晒、戴帽子和太阳镜。')]),
]
HEAT_TIPS = [
    (33, [('High temperature: drink water often, avoid strenuous work at midday and '
           'watch for heat stroke.',
           '高温：勤喝水，避免正午重体力活动，警惕中暑。')]),
    (28, [('Warm: take breaks in the shade when working outdoors.',
           '偏热：户外作业时到阴凉处休息。')]),
]
COLD_TIPS = [
    (0, [('Freezing: exposed skin can be frostbitten; wear gloves and a hat.',
          '严寒：暴露的皮肤可能冻伤，戴手套和帽子。')]),
    (5, [('Cold: dress in layers and keep hands and ears covered.',
          '寒冷：分层穿衣，护好手和耳朵。')]),
]


def aqi_band_index(aqi):
    """Which row of the published scale the current reading falls into."""
    for index, (limit, _level, _zh, _effects, _actions) in enumerate(AIR_BANDS):
        if aqi <= limit:
            return index
    return len(AIR_BANDS) - 1


def _fmt(value, digits=0):
    if value is None:
        return None
    return ('%.*f' % (digits, value)).rstrip('0').rstrip('.') if digits else '%g' % value


def air_guidance(aqi, pm25=None):
    """Level, health effects and protective actions for the current AQI."""
    if aqi is None:
        return None
    for limit, level_en, level_zh, effects, actions in AIR_BANDS:
        if aqi <= limit:
            break
    items = []
    if pm25 is not None:
        items.append({
            'en': 'Current fine-particle level: PM2.5 %s ug/m3 (US AQI %d).'
                  % (_fmt(pm25, 1), aqi),
            'zh': '当前细颗粒物水平：PM2.5 %s 微克/立方米（美国 AQI %d）。'
                  % (_fmt(pm25, 1), aqi),
        })
    items.append({
        'en': 'Level: %s.' % level_en,
        'zh': '等级：%s。' % level_zh,
    })
    items += [{'en': en, 'zh': zh} for en, zh in effects]
    return {
        'level_en': level_en,
        'level_zh': level_zh,
        'items': items,
        'actions': [{'en': en, 'zh': zh} for en, zh in actions],
    }


# Sun advice only makes sense when the ultraviolet index actually warrants it,
# so clear-sky tips are chosen from the measured UV rather than assumed.
SUN_TIPS = {
    'high': [('Strong sunlight: use sunscreen (SPF 30 or higher), a hat and sunglasses.',
              '阳光强：使用 SPF 30 以上防晒霜，戴帽子和太阳镜。'),
             ('Drink water regularly; heat exhaustion comes on faster in direct sun.',
              '及时补水，直晒环境下更容易中暑。')],
    'mid': [('Daytime ultraviolet is moderate: a hat and sunscreen still help.',
             '白天紫外线中等：戴帽子、涂防晒仍有帮助。')],
    'low': [('Ultraviolet is low right now, so sun protection is not a priority.',
             '当前紫外线很弱，不必特意防晒。')],
}
SUNNY_CODES = (0, 1, 2)


def sun_tips(uv_index, is_day=1):
    if not is_day:
        return [('It is night time: no ultraviolet exposure.',
                 '现在是夜间，没有紫外线照射。')]
    if uv_index is None:
        return SUN_TIPS['mid']
    if uv_index >= 6:
        return SUN_TIPS['high']
    if uv_index >= 3:
        return SUN_TIPS['mid']
    return SUN_TIPS['low']


def weather_guidance(code, current=None):
    """Practical advice for the current weather condition."""
    if code is None:
        return []
    current = current or {}
    if code in SUNNY_CODES:
        pairs = sun_tips(current.get('uv_index'), current.get('is_day', 1))
        pairs = pairs + WEATHER_TIPS[code]
    elif code in WEATHER_TIPS:
        pairs = WEATHER_TIPS[code]
    else:
        return []
    return [{'en': en, 'zh': zh} for en, zh in pairs]


def derived_alerts(current, hourly):
    """Warnings that come from the numbers rather than the weather code."""
    alerts = []

    def add(pairs):
        alerts.extend({'en': en, 'zh': zh} for en, zh in pairs)

    wind = current.get('wind_kmh')
    if wind is not None:
        for limit, tips in WIND_TIPS:
            if wind >= limit:
                add(tips)
                break

    uv = current.get('uv_index')
    if uv is not None:
        for limit, tips in UV_TIPS:
            if uv >= limit:
                add(tips)
                break

    temp = current.get('temperature_c')
    if temp is not None:
        for limit, tips in HEAT_TIPS:
            if temp >= limit:
                add(tips)
                break
        for limit, tips in COLD_TIPS:
            if temp <= limit:
                add(tips)
                break

    humidity = current.get('humidity_pct')
    if humidity is not None:
        if humidity <= 30:
            add([('Dry air: throat and skin dry out; drink water and consider a humidifier.',
                  '空气干燥：咽喉和皮肤容易干燥，多喝水，可以考虑加湿器。')])
        elif humidity >= 85:
            add([('Very humid: mould and dust mites thrive, so ventilate when outdoor air is clean.',
                  '湿度很高：霉菌和尘螨容易滋生，趁室外空气干净时通风。')])

    apparent = current.get('apparent_c')
    if temp is not None and apparent is not None:
        if apparent - temp >= 5:
            add([('It feels much warmer than the measured air temperature; humidity is '
                  'reducing how well sweating cools you.',
                  '体感明显高于实测气温，湿度让出汗降温的效率变差。')])
        elif temp - apparent >= 5:
            add([('It feels much colder than the measured air temperature; wind is '
                  'carrying heat away faster.',
                  '体感明显低于实测气温，风加快了体表散热。')])

    if hourly:
        upcoming = [row for row in hourly if row.get('time', '') >= datetime.now().strftime('%Y-%m-%dT%H')][:6]
        chances = [row.get('precip_prob_pct') for row in upcoming if row.get('precip_prob_pct') is not None]
        if chances and max(chances) >= 60:
            add([('Rain is likely within the next six hours: take an umbrella.',
                  '未来六小时内很可能下雨，记得带伞。')])
        now_pm = current.get('pm2_5')
        later = [row.get('pm2_5') for row in upcoming[1:4] if row.get('pm2_5') is not None]
        if now_pm is not None and later and max(later) >= now_pm * 1.5 and max(later) >= 35:
            add([('PM2.5 is forecast to rise noticeably within a few hours; plan outdoor '
                  'activity earlier if you can.',
                  '未来几小时 PM2.5 预计明显上升，条件允许的话把户外活动提前。')])
    return alerts


# Outfit bands: upper feels-like bound in °C, id, EN/zh title, EN/zh outfit,
# drawing key for the on-screen character.
OUTFIT_BANDS = [
    (5, 'freezing', 'Freezing', '严寒',
     'Heavy down jacket, thermal base layer, hat and gloves',
     '厚羽绒服 + 保暖内衣 + 帽子手套', 'winter'),
    (10, 'cold', 'Cold', '寒冷',
     'Thick coat or down jacket, sweater underneath',
     '厚外套/羽绒服 + 毛衣', 'coat'),
    (16, 'chilly', 'Chilly', '偏冷',
     'Jacket or medium coat, long sleeves',
     '夹克/风衣 + 长袖', 'jacket'),
    (20, 'cool', 'Cool', '微凉',
     'Light jacket or sweater, long trousers',
     '薄外套/卫衣 + 长裤', 'light_jacket'),
    (24, 'mild', 'Mild', '舒适',
     'Long-sleeve shirt, comfortable trousers',
     '长袖上衣 + 长裤', 'long_sleeve'),
    (28, 'warm', 'Warm', '偏热',
     'T-shirt and light trousers or shorts',
     '短袖T恤 + 薄长裤或短裤', 'tshirt'),
    (10 ** 9, 'hot', 'Hot', '炎热',
     'Breathable short sleeves, drink water often',
     '透气短袖/短裤，注意补水', 'hot'),
]


def _outfit_band_index(temp):
    if temp is None:
        return None
    for index, (limit, *_rest) in enumerate(OUTFIT_BANDS):
        if temp <= limit:
            return index
    return len(OUTFIT_BANDS) - 1


def outfit_recommendation(current=None, hourly=None):
    """Clothes for today, plus the little-person drawing key."""
    current = current or {}
    feels = current.get('apparent_c')
    temp = current.get('temperature_c')
    base = feels if feels is not None else temp
    if base is None and hourly:
        today = datetime.now().strftime('%Y-%m-%d')
        todays = [r.get('temperature_c') for r in hourly
                  if (r.get('time') or '').startswith(today)
                  and r.get('temperature_c') is not None]
        if todays:
            base = sum(todays) / len(todays)
    index = _outfit_band_index(base)
    if index is None:
        return None
    limit, key_id, title_en, title_zh, outfit_en, outfit_zh, clothes = OUTFIT_BANDS[index]

    extras_en, extras_zh = [], []
    code = current.get('weather_code')
    rain_codes = set(range(51, 68)) | set(range(80, 83)) | {95, 96, 99}
    if code in rain_codes or (current.get('precipitation_mm') or 0) >= 0.2:
        extras_en.append('Carry an umbrella; a water-resistant outer layer helps.')
        extras_zh.append('带伞，有条件穿防水外层。')
        clothes = clothes + '+umbrella'
    snow_codes = {71, 73, 75, 77, 85, 86}
    if code in snow_codes:
        extras_en.append('Snow: waterproof shoes and keep hands warm.')
        extras_zh.append('有雪：穿防水鞋，注意手部保暖。')
    wind = current.get('wind_kmh')
    if wind is not None and wind >= 25:
        extras_en.append('Windy: an outer layer that blocks wind helps more than bulk.')
        extras_zh.append('风较大：防风外层比单纯加厚更管用。')
    humidity = current.get('humidity_pct')
    if base is not None and base >= 24 and humidity is not None and humidity >= 70:
        extras_en.append('Humid heat: choose breathable fabrics over heavy cotton.')
        extras_zh.append('闷热：选透气面料，少穿厚重纯棉。')

    summary_en = outfit_en
    summary_zh = outfit_zh
    if extras_en:
        summary_en = outfit_en + ' ' + ' '.join(extras_en)
        summary_zh = outfit_zh + ' ' + ' '.join(extras_zh)

    curve = temperature_curve(hourly)
    range_note_en = None
    range_note_zh = None
    if curve and curve.get('hottest') and curve.get('coldest'):
        span = curve['hottest']['temp'] - curve['coldest']['temp']
        if span >= 8:
            range_note_en = (
                'Day range is %.0f C (%s %.0f C → %s %.0f C); '
                'dress so you can shed or add a layer.'
                % (span, curve['coldest']['time'], curve['coldest']['temp'],
                   curve['hottest']['time'], curve['hottest']['temp']))
            range_note_zh = (
                '今日温差约 %.0f°C（%s 最低 %.0f°C → %s 最高 %.0f°C），'
                '建议方便增减的叠穿。'
                % (span, curve['coldest']['time'], curve['coldest']['temp'],
                   curve['hottest']['time'], curve['hottest']['temp']))

    return {
        'level_id': key_id,
        'title_en': title_en,
        'title_zh': title_zh,
        'outfit_en': summary_en,
        'outfit_zh': summary_zh,
        'base_temp_c': base,
        'clothes': clothes,
        'extras': [{'en': en, 'zh': zh} for en, zh in zip(extras_en, extras_zh)],
        'range_note_en': range_note_en,
        'range_note_zh': range_note_zh,
        'curve': curve,
    }


def temperature_curve(hourly, now=None):
    """Today's hourly curve, peaks, and clothing add/shed moments."""
    if not hourly:
        return None
    now = now or datetime.now()
    today = now.strftime('%Y-%m-%d')
    points = []
    for row in hourly:
        stamp = row.get('time') or ''
        if not stamp.startswith(today):
            continue
        temp = row.get('temperature_c')
        if temp is None:
            continue
        try:
            hour = int(stamp[11:13])
            label = stamp[11:16]
        except (ValueError, IndexError):
            continue
        points.append({'hour': hour, 'time': label, 'temp': float(temp),
                       'precip_prob_pct': row.get('precip_prob_pct')})
    if len(points) < 2:
        return None
    points.sort(key=lambda p: p['hour'])
    hottest = max(points, key=lambda p: p['temp'])
    coldest = min(points, key=lambda p: p['temp'])
    changes = []
    prev_index = None
    for point in points:
        index = _outfit_band_index(point['temp'])
        if prev_index is not None and index is not None and index != prev_index:
            if index < prev_index:
                action_en, action_zh = 'Add a layer', '注意加衣'
                kind = 'add'
            else:
                action_en, action_zh = 'You can shed a layer', '可减少衣物'
                kind = 'shed'
            changes.append({
                'time': point['time'],
                'temp': point['temp'],
                'kind': kind,
                'action_en': action_en,
                'action_zh': action_zh,
                'from_en': OUTFIT_BANDS[prev_index][2],
                'to_en': OUTFIT_BANDS[index][2],
                'from_zh': OUTFIT_BANDS[prev_index][3],
                'to_zh': OUTFIT_BANDS[index][3],
            })
        if index is not None:
            prev_index = index
    now_hour = now.hour
    return {
        'date': today,
        'points': points,
        'hottest': hottest,
        'coldest': coldest,
        'span_c': hottest['temp'] - coldest['temp'],
        'changes': changes,
        'now_hour': now_hour,
        'now_temp': next((p['temp'] for p in points if p['hour'] == now_hour), None),
    }


def build(current, air, hourly):
    """Assemble the guidance payload served to the laptop."""
    sections = []

    outfit = outfit_recommendation(current, hourly)
    if outfit:
        items = [{
            'en': 'Today: %s — %s' % (outfit['title_en'], outfit['outfit_en']),
            'zh': '今日：%s — %s' % (outfit['title_zh'], outfit['outfit_zh']),
        }]
        if outfit.get('range_note_en'):
            items.append({'en': outfit['range_note_en'], 'zh': outfit['range_note_zh']})
        curve = outfit.get('curve') or {}
        if curve.get('hottest'):
            items.append({
                'en': 'Hottest around %s (%.0f C).' % (
                    curve['hottest']['time'], curve['hottest']['temp']),
                'zh': '大约 %s 最热（%.0f°C）。' % (
                    curve['hottest']['time'], curve['hottest']['temp']),
            })
        if curve.get('coldest'):
            items.append({
                'en': 'Coolest around %s (%.0f C).' % (
                    curve['coldest']['time'], curve['coldest']['temp']),
                'zh': '大约 %s 最冷（%.0f°C）。' % (
                    curve['coldest']['time'], curve['coldest']['temp']),
            })
        for change in (curve.get('changes') or []):
            items.append({
                'en': '%s %s: %.0f C, %s → %s.' % (
                    change['time'], change['action_en'], change['temp'],
                    change['from_en'], change['to_en']),
                'zh': '%s %s：%.0f°C，%s → %s。' % (
                    change['time'], change['action_zh'], change['temp'],
                    change['from_zh'], change['to_zh']),
            })
        sections.append({
            'title_en': 'WHAT TO WEAR TODAY',
            'title_zh': '今天该穿什么',
            'items': items,
        })

    aqi = (air or {}).get('us_aqi')
    guidance = air_guidance(aqi, (air or {}).get('pm2_5'))
    if guidance:
        sections.append({
            'title_en': 'AIR QUALITY — YOUR CURRENT LEVEL AND WHAT TO DO',
            'title_zh': '空气质量 — 你当前的等级与应对',
            'items': guidance['items'] + guidance['actions'],
        })
        # Mark the band the current reading falls into, so the scale does not
        # have to be matched up by eye.
        current_index = aqi_band_index(aqi)
        scale = []
        for index, (rng, level, level_zh) in enumerate(AQI_SCALE):
            here = index == current_index
            scale.append({
                'en': ('>> ' if here else '   ') + '%s  %s' % (rng, level)
                      + ('   <== you are here' if here else ''),
                'zh': ('>> ' if here else '   ') + '%s  %s' % (rng, level_zh)
                      + ('   <== 当前等级' if here else ''),
                'current': here,
            })
        sections.append({
            'title_en': 'AQI SCALE REFERENCE (US EPA)',
            'title_zh': 'AQI 等级对照表（美国 EPA）',
            'items': scale,
        })

    weather_items = weather_guidance((current or {}).get('weather_code'), current)
    if weather_items:
        sections.append({
            'title_en': 'WEATHER — CURRENT CONDITION',
            'title_zh': '天气 — 当前状况',
            'items': weather_items,
        })

    alerts = derived_alerts(current or {}, hourly or [])
    if alerts:
        sections.append({
            'title_en': 'ALERTS FROM THE CURRENT NUMBERS',
            'title_zh': '当前数值触发的提醒',
            'items': alerts,
        })

    sections.append({
        'title_en': 'WHY PARTICLES MATTER',
        'title_zh': '为什么颗粒物值得关注',
        'items': [PM25_EXPLAINER],
    })
    return {'sections': sections}
