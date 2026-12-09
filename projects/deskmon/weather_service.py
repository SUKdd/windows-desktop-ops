# -*- coding: utf-8 -*-
"""Weather and air quality for the desktop's own location.

Data source: Open-Meteo (free, no API key). Location: ip-api.com, direct
connection only - the local proxy exits in a different city and would report
the wrong place. Every fetch bypasses the proxy on purpose.

Read-only. Serves data to the laptop through the existing DeskMon service.
"""
import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import weather_advice

HERE = Path(__file__).resolve().parent
CONFIG = HERE / 'weather_config.json'
CACHE = HERE / 'weather_cache.json'

GEO_URL = ('http://ip-api.com/json/'
           '?fields=status,country,regionName,city,lat,lon,timezone')
FORECAST_URL = (
    'https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}'
    '&current=temperature_2m,relative_humidity_2m,apparent_temperature,'
    'precipitation,weather_code,wind_speed_10m,surface_pressure,is_day,uv_index'
    '&hourly=temperature_2m,relative_humidity_2m,precipitation_probability,weather_code'
    '&timezone=auto&past_hours=12&forecast_days=1')
AIR_URL = (
    'https://air-quality-api.open-meteo.com/v1/air-quality'
    '?latitude={lat}&longitude={lon}'
    '&current=pm2_5,pm10,us_aqi,european_aqi,nitrogen_dioxide,'
    'sulphur_dioxide,ozone,carbon_monoxide'
    '&hourly=pm2_5,pm10,us_aqi'
    '&timezone=auto&past_hours=12&forecast_days=1')

REFRESH_SECONDS = 300
LOCATION_TTL = 86400

# WMO weather interpretation codes, as documented by Open-Meteo.
WEATHER_CODES = {
    0: 'Clear sky', 1: 'Mainly clear', 2: 'Partly cloudy', 3: 'Overcast',
    45: 'Fog', 48: 'Depositing rime fog',
    51: 'Light drizzle', 53: 'Moderate drizzle', 55: 'Dense drizzle',
    56: 'Light freezing drizzle', 57: 'Dense freezing drizzle',
    61: 'Slight rain', 63: 'Moderate rain', 65: 'Heavy rain',
    66: 'Light freezing rain', 67: 'Heavy freezing rain',
    71: 'Slight snowfall', 73: 'Moderate snowfall', 75: 'Heavy snowfall',
    77: 'Snow grains',
    80: 'Slight rain showers', 81: 'Moderate rain showers',
    82: 'Violent rain showers',
    85: 'Slight snow showers', 86: 'Heavy snow showers',
    95: 'Thunderstorm', 96: 'Thunderstorm with slight hail',
    99: 'Thunderstorm with heavy hail',
}

# US EPA AQI bands. China publishes its own AQI on different breakpoints, so
# the standard is always named in the display instead of being left implicit.
AQI_BANDS = [
    (50, 'Good', 'Air quality is satisfactory.'),
    (100, 'Moderate', 'Acceptable, but unusually sensitive people should take note.'),
    (150, 'Unhealthy for sensitive groups',
     'Sensitive groups may feel effects; the general public is less likely to.'),
    (200, 'Unhealthy', 'Everyone may begin to experience health effects.'),
    (300, 'Very unhealthy', 'Health alert: everyone may experience serious effects.'),
    (10 ** 9, 'Hazardous', 'Emergency conditions: avoid outdoor exertion.'),
]

_state = {'location': None, 'location_at': 0, 'data': None, 'err': None}


def _get_json(url, timeout=12):
    """Direct connection. The local proxy would answer with a foreign city."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={'User-Agent': 'DeskMon/1.0'})
    with opener.open(req, timeout=timeout) as response:
        return json.loads(response.read().decode('utf-8'))


def resolve_location(force=False):
    """Manual override in weather_config.json wins; otherwise geolocate by IP."""
    if _state['location'] and not force and time.time() - _state['location_at'] < LOCATION_TTL:
        return _state['location']

    if CONFIG.exists():
        try:
            manual = json.loads(CONFIG.read_text(encoding='utf-8'))
            if manual.get('latitude') is not None and manual.get('longitude') is not None:
                loc = {
                    'city': manual.get('city') or 'Configured location',
                    'region': manual.get('region', ''),
                    'country': manual.get('country', ''),
                    'lat': float(manual['latitude']),
                    'lon': float(manual['longitude']),
                    'timezone': manual.get('timezone', 'auto'),
                    'source': 'weather_config.json (manual)',
                }
                _state['location'], _state['location_at'] = loc, time.time()
                return loc
        except Exception:
            pass

    try:
        geo = _get_json(GEO_URL)
        if geo.get('status') == 'success':
            loc = {
                'city': geo.get('city') or 'Unknown',
                'region': geo.get('regionName') or '',
                'country': geo.get('country') or '',
                'lat': float(geo['lat']),
                'lon': float(geo['lon']),
                'timezone': geo.get('timezone') or 'auto',
                'source': 'ip-api.com (IP geolocation, direct connection)',
            }
            _state['location'], _state['location_at'] = loc, time.time()
            return loc
    except Exception as exc:
        _state['err'] = 'Location lookup failed: %s' % exc

    return _state['location']


def aqi_band(value):
    if value is None:
        return {'level': 'Not available', 'advice': 'No air quality reading.'}
    for limit, level, advice in AQI_BANDS:
        if value <= limit:
            return {'level': level, 'advice': advice}
    return {'level': 'Beyond scale', 'advice': 'Reading exceeds the published scale.'}


def _hourly_rows(forecast, air):
    """Merge the two hourly series on their shared local timestamps."""
    hours = forecast.get('hourly', {})
    times = hours.get('time') or []
    air_hours = air.get('hourly', {}) if air else {}
    air_index = {}
    for i, stamp in enumerate(air_hours.get('time') or []):
        air_index[stamp] = i

    def pick(series, i):
        values = hours.get(series) or []
        return values[i] if i < len(values) else None

    def pick_air(series, stamp):
        i = air_index.get(stamp)
        values = air_hours.get(series) or []
        return values[i] if i is not None and i < len(values) else None

    rows = []
    for i, stamp in enumerate(times):
        code = pick('weather_code', i)
        rows.append({
            'time': stamp,
            'temperature_c': pick('temperature_2m', i),
            'humidity_pct': pick('relative_humidity_2m', i),
            'precip_prob_pct': pick('precipitation_probability', i),
            'weather_code': code,
            'weather_text': WEATHER_CODES.get(code, 'Unknown condition'),
            'pm2_5': pick_air('pm2_5', stamp),
            'pm10': pick_air('pm10', stamp),
            'us_aqi': pick_air('us_aqi', stamp),
        })
    return rows


def refresh():
    """Fetch everything. Keeps the last good reading if a request fails."""
    loc = resolve_location()
    if not loc:
        _state['err'] = _state['err'] or 'No location available'
        return _state['data']

    try:
        forecast = _get_json(FORECAST_URL.format(lat=loc['lat'], lon=loc['lon']))
        air = None
        air_err = None
        try:
            air = _get_json(AIR_URL.format(lat=loc['lat'], lon=loc['lon']))
        except Exception as exc:
            air_err = 'Air quality request failed: %s' % exc

        cur = forecast.get('current', {})
        air_cur = (air or {}).get('current', {}) or {}
        code = cur.get('weather_code')
        aqi = air_cur.get('us_aqi')
        band = aqi_band(aqi)

        data = {
            'ok': True,
            'location': loc,
            'current': {
                'time': cur.get('time'),
                'temperature_c': cur.get('temperature_2m'),
                'humidity_pct': cur.get('relative_humidity_2m'),
                'apparent_c': cur.get('apparent_temperature'),
                'precipitation_mm': cur.get('precipitation'),
                'weather_code': code,
                'weather_text': WEATHER_CODES.get(code, 'Unknown condition'),
                'wind_kmh': cur.get('wind_speed_10m'),
                'pressure_hpa': cur.get('surface_pressure'),
                'is_day': cur.get('is_day'),
                'uv_index': cur.get('uv_index'),
            },
            'air': {
                'time': air_cur.get('time'),
                'pm2_5': air_cur.get('pm2_5'),
                'pm10': air_cur.get('pm10'),
                'us_aqi': aqi,
                'european_aqi': air_cur.get('european_aqi'),
                'no2': air_cur.get('nitrogen_dioxide'),
                'so2': air_cur.get('sulphur_dioxide'),
                'o3': air_cur.get('ozone'),
                'co': air_cur.get('carbon_monoxide'),
                'level': band['level'],
                'advice': band['advice'],
            },
            'hourly': _hourly_rows(forecast, air),
            'updated': time.time(),
            'air_err': air_err,
            'source': 'Open-Meteo (weather + CAMS air quality), no API key',
            'aqi_standard': 'US EPA AQI. China publishes its own AQI on different breakpoints.',
            'err': None,
        }
        try:
            data['guidance'] = weather_advice.build(data['current'], data['air'], data['hourly'])
        except Exception as exc:
            data['guidance'] = {'sections': []}
            data['guidance_err'] = str(exc)
        try:
            outfit = weather_advice.outfit_recommendation(data['current'], data['hourly'])
            curve = weather_advice.temperature_curve(data['hourly'])
            data['outfit'] = outfit
            data['temp_curve'] = curve
        except Exception as exc:
            data['outfit'] = None
            data['temp_curve'] = None
            data['outfit_err'] = str(exc)
        _state['data'], _state['err'] = data, None
        try:
            CACHE.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
        except Exception:
            pass
        return data
    except Exception as exc:
        _state['err'] = 'Weather request failed: %s' % exc
        if _state['data'] is None and CACHE.exists():
            try:
                _state['data'] = json.loads(CACHE.read_text(encoding='utf-8'))
            except Exception:
                pass
        return _state['data']


def snapshot():
    """Shape served on /weather. Never invents a reading."""
    data = _state['data']
    if data is None:
        return {'ok': False, 'err': _state['err'] or 'No weather data yet',
                'location': _state['location'], 'hourly': []}
    out = dict(data)
    out['ok'] = True
    out['age'] = time.time() - data['updated']
    out['stale'] = out['age'] > REFRESH_SECONDS * 3
    if _state['err']:
        out['err'] = _state['err']
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    data = refresh()
    if not data:
        print('FAILED:', _state['err'])
        return 1
    if args.probe:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    cur, air = data['current'], data['air']
    print('%s, %s (%s)' % (data['location']['city'], data['location']['region'],
                           data['location']['source']))
    print('%.1f C  %s  humidity %.0f%%  feels %.1f C'
          % (cur['temperature_c'], cur['weather_text'], cur['humidity_pct'], cur['apparent_c']))
    print('Air: PM2.5 %s  PM10 %s  US AQI %s (%s)'
          % (air['pm2_5'], air['pm10'], air['us_aqi'], air['level']))
    print('Hourly rows: %d  updated %.0fs ago' % (len(data['hourly']), time.time() - data['updated']))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
