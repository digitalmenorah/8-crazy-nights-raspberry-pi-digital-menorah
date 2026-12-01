#!/usr/bin/env python3
"""Hanukkah menorah controller: Flask UI, GPIO driver, scheduler, Wi-Fi / access-point manager."""
import os, re, json, time, random, hmac, secrets, subprocess, threading, datetime as dt, urllib.request
from zoneinfo import ZoneInfo
from flask import Flask, request, jsonify, session, redirect, render_template, send_from_directory
import core

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("MENORAH_DATA", "/var/lib/menorah")
os.makedirs(DATA, exist_ok=True)
CFG_PATH, STATE_PATH, KEY_PATH = (os.path.join(DATA, n) for n in ("config.json", "state.json", "secret.key"))
ZIP_PATH = os.path.join(BASE, "data", "us_zips.tsv")
AP_CON = "MenorahAP"

DEFAULTS = {
    "ap_ssid": "Eight-Crazy-Nights", "location": core.DEFAULT_LOCATION.copy(),
    "timing_mode": "sunset", "nightfall_offset": 30, "friday_buffer": 10, "shabbat_end_depression": 8.5,
    "duration_min": 120, "light_order": "newest_first", "mode": "auto", "flicker": True, "brightness": 100,
    "pins": [None] * 9, "active_low": False,
}

def load_json(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except Exception:
        return default

def save_json(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)

SAVED_CFG = load_json(CFG_PATH, {})
CFG = {**DEFAULTS, **SAVED_CFG}
CFG["location"] = core.initial_location(CFG.get("location"))
if not CFG.get("password"):
    raise RuntimeError("No controller password is configured. Run install.sh to create the initial password.")
STATE = load_json(STATE_PATH, {"done": {}, "hebcal": None})
def save_cfg(): save_json(CFG_PATH, CFG)
def save_state(): save_json(STATE_PATH, STATE)

def sh(args, timeout=30):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return 1, str(e)

# ------------------------------------------------------------------ hardware
class Hardware:
    def __init__(self):
        self.lit = [False] * 9
        self.intense = [0.0] * 9
        self.leds = [None] * 9
        self.sim, self.err = True, ""
        self.lock = threading.RLock()

    def release(self):
        with self.lock:
            for l in self.leds:
                try:
                    if l: l.close()
                except Exception: pass
            self.leds = [None] * 9

    def configure(self):
        self.release()
        with self.lock:
            try:
                from gpiozero import PWMLED
                for i, p in enumerate(CFG["pins"]):
                    if p is not None:
                        self.leds[i] = PWMLED(int(p), active_high=not CFG["active_low"], initial_value=0)
                self.sim, self.err = False, ""
            except Exception as e:
                self.sim, self.err = True, str(e)

    def set(self, pos, on, intense=0.0):
        with self.lock:
            self.lit[pos] = bool(on)
            self.intense[pos] = time.time() + intense if (on and intense) else 0.0

    def all(self, on):
        for i in range(9): self.set(i, on)

    def render_loop(self):
        while True:
            now, br = time.time(), CFG["brightness"] / 100
            with self.lock:
                for i, led in enumerate(self.leds):
                    if not led: continue
                    if not self.lit[i]: v = 0
                    elif now < self.intense[i]: v = br * random.uniform(0.2, 1)
                    elif CFG["flicker"]: v = br * random.uniform(0.8, 1)
                    else: v = br
                    try: led.value = v
                    except Exception: pass
            time.sleep(0.09)

    def pulse(self, pin):
        from gpiozero import LED
        with self.lock:
            led = LED(int(pin), active_high=not CFG["active_low"])
            try:
                for _ in range(4):
                    led.on(); time.sleep(0.25); led.off(); time.sleep(0.2)
            finally:
                led.close()

HW = Hardware()
SEQ_LOCK = threading.Lock()
CANCEL = threading.Event()
TEST = {"active": False}

def run_sequence(night):
    """Shamash first (flickering), then the night's candles in the chosen order."""
    with SEQ_LOCK:
        CANCEL.clear()
        HW.all(False)
        def wait(s):
            end = time.time() + s
            while time.time() < end and not CANCEL.is_set(): time.sleep(0.05)
        for _ in range(4):
            HW.set(core.SHAMASH, True); wait(0.28); HW.set(core.SHAMASH, False); wait(0.18)
        HW.set(core.SHAMASH, True, intense=3.5); wait(3.5)
        order = core.positions_for_night(night)  # left -> right; newest candle is the leftmost
        if CFG.get("light_order", "newest_first") == "oldest_first":
            order = order[::-1]  # candle 1 (rightmost) first
        for p in order:
            if CANCEL.is_set(): break
            HW.set(p, True, intense=2.5); wait(2.6)

def start_test(night):
    stop_test(restore=False)
    prev = list(HW.lit)
    def worker():
        TEST.update(active=True, night=night, prev=prev)
        run_sequence(night)
        for _ in range(600):
            if CANCEL.is_set() or not TEST["active"]: break
            time.sleep(0.1)
        if TEST["active"]:
            TEST["active"] = False
            for i, v in enumerate(prev): HW.set(i, v)
    threading.Thread(target=worker, daemon=True).start()

def stop_test(restore=True):
    if TEST.get("active"):
        TEST["active"] = False
        CANCEL.set(); time.sleep(0.2)
        if restore:
            for i, v in enumerate(TEST.get("prev", [False] * 9)): HW.set(i, v)

# ------------------------------------------------------------------ schedule
def now_local():
    loc = CFG["location"]
    return dt.datetime.now(ZoneInfo(loc["tz"])) if loc else dt.datetime.now().astimezone()

def plans_upcoming():
    if not CFG["location"]: return []
    today = now_local().date()
    out = []
    for d in core.next_hanukkah(today - dt.timedelta(days=1)):
        p = core.build_plan(CFG, d)
        if p: out.append(p)
    return out

def tick():
    if CFG["mode"] != "auto" or not CFG["location"] or TEST.get("active"): return
    now, today = time.time(), now_local().date()
    for d in (today - dt.timedelta(days=1), today):
        p = core.build_plan(CFG, d)
        if not p: continue
        st = STATE["done"].get(p["date"])
        if p["light_ts"] <= now < p["off_ts"] and st is None:
            STATE["done"][p["date"]] = "on"; save_state()
            threading.Thread(target=run_sequence, args=(p["night"],), daemon=True).start()
        elif now >= p["off_ts"] and st in (None, "on"):
            if st == "on": HW.all(False)
            STATE["done"][p["date"]] = "off"; save_state()

def scheduler_loop():
    for k, v in list(STATE["done"].items()):
        if v == "on": STATE["done"].pop(k)
    while True:
        try: tick()
        except Exception as e: print("tick error", e, flush=True)
        time.sleep(3)

def hebcal_check():
    """One best-effort cross-check of night 1 against Hebcal at startup (retries a few times only if offline)."""
    tries = 0
    time.sleep(45)
    while True:
        try:
            today = now_local().date()
            nights = core.next_hanukkah(today)
            url = f"https://www.hebcal.com/hebcal?v=1&cfg=json&year={nights[0].year}&month=x&maj=on&min=on&mod=on&nx=off&mf=off&ss=off&s=off&i=off"
            with urllib.request.urlopen(url, timeout=8) as r:
                items = json.load(r).get("items", [])
            first = [i["date"][:10] for i in items if i.get("title", "").startswith("Chanukah: 1 Candle")]
            if first:
                ok = first[0] == nights[0].isoformat()
                STATE["hebcal"] = {"ok": ok, "hebcal_night1": first[0], "ours_night1": nights[0].isoformat(),
                                   "checked": dt.datetime.now().isoformat(timespec="minutes")}
                save_state()
                return
        except Exception:
            pass
        tries += 1
        if tries >= 4:
            return
        time.sleep(600)

# ------------------------------------------------------------------ network
NET = {"state": "unknown", "conn": "", "ap": False}

def wifi_state():
    rc, out = sh(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev"], 10)
    for line in out.splitlines():
        parts = re.split(r"(?<!\\):", line)
        if len(parts) >= 4 and parts[1] == "wifi":
            return parts[2], parts[3]
    return "unavailable", ""

def start_ap():
    sh(["nmcli", "con", "delete", AP_CON], 15)
    rc, out = sh(["nmcli", "dev", "wifi", "hotspot", "ifname", "wlan0", "con-name", AP_CON,
                  "ssid", CFG["ap_ssid"], "password", CFG["password"]], 40)
    sh(["nmcli", "con", "modify", AP_CON, "connection.autoconnect", "no"], 10)
    print("AP start:", rc, out.strip(), flush=True)
    refresh_net()

def refresh_net():
    st, conn = wifi_state()
    NET.update(state=st, conn=conn, ap=(conn == AP_CON))

def netwatch():
    """Local checks only (asks NetworkManager; sends no packets onto the LAN)."""
    time.sleep(15)
    t_end, joined = time.time() + 60, False
    while time.time() < t_end:
        refresh_net()
        if NET["state"] == "connected" and not NET["ap"]: joined = True; break
        time.sleep(4)
    if not joined and not NET["ap"]: start_ap()
    bad = 0
    while True:
        time.sleep(20)
        refresh_net()
        if NET["ap"]: bad = 0; continue
        bad = bad + 1 if NET["state"] != "connected" else 0
        if bad >= 3: start_ap(); bad = 0

def join_wifi(ssid, pw):
    time.sleep(1.5)
    sh(["nmcli", "con", "down", AP_CON], 15)
    args = ["nmcli", "dev", "wifi", "connect", ssid, "ifname", "wlan0"] + (["password", pw] if pw else [])
    rc, out = sh(args, 45)
    print("join:", rc, out.strip(), flush=True)
    if rc != 0: start_ap()
    else: sh(["nmcli", "con", "delete", AP_CON], 10)
    refresh_net()

# ------------------------------------------------------------------ web
app = Flask(__name__)
if not os.path.exists(KEY_PATH):
    with open(KEY_PATH, "w") as f: f.write(secrets.token_hex(32))
    os.chmod(KEY_PATH, 0o600)
app.secret_key = open(KEY_PATH).read()
app.permanent_session_lifetime = dt.timedelta(days=30)

def authed(): return session.get("ok") is True

def api(fn):
    def wrapper(*a, **k):
        if not authed(): return jsonify(error="login"), 401
        try: return fn(*a, **k)
        except Exception as e: return jsonify(error=str(e)), 400
    wrapper.__name__ = fn.__name__
    return wrapper

@app.route("/")
def index():
    return render_template("index.html", authed=authed(), ssid=CFG["ap_ssid"], base=request.url_root)

@app.route("/preview.png")
def preview_png():
    return send_from_directory(os.path.join(BASE, "static"), "preview.png", max_age=86400)

@app.route("/about/")
@app.route("/about/<path:p>")
def about(p="index.html"):
    """Optional offline promo website (built with Astro) copied into app/static_about/."""
    root = os.path.join(BASE, "static_about")
    if not os.path.isdir(root): return redirect("/", 302)
    if p.endswith("/") or "." not in os.path.basename(p): p = p.rstrip("/") + "/index.html"
    return send_from_directory(root, p.lstrip("/"))

@app.post("/login")
def login():
    pw = (request.get_json(silent=True) or request.form).get("password", "")
    if hmac.compare_digest(pw.encode(), CFG["password"].encode()):
        session.permanent = True; session["ok"] = True
        return jsonify(ok=True)
    time.sleep(1)
    return jsonify(error="Wrong password"), 403

@app.post("/logout")
def logout():
    session.clear(); return jsonify(ok=True)

def public_cfg():
    return {k: v for k, v in CFG.items() if k != "password"}

@app.get("/api/status")
@api
def status():
    plans = plans_upcoming()
    now = time.time()
    nxt = next((p for p in plans if p["off_ts"] > now), None)
    rc, ntp = sh(["timedatectl", "show", "-p", "NTPSynchronized", "--value"], 5)
    return jsonify(lit=HW.lit, mode=CFG["mode"], test=TEST.get("active", False), cfg=public_cfg(),
                   next=nxt, plans=plans, hebcal=STATE.get("hebcal"), net=NET,
                   hw={"sim": HW.sim, "err": HW.err}, now=dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                   now_ts=now, ntp=ntp.strip() == "yes", location_set=bool(CFG["location"]))

@app.post("/api/candle")
@api
def candle():
    j = request.json; pos = int(j["pos"])
    if not 0 <= pos <= 8: raise ValueError("bad position")
    HW.set(pos, j["on"], intense=2 if j["on"] else 0)
    return jsonify(lit=HW.lit)

@app.post("/api/all")
@api
def all_cmd():
    stop_test(restore=False); CANCEL.set(); time.sleep(0.1)
    on = bool(request.json["on"])
    for i in range(9): HW.set(i, on, intense=2 if on else 0)
    return jsonify(lit=HW.lit)

@app.post("/api/mode")
@api
def mode():
    m = request.json["mode"]
    if m not in ("auto", "manual"): raise ValueError("bad mode")
    CFG["mode"] = m; save_cfg(); return jsonify(mode=m)

@app.post("/api/test")
@api
def test():
    n = int(request.json["night"])
    if not 1 <= n <= 8: raise ValueError("night must be 1-8")
    start_test(n); return jsonify(ok=True)

@app.post("/api/test/stop")
@api
def test_stop():
    stop_test(); return jsonify(ok=True)

@app.get("/api/zip")
@api
def zip_lookup():
    q = request.args.get("q", "").strip()[:5]
    with open(ZIP_PATH) as f:
        for line in f:
            z, place, state, lat, lon = line.rstrip("\n").split("\t")
            if z == q:
                return jsonify(zip=z, place=f"{place}, {state}", lat=float(lat), lon=float(lon))
    return jsonify(error="ZIP not found (is the ZIP table installed?)"), 404

@app.post("/api/settings")
@api
def settings():
    j = request.json
    num = {"nightfall_offset": (0, 90), "friday_buffer": (0, 60), "shabbat_end_depression": (5, 10),
           "duration_min": (10, 720), "brightness": (5, 100)}
    for k, (lo, hi) in num.items():
        if k in j: CFG[k] = max(lo, min(hi, float(j[k]) if k == "shabbat_end_depression" else int(j[k])))
    if "timing_mode" in j:
        if j["timing_mode"] not in ("sunset", "nightfall"): raise ValueError("bad timing mode")
        CFG["timing_mode"] = j["timing_mode"]
    if j.get("light_order") in ("oldest_first", "newest_first"): CFG["light_order"] = j["light_order"]
    for k in ("flicker", "active_low"):
        if k in j: CFG[k] = bool(j[k])
    if "ap_ssid" in j and 1 <= len(j["ap_ssid"]) <= 32: CFG["ap_ssid"] = j["ap_ssid"]
    if "location" in j and j["location"]:
        L = j["location"]
        ZoneInfo(L["tz"])
        CFG["location"] = {"zip": L.get("zip", ""), "place": L.get("place", ""), "lat": float(L["lat"]),
                           "lon": float(L["lon"]), "tz": L["tz"]}
    STATE["done"] = {}; save_state(); save_cfg(); HW.configure()
    return jsonify(cfg=public_cfg())

@app.post("/api/password")
@api
def password():
    p = request.json["password"]
    if len(p) < 8: raise ValueError("Use at least 8 characters (needed for the Wi-Fi access point).")
    CFG["password"] = p; save_cfg(); return jsonify(ok=True, note="Applies to the access point the next time it starts.")

@app.post("/api/sync")
@api
def sync():
    j = request.json
    phone = float(j["epoch_ms"]) / 1000
    off = phone - time.time()
    rc, ntp = sh(["timedatectl", "show", "-p", "NTPSynchronized", "--value"], 5)
    set_it = ntp.strip() != "yes" and abs(off) > 20
    if set_it:
        sh(["timedatectl", "set-ntp", "false"], 10)
        sh(["date", "-u", "-s", f"@{int(phone)}"], 10)
    return jsonify(offset_sec=round(off, 1), clock_set=set_it, ntp=ntp.strip() == "yes")

@app.get("/api/wifi/scan")
@api
def wifi_scan():
    rc, out = sh(["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY", "dev", "wifi", "list", "--rescan", "yes"], 25)
    seen = {}
    for line in out.splitlines():
        p = re.split(r"(?<!\\):", line)
        if len(p) >= 3 and p[0]:
            ssid = p[0].replace("\\:", ":")
            if ssid != CFG["ap_ssid"] and (ssid not in seen or int(p[1] or 0) > seen[ssid]["signal"]):
                seen[ssid] = {"ssid": ssid, "signal": int(p[1] or 0), "secure": p[2] not in ("", "--")}
    return jsonify(networks=sorted(seen.values(), key=lambda n: -n["signal"]))

@app.post("/api/wifi/connect")
@api
def wifi_connect():
    j = request.json
    threading.Thread(target=join_wifi, args=(j["ssid"], j.get("password", "")), daemon=True).start()
    return jsonify(ok=True, note="Switching networks. If you were on the menorah's own Wi-Fi, reconnect your phone to your home Wi-Fi and open the menorah's IP address (or http://menorah.local). If it cannot join, the menorah's own Wi-Fi comes back in about a minute.")

@app.post("/api/wifi/ap")
@api
def wifi_ap():
    threading.Thread(target=start_ap, daemon=True).start()
    return jsonify(ok=True, note=f"Starting the '{CFG['ap_ssid']}' network. Join it with your phone, then open http://10.42.0.1")

@app.get("/api/wizard/pins")
@api
def wizard_pins():
    HW.release(); return jsonify(pins=list(range(2, 28)))

@app.post("/api/wizard/pulse")
@api
def wizard_pulse():
    HW.pulse(int(request.json["pin"])); return jsonify(ok=True)

@app.post("/api/wizard/save")
@api
def wizard_save():
    pins = request.json["pins"]
    if len(pins) != 9: raise ValueError("need 9 entries")
    CFG["pins"] = [None if p in (None, "") else int(p) for p in pins]
    if len({p for p in CFG["pins"] if p is not None}) != len([p for p in CFG["pins"] if p is not None]):
        raise ValueError("a GPIO pin was used twice")
    save_cfg(); HW.configure(); return jsonify(pins=CFG["pins"])

CAPTIVE = ["/generate_204", "/gen_204", "/hotspot-detect.html", "/library/test/success.html", "/connecttest.txt",
           "/ncsi.txt", "/success.txt", "/canonical.html", "/redirect"]
for path in CAPTIVE:
    app.add_url_rule(path, "cap" + path, lambda: redirect("http://10.42.0.1/", 302))

@app.errorhandler(404)
def nf(e): return redirect("/", 302)

def main():
    HW.configure()
    for fn in (HW.render_loop, scheduler_loop, netwatch, hebcal_check):
        threading.Thread(target=fn, daemon=True).start()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 80)), threaded=True)

if __name__ == "__main__":
    main()
