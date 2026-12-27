# Apple Account, iCloud & App Store Compatibility for iDroid

`dev.idroid.ext.appleauth` is an add-on rootless `.deb` package for **iDroid** (`iOS 27.2.1` on arm64 Android) that enables standalone Apple Account, iCloud, and App Store support directly on device—with no tethered Mac required.

---

## Features

- **Apple Account & iCloud Sign-In (with 2FA)**: Sign in to your Apple Account in **Settings** directly on the device, including two-factor authentication and standalone on-device iCloud qualification.
- **Clean Sign-Out**: Sign out from **Settings → Apple Account** cleanly without hanging on unavailable hardware services.
- **App Store Browsing & Search**: Browse the App Store, search apps, view app icons, ratings, and account entitlements.
- **App Purchase, Download & Installation**: Acquire and install free or purchased universal `.ipa` apps directly from the App Store, including an Apple Configurator fallback channel (`v0.4.4+`) for iOS-only apps.
- **Per-Device Identity & Stability (`v0.4.4–v0.4.5`)**:
  - Uses per-device serial numbers (`X-Apple-I-SRL-NO`) shared across `idroid-anisetted`, `idroid-nacd`, and AuthKit/GSA/AppleAccount requests (hardcoded shared NAC defaults removed).
  - Exponential backoff termination on repeated GSA reprovision requests and per-account renewal throttling (`#6`).
- **Standalone & Privacy-Minded**:
  - Works completely on device after initial setup—no Mac relay needed.
  - Bundles **zero** Apple binaries (required macOS `AppleAccount` components are fetched on demand directly from Apple's official CDN and SHA-256 verified on device).
  - Never logs account emails, passwords, raw cookies, or auth tokens.

### Known Limitations

- **Launching App Store DRM Apps (`cryptid=1`)**: App Store apps encrypted with FairPlay DRM can be downloaded and installed, but **cannot be launched** on iDroid. FairPlay DRM decryption / bypasses are intentionally out of scope. Unencrypted IPAs (`cryptid=0`) launch normally.
- **iOS-Only Apps Opted Out of Apple Silicon Mac**: Since `v0.4.4`, when MacAppStore (`dt:1`) returns *App Not Compatible* or `fail=2072` on free/redownload purchases, `idroid-anisetted` automatically falls back to the standalone Apple Configurator channel; apps that require unavailable hardware services or DRM still will not launch.

---

## Requirements

- **iDroid** running `iOS 27.2.1` (`24B156`, `iPhone14,7`) or **O3 1513 / iPhone Duo** (`24B91034`, `iPhone19,4`) on an arm64 Android device with rootless `/var/jb` support (Sileo / `dpkg`).
- Internet access on the device (the first iCloud sign-in downloads ~55 MB from Apple's official CDN once to initialize on-device qualification and caches it locally).

---

## O3 / iPhone Duo & Fork Changes (`0.4.5-duo1`)

This fork (`zygame/iauth`, branch `feat/o3-iphone-duo`) merges upstream `tiann/iauth v0.4.5` and adds O3 / iPhone Duo deployment support plus self-hosted Sileo repository publishing.

### Fork Adaptations (`zygame/iauth`)
- **Python deployment tooling**: Replaced `deploy.sh` logic with `scripts/deploy.py` (with unit tests in `scripts/test_deploy.py`), supporting `--app o3 --guest duo` (`iPhone19,4` / `24B91034`, `files/duo/root`), read-only `--check`, root `su` fallback when `run-as` is unavailable, and lingering guest daemon cleanup before install.
- **Self-hosted Sileo repository & Xcode CI build**: Switched package metadata and depictions to `zygame/iauth` and `https://new.zyga.me/iauth/` (hosting only adapted `.deb` builds compiled via GitHub Actions `macos-latest` Xcode).

### Merged Upstream Changes (`tiann/iauth v0.4.3 → v0.4.5`)
- **Apple Configurator fallback (`v0.4.4`)**: Added `/v1/configurator/{auth,acquire,erase}` in `idroid-anisetted` and automatic fallback in `auth_compat.mm` for iOS-only App Store apps.
- **Per-device serial (`v0.4.4`)**: Removed hardcoded shared hardware defaults from `idroid-nacd` and propagated `X-Apple-I-SRL-NO` consistently across GSA / AuthKit / AppleAccount requests.
- **GSA reprovision loop fix & per-account throttle (`v0.4.5`, #6)**: Prevented infinite reprovision loops via exponential backoff termination and switched renewal throttling to a per-account 1-minute window.
- **Sileo repo output guard (`v0.4.5`, #8)**: `scripts/build_sileo_repo.py` now refuses `--out-dir` values that overlap `--debs-dir` or `--static-dir`.

### Current Verification Status
- Deployed and initialized on O3 1513 / iPhone Duo (`iPhone19,4` / `24B91034`): background daemons initialized (`identity.json`, `gsa_profile.bin`, `store_profile.bin`, and `AppleAccount_26A434` created). Full iCloud and App Store end-to-end verification is ongoing.
- **Sileo source persistence note**: On O3 Duo, if Sileo fails to save newly added repos into `/var/jb/etc/apt/sources.list.d/sileo.sources` after exit, write the source entry via ADB or install directly with `./deploy.sh --app o3 --guest duo`.

```sh
./deploy.sh --app o3 --guest duo --check
./deploy.sh --app o3 --guest duo
```

Use `--guest phone` for `iPhone14,7` / `24B156`. See [deployment details](docs/building-and-deploying.md).

## Installation

### Option 1: Install via Sileo Repository (Recommended)

1. Open **Sileo** inside iDroid → **Sources** → **`+`** and add:
   ```text
   https://new.zyga.me/iauth/
   ```
   *(Or open that URL in Safari and tap **Add to Sileo**.)*
2. Search for **iDroid Apple Auth** (`dev.idroid.ext.appleauth`) and tap **Get** → **Confirm**.
3. **Restart iDroid / O3** so the background services and compatibility hooks start cleanly.

### Option 2: Install a `.deb` Package Manually

1. Download the latest `dev.idroid.ext.appleauth_<version>_iphoneos-arm64.deb` from [GitHub Releases](https://github.com/zygame/iauth/releases) (or build it from source—see Option 3).
2. Install it inside iDroid using **Sileo** or `dpkg -i`:
   ```sh
   dpkg -i /path/to/dev.idroid.ext.appleauth_<version>_iphoneos-arm64.deb
   ```
3. **Restart iDroid / O3**.

### Option 3: Build from Source & Deploy via `adb`

Requires macOS with Xcode iOS SDK, `cmake`, `git`, `curl`, `python3`, and `adb`:

```sh
# Build the .deb package (automatically fetches verified dependencies)
./build.sh

# Build and deploy directly to a connected Android device running iDroid
ANDROID_SERIAL=<device-serial> ./deploy.sh --build
```

The built package is output to `out/dev.idroid.ext.appleauth_<version>_iphoneos-arm64.deb`.

---

## How to Use

### 1. Sign In to Your Apple Account & iCloud

1. Restart iDroid after installation and open **Settings**.
2. Tap **Sign in to your iPhone** and enter your Apple Account credentials.
3. Complete the **Two-Factor Authentication (2FA)** prompt when asked.
4. **First-time iCloud login note**: On the very first iCloud sign-in, the on-device qualification service automatically downloads and caches ~55 MB from Apple's official CDN (typically ~30 seconds). Subsequent sign-ins use the local cache and complete in under a second.

### 2. Browse & Install Apps from the App Store

1. Open the **App Store** (either while signed in or after signing in through App Store account settings).
2. Browse, search, and tap **Get** / **Install** on supported apps.
3. Enter your Apple Account password when prompted to authorize the download.

### 3. Sign Out

Open **Settings → [Your Name] → Sign Out** as usual.

### 4. Optional: Change Default Signed-Out Storefront

When signed out of the App Store, the default storefront is `143465-19,29`. To use a different storefront code, write it to `/var/jb/var/db/idroid-auth/storefront.txt` inside the iOS guest (for example, `143441-1,29` for the US storefront) and relaunch the App Store.

---

## Troubleshooting & Uninstall

- **Check service logs** (inside the iOS guest; all logs rotate at 512 KB and contain no PII):
  - `/var/jb/tmp/anisetted.log` — Apple Account & App Store signing daemon
  - `/var/jb/tmp/nacd.log` — On-device iCloud qualification daemon
  - `/var/jb/tmp/auth-compat.log` — Compatibility layer trace log
- **Run built-in self-test**: Create `/var/jb/tmp/.run-auth-selftest` before booting iDroid; after startup, inspect `/var/jb/tmp/auth-selftest.log`.
- **Reset local auth state**: Remove files under `/var/jb/var/db/idroid-auth/` and restart iDroid to reprovision a fresh device identity.
- **Uninstall**: Remove `dev.idroid.ext.appleauth` via **Sileo** or `dpkg -r dev.idroid.ext.appleauth`, then restart iDroid.

---

## Technical Documentation

For architecture diagrams, internal compatibility mechanisms, local HTTP daemon APIs, build details, and developer notes, see `docs/`:

- [Architecture & Components](docs/architecture.md)
- [How Compatibility Works & Known Boundaries](docs/compatibility.md)
- [Local Daemon HTTP APIs, Runtime State & Diagnostics](docs/daemons-and-runtime.md)
- [Building & Deploying](docs/building-and-deploying.md)

For AI coding agents working in this repository, see [AGENTS.md](AGENTS.md).

---

## License

Licensed under [GPL-3.0-or-later](LICENSE). See [docs/architecture.md](docs/architecture.md#repository--license-hygiene) for third-party dependency licenses and repository hygiene details.
