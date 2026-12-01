#!/usr/bin/env bash
# Menorah installer for Raspberry Pi OS Lite (Bookworm or newer). Run:  sudo ./install.sh
set -euo pipefail
[ "$EUID" -eq 0 ] || { echo "Please run with sudo"; exit 1; }
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST=/opt/menorah

echo "== Packages"
apt-get update
apt-get install -y python3-venv python3-pip python3-lgpio python3-gpiozero network-manager avahi-daemon curl unzip
systemctl enable --now NetworkManager avahi-daemon || true
hostnamectl set-hostname menorah || true

echo "== App files"
mkdir -p "$DEST" /var/lib/menorah "$DEST/app/data"
CONFIG_PATH=/var/lib/menorah/config.json
if ! python3 - "$CONFIG_PATH" <<'PY'
import json, sys
try:
    with open(sys.argv[1]) as config_file:
        config = json.load(config_file)
except FileNotFoundError:
    config = {}
sys.exit(0 if config.get("password") else 1)
PY
then
  INITIAL_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')"
  MENORAH_INITIAL_PASSWORD="$INITIAL_PASSWORD" python3 - "$CONFIG_PATH" <<'PY'
import json, os, sys
path = sys.argv[1]
try:
    with open(path) as config_file:
        config = json.load(config_file)
except FileNotFoundError:
    config = {}
config["password"] = os.environ["MENORAH_INITIAL_PASSWORD"]
temporary_path = path + ".tmp"
with open(temporary_path, "w") as config_file:
    json.dump(config, config_file, indent=1)
os.chmod(temporary_path, 0o600)
os.replace(temporary_path, path)
PY
  echo "Initial password: $INITIAL_PASSWORD"
  echo "Save this password, then change it in Settings."
else
  echo "Existing controller password retained."
fi
cp -r "$SRC/app/." "$DEST/app/"
python3 -m venv --system-site-packages "$DEST/venv"
"$DEST/venv/bin/pip" install --upgrade flask

echo "== US ZIP code table (needs internet once; works offline afterwards)"
if curl -fsSL https://download.geonames.org/export/zip/US.zip -o /tmp/US.zip; then
  unzip -p /tmp/US.zip US.txt | awk -F'\t' '{print $2"\t"$3"\t"$5"\t"$10"\t"$11}' > "$DEST/app/data/us_zips.tsv"
  echo "ZIP rows: $(wc -l < "$DEST/app/data/us_zips.tsv")"
else
  echo "WARNING: could not download the ZIP table. You can still type latitude/longitude on the Settings tab."
  touch "$DEST/app/data/us_zips.tsv"
fi

echo "== Wi-Fi: keep the radio awake (steadier network name and connection)"
mkdir -p /etc/NetworkManager/conf.d
printf "[connection]\nwifi.powersave = 2\n" > /etc/NetworkManager/conf.d/wifi-powersave-off.conf

echo "== Captive portal (any web address on the menorah's own Wi-Fi opens the page)"
mkdir -p /etc/NetworkManager/dnsmasq-shared.d
echo "address=/#/10.42.0.1" > /etc/NetworkManager/dnsmasq-shared.d/menorah-captive.conf

echo "== Service"
cat > /etc/systemd/system/menorah.service <<'EOF'
[Unit]
Description=Hanukkah menorah controller
After=NetworkManager.service
Wants=NetworkManager.service

[Service]
Environment=GPIOZERO_PIN_FACTORY=lgpio
WorkingDirectory=/opt/menorah/app
ExecStart=/opt/menorah/venv/bin/python /opt/menorah/app/server.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable menorah.service
systemctl restart menorah.service
systemctl restart NetworkManager || true
echo
echo "Done. Open http://menorah.local (or the Pi's IP address), or join Wi-Fi 'Eight-Crazy-Nights' and open http://10.42.0.1"
echo "Tip: reserve this Pi's IP address in your router so the link never changes."
