# 8 CRAZY NIGHTS - Raspberry Pi Digital Menorah

This project contains the Raspberry Pi controller in `controller/` and an offline-capable static documentation site built with Astro. The docs can also be opened locally from `dist/index.html`.

The controller is designed for Raspberry Pi 3B or newer with Raspberry Pi OS Lite (Bookworm or newer). It uses nine LEDs, each on its own GPIO output and resistor, with their common return connected to Pi ground. The app's first-install location is Brooklyn ZIP code 11219; users can change it in Settings. Existing saved locations are retained.

## What’s in this folder

- `controller/` — Python controller, installer, UI, and controller tests.
- `src/`, `public/`, `scripts/` — Astro documentation source and offline checker.
- `dist/` — generated documentation output after `npm run build`.
- `package.json` and `package-lock.json` — documentation build scripts and pinned dependency versions.


```

Open `dist/index.html` directly in a browser to read the docs from disk.



## Donations

The Support page links to the Ko-fi username `DigitalMenorah`, configured in `src/data/support.ts`.
