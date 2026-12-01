import sys, datetime as dt, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))
from core import *
assert DEFAULT_LOCATION == dict(zip="11219", place="Brooklyn, NY", lat=40.6336, lon=-73.996, tz="America/New_York")
assert initial_location(None) == DEFAULT_LOCATION
saved_location = dict(zip="10001", place="New York, NY", lat=40.7506, lon=-73.9972, tz="America/New_York")
assert initial_location(saved_location) is saved_location
for y, d in [(2024,(12,25)),(2025,(12,14)),(2026,(12,4)),(2027,(12,24)),(2028,(12,12)),(2029,(12,1)),(2030,(12,20))]:
    assert hanukkah_nights(y)[0] == dt.date(y,*d), (y, hanukkah_nights(y)[0])
cfg = dict(location=DEFAULT_LOCATION.copy(),
           timing_mode="sunset", nightfall_offset=30, friday_buffer=10, shabbat_end_depression=8.5, duration_min=120)
for d in hanukkah_nights(2026):
    p = build_plan(cfg, d)
    print(p["night"], p["weekday"], p["hebrew"], "sunset", p["sunset_txt"], "light", p["light_txt"], "off", p["off_txt"])
print("calendar tests passed")
