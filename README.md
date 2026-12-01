# 8 CRAZY NIGHTS - Raspberry Pi Digital Menorah

This project contains the Raspberry Pi controller in `controller/` and an offline-capable static documentation site built with Astro. The docs are intended for `http://www.HowJewAreYou.com/DigitalMenorah/`; they can also be opened locally from `dist/index.html`.

The controller is designed for Raspberry Pi 3B or newer with Raspberry Pi OS Lite (Bookworm or newer). It uses nine LEDs, each on its own GPIO output and resistor, with their common return connected to Pi ground. The app's first-install location is Brooklyn ZIP code 11219; users can change it in Settings. Existing saved locations are retained.

## What’s in this folder

- `controller/` — Python controller, installer, UI, and controller tests.
- `src/`, `public/`, `scripts/` — Astro documentation source and offline checker.
- `dist/` — generated documentation output after `npm run build`.
- `package.json` and `package-lock.json` — documentation build scripts and pinned dependency versions.

## Build and test the documentation

Install Node.js LTS, open PowerShell or Terminal in this project folder, and install the dependencies:

```shell
npm install
```

Run the schedule-rules popup tests:

```shell
npm test
```

Build the static docs:

```shell
npm run build
```

Check offline links and local assets:

```shell
npm run check:offline
```

Open `dist/index.html` directly in a browser to read the docs from disk. Keep the entire `dist` folder together. The hosted docs URL is:

```text
http://www.HowJewAreYou.com/DigitalMenorah/
```

The hosting setup is managed separately. The docs build is static and needs no server-side app.

## Test the Raspberry Pi calendar code

Run the controller's calculation self-test from this project folder on a computer with Python 3:

```shell
python controller/tests/test_calc.py
```

On the Pi, use:

```shell
python3 tests/test_calc.py
```

The Pi's GPIO, Wi-Fi access point, and physical LEDs have not been tested by these computer-side tests.

## Install the controller on a Pi

The controller installation instructions and copy-paste commands are in [controller/README.md](./controller/README.md). The installer requires internet once to download the US ZIP table. On a new installation, it generates a unique initial password and prints it; save it securely and change it in Settings. Existing saved passwords and locations are retained.

## Upload this project to GitHub in your browser

The public repository is [github.com/digitalmenorah/8-crazy-nights-raspberry-pi-digital-menorah](https://github.com/digitalmenorah/8-crazy-nights-raspberry-pi-digital-menorah). It currently contains its initial README and LICENSE; the project source still needs to be added. You do not need GitHub Desktop for these steps.

1. Download `release/8-crazy-nights-source.zip` from this project, then in Windows File Explorer right-click it and choose **Extract All**. Open the extracted `8-crazy-nights-raspberry-pi-digital-menorah` folder.
2. In your browser, sign in to GitHub and open the repository link above. Confirm the page title is `digitalmenorah / 8-crazy-nights-raspberry-pi-digital-menorah`.
3. Select **Add file → Upload files** above the repository's file list.
4. In File Explorer, select the extracted project's top-level files and folders and drag them into GitHub's upload area. Include `controller`, `public`, `scripts`, `src`, `dist`, `.gitignore`, `astro.config.mjs`, `package.json`, `package-lock.json`, `tsconfig.json`, and `README.md`. Do not upload the `release` folder or any ZIP files. Keep the repository's existing `LICENSE`; it is not in the source ZIP.
5. If you cannot see `.gitignore`, turn on **View → Show → Hidden items** in File Explorer, then drag `.gitignore` into the upload area too. GitHub's browser upload accepts up to 100 files at a time; this project's source ZIP is below that limit. Wait for all file names to appear before continuing.
6. Scroll to **Commit changes**. Enter `Add Digital Menorah controller and docs` as the commit message. Select **Commit directly to the main branch**, then click **Commit changes**. If GitHub only offers **Propose changes**, choose it, then on the next page choose **Create pull request** and **Merge pull request** to add the files to `main`.
7. Wait for GitHub to finish, then check the repository page for `controller/`, `public/`, `src/`, and the updated `README.md`.

Do not upload passwords, Wi-Fi credentials, access tokens, private keys, or `/var/lib/menorah/config.json`. The ZIP excludes caches, downloaded ZIP data, and local secret/config files.

## Publish the Raspberry Pi installer download

The docs' **Download Pi installer** button points to the latest GitHub Release asset. The repository does not have a release yet, so the button will not download until you publish one.

1. Open the repository on GitHub and select **Releases** (or open [the releases page](https://github.com/digitalmenorah/8-crazy-nights-raspberry-pi-digital-menorah/releases)).
2. Select **Create a new release**.
3. In **Choose a tag**, type `v1.0` and select **Create new tag: v1.0 on publish**. Use title `8 CRAZY NIGHTS v1.0` and target the `main` branch.
4. Drag the `release/menorah-pi.zip` file from File Explorer into the release's attachment area. Keep its exact filename `menorah-pi.zip`.
5. Select **Publish release**. Test the public download link:
   `https://github.com/digitalmenorah/8-crazy-nights-raspberry-pi-digital-menorah/releases/latest/download/menorah-pi.zip`

The site now links to this download immediately before the `scp` command on its Install page. The source repository and download buttons also appear in the site header. Rebuild the site after changes, then upload the contents of `dist/` to replace the current hosted docs.

## Donations

The Support page links to the Ko-fi username `DigitalMenorah`, configured in `src/data/support.ts`.
