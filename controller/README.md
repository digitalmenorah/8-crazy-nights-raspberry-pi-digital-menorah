# 8 CRAZY NIGHTS - Raspberry Pi Digital Menorah

Requires a Raspberry Pi 3B or newer and Raspberry Pi OS Lite (Bookworm or newer). Internet is needed once, for the install.

    scp menorah-pi.zip YOURUSER@menorah.local:      (run on your computer)
    ssh YOURUSER@menorah.local
    sudo apt-get install -y unzip && unzip menorah-pi.zip && cd menorah-pi && sudo ./install.sh

Then open http://menorah.local (or the Pi's IP address). On a new installation, use the initial password printed by the installer, then change it in Settings.
If there is no known Wi-Fi, join "Eight-Crazy-Nights" and open http://10.42.0.1.
The initial ZIP-code location is 11219 (Brooklyn, NY). You can change it in Settings.

First steps in the UI
1. Wiring tab -> Start scan. Face the menorah; tap the candle position that blinked.
2. Settings -> ZIP code -> Look up -> Save location. Then "Set clock from this phone".
3. Menorah tab -> Test mode -> Preview.

Included in this version
- Offline Hebrew calendar and sunset math; Hebcal cross-check once at startup (retries only if offline)
- Lighting order setting (default traditional: newest candle first, left to right)
- Link previews (Open Graph card + /preview.png) for shared links
- Wi-Fi power saving disabled for a steadier connection; reserve the Pi's IP in your router
- Optional promo site: copy an Astro build into app/static_about/ and it is served at /about/

Logs: journalctl -u menorah -f      Settings file: /var/lib/menorah/config.json
Calendar self-test: python3 tests/test_calc.py
