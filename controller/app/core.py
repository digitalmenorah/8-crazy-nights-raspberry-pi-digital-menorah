"""Offline Hebrew-calendar + solar-time math for the Hanukkah menorah. No third-party dependencies."""
import datetime as dt
from math import sin, cos, tan, asin, acos, radians, degrees
from zoneinfo import ZoneInfo

HEBREW_EPOCH = -1373427  # R.D. of 1 Tishrei, year 1 (python date ordinal == R.D.)
SLOTS = [8, 7, 6, 5, 3, 2, 1, 0]  # candle position for night 1..8 (positions 0-8 left->right, 4 = shamash)
SHAMASH = 4
DEFAULT_LOCATION = {
    "zip": "11219",
    "place": "Brooklyn, NY",
    "lat": 40.6336,
    "lon": -73.996,
    "tz": "America/New_York",
}

def initial_location(saved_location):
    """Keep an existing saved location, otherwise return a fresh copy of the default."""
    return saved_location if saved_location else DEFAULT_LOCATION.copy()

def _elapsed(y):
    months = (235 * y - 234) // 19
    parts = 12084 + 13753 * months
    day = months * 29 + parts // 25920
    if (3 * (day + 1)) % 7 < 3:
        day += 1
    return day

def _delay(y):
    a, b, c = _elapsed(y - 1), _elapsed(y), _elapsed(y + 1)
    if c - b == 356: return 2
    if b - a == 382: return 1
    return 0

def _new_year(y):
    return HEBREW_EPOCH + _elapsed(y) + _delay(y)

def rosh_hashana(y):
    return dt.date.fromordinal(_new_year(y))

def kislev_25(y):
    length = _new_year(y + 1) - _new_year(y)
    cheshvan = 30 if length % 10 == 5 else 29
    return dt.date.fromordinal(_new_year(y) + 30 + cheshvan + 24), length % 10 == 3 or length == 353 or length == 383

def kislev_length(y):
    length = _new_year(y + 1) - _new_year(y)
    return 29 if length in (353, 383) else 30

def hanukkah_nights(gregorian_year):
    """Civil dates of the 8 EVENINGS on which candles are lit, for Hanukkah falling in Dec of gregorian_year."""
    hy = gregorian_year + 3761
    d25, _ = kislev_25(hy)
    first = d25 - dt.timedelta(days=1)
    return [first + dt.timedelta(days=i) for i in range(8)]

def next_hanukkah(today):
    for gy in (today.year - 1, today.year, today.year + 1):
        n = hanukkah_nights(gy)
        if n[-1] >= today:
            return n
    return hanukkah_nights(today.year + 1)

def hebrew_label(gregorian_year, night):
    """Hebrew date that begins at sunset on the given night (night 1 -> 25 Kislev)."""
    hy = gregorian_year + 3761
    day = 25 + night - 1
    kl = kislev_length(hy)
    if day <= kl:
        return f"{day} Kislev {hy}"
    return f"{day - kl} Tevet {hy}"

def positions_for_night(n):
    return sorted(SLOTS[:n])

def _decl_eqt(jc):
    gml = (280.46646 + jc * (36000.76983 + jc * 0.0003032)) % 360
    gma = 357.52911 + jc * (35999.05029 - 0.0001537 * jc)
    ecc = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc)
    c = (sin(radians(gma)) * (1.914602 - jc * (0.004817 + 0.000014 * jc))
         + sin(radians(2 * gma)) * (0.019993 - 0.000101 * jc) + sin(radians(3 * gma)) * 0.000289)
    app = gml + c - 0.00569 - 0.00478 * sin(radians(125.04 - 1934.136 * jc))
    mo = 23 + (26 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60) / 60
    ob = mo + 0.00256 * cos(radians(125.04 - 1934.136 * jc))
    decl = degrees(asin(sin(radians(ob)) * sin(radians(app))))
    y = tan(radians(ob / 2)) ** 2
    g, m = radians(gml), radians(gma)
    eqt = 4 * degrees(y * sin(2 * g) - 2 * ecc * sin(m) + 4 * ecc * y * sin(m) * cos(2 * g)
                      - 0.5 * y * y * sin(4 * g) - 1.25 * ecc * ecc * sin(2 * m))
    return decl, eqt

def evening_event(date, lat, lon, tz, zenith=90.833):
    """Local datetime when the sun reaches `zenith` degrees in the evening (90.833 = sunset)."""
    jd0 = date.toordinal() + 1721424.5
    t = 720 - 4 * lon
    for _ in range(4):
        jc = (jd0 + t / 1440 - 2451545) / 36525
        decl, eqt = _decl_eqt(jc)
        cosha = cos(radians(zenith)) / (cos(radians(lat)) * cos(radians(decl))) - tan(radians(lat)) * tan(radians(decl))
        if cosha > 1 or cosha < -1:
            return None
        ha = degrees(acos(cosha))
        t = 720 - 4 * (lon - ha) - eqt
    utc = dt.datetime(date.year, date.month, date.day, tzinfo=dt.timezone.utc) + dt.timedelta(minutes=t)
    return utc.astimezone(ZoneInfo(tz)).replace(second=0, microsecond=0)

def fmt(t):
    return t.strftime("%-I:%M %p")

def build_plan(cfg, civil_date):
    """Return the lighting plan (with a human-readable explanation) for the evening of civil_date, or None."""
    loc = cfg["location"]
    nights = next_hanukkah(civil_date)
    if civil_date not in nights:
        return None
    n = nights.index(civil_date) + 1
    tz, lat, lon = loc["tz"], loc["lat"], loc["lon"]
    sunset = evening_event(civil_date, lat, lon, tz)
    steps = []
    where = f"{loc.get('place') or ''} {loc.get('zip') or ''}".strip() or f"{lat:.2f}, {lon:.2f}"
    steps.append(f"Hebrew calendar: the evening of {civil_date.strftime('%A %b %-d')} begins "
                 f"{hebrew_label(nights[0].year, n)} (Hebrew days start at sunset), so tonight is night {n} of 8.")
    steps.append(f"Sunset at {where} (lat {lat:.3f}, lon {lon:.3f}) is {fmt(sunset)}.")
    mode = cfg["timing_mode"]
    if mode == "nightfall":
        light = sunset + dt.timedelta(minutes=cfg["nightfall_offset"])
        steps.append(f"Your setting is nightfall = sunset + {cfg['nightfall_offset']} min = {fmt(light)}.")
    else:
        light = sunset
        steps.append(f"Your setting is to light at sunset = {fmt(light)}.")
    wd = civil_date.weekday()
    rule = "normal"
    if wd == 4:
        shabbat_candles = sunset - dt.timedelta(minutes=18)
        light = shabbat_candles - dt.timedelta(minutes=cfg["friday_buffer"])
        rule = "friday"
        steps.append(f"Friday rule: Shabbat candles are 18 min before sunset = {fmt(shabbat_candles)}. The menorah is lit "
                     f"first, so lighting = {fmt(shabbat_candles)} - {cfg['friday_buffer']} min = {fmt(light)} (overrides the setting above).")
    elif wd == 5:
        end = evening_event(civil_date, lat, lon, tz, 90 + cfg["shabbat_end_depression"])
        rule = "saturday"
        if end and end > light:
            steps.append(f"Saturday-night rule: Shabbat ends at nightfall (sun {cfg['shabbat_end_depression']} deg below the horizon) = {fmt(end)}. "
                         f"Lighting waits until then, so {fmt(light)} becomes {fmt(end)}.")
            light = end
        elif end:
            steps.append(f"Saturday-night rule: Shabbat ends at {fmt(end)}, which is before the time above, so no change.")
    off = light + dt.timedelta(minutes=cfg["duration_min"])
    steps.append(f"Candles stay on for {cfg['duration_min']} min, so they switch off at {fmt(off)}.")
    pos = positions_for_night(n)
    order = ("lit right to left, candle 1 first" if cfg.get("light_order", "newest_first") == "oldest_first"
             else "lit left to right, newest candle first")
    steps.append(f"Night {n}: shamash plus {n} candle{'s' if n > 1 else ''}, filled right to left, {order}.")
    return {"date": civil_date.isoformat(), "night": n, "weekday": civil_date.strftime("%A"),
            "hebrew": hebrew_label(nights[0].year, n), "sunset": sunset.isoformat(), "light": light.isoformat(),
            "off": off.isoformat(), "light_ts": light.timestamp(), "off_ts": off.timestamp(),
            "light_txt": fmt(light), "off_txt": fmt(off), "sunset_txt": fmt(sunset), "rule": rule,
            "positions": pos, "steps": steps}
