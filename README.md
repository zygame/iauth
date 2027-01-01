# Apple Account, iCloud & App Store Compatibility for iDroid (O3 / iPhone Duo Fork)

`dev.idroid.ext.appleauth` (**iAuth**) is an add-on `.deb` package for **iDroid** (`dev.idroid.panel`, `iPhone14,7` / `24B156`) and **O3 1513 / iPhone Duo** (`dev.idroid.o3`, `iPhone19,4` / `24B91034`) running `iOS 27.2.1` on arm64 Android. It enables standalone Apple Account, iCloud, and App Store support directly on device—with no tethered Mac required.

This repository (`zygame/iauth`, primary branch `main`, current release **`0.9.0-duo1`**) tracks upstream [`tiann/iauth`](https://github.com/tiann/iauth) (synced to **`v0.9.0`** / `52fdb79`) and adds O3 / iPhone Duo deployment tooling, self-hosted APT repository publishing, and fork-specific metadata/CI workflows.

- **APT Repo & Guides (This Fork):** [new.zyga.me/iauth](https://new.zyga.me/iauth/) · [中文教程](https://new.zyga.me/iauth/zh/) · [Releases](https://github.com/zygame/iauth/releases)
- **Upstream Project:** [tiann/iauth](https://github.com/tiann/iauth) · [iauth.cc](https://iauth.cc/)

---

## Supported Targets & Bootstraps

| Host App | Guest Profile (`--guest`) | Model / Build (`iOS 27.2.1`) | Guest Root | Bootstrap (`Arch` / `.deb`) | Package Manager | Dependency |
| --- | --- | --- | --- | --- | --- | --- |
| `dev.idroid.panel` (iDroid) | `phone` | `iPhone14,7` / `24B156` | `files/root` | RootHide (`.jbroot-*` → `iphoneos-arm64e`) or Rootless (`/var/jb` → `iphoneos-arm64`) | Irisin / Sileo | `ellekit (>= 1.2)` |
| `dev.idroid.o3` (O3 1513) | `phone` | `iPhone14,7` / `24B156` | `files/root` | RootHide (`.jbroot-*` → `iphoneos-arm64e`) or Rootless (`/var/jb` → `iphoneos-arm64`) | Irisin / Sileo | `ellekit (>= 1.2)` |
| `dev.idroid.o3` (O3 1513) | `duo` | `iPhone19,4` / `24B91034` | `files/duo/root` | RootHide (`.jbroot-*` → `iphoneos-arm64e`) or Rootless (`/var/jb` → `iphoneos-arm64`) | Irisin / Sileo | `ellekit (>= 1.2)` |

---

## Features

- **Apple Account & iCloud Sign-In (with 2FA)**: Sign in to your Apple Account in **Settings** directly on the device, including two-factor authentication, standalone on-device iCloud qualification (NAC), and an actionable alert explaining `ICLOUD_UNSUPPORTED_DEVICE` with a link to troubleshooting.
- **Clean Sign-Out**: Sign out from **Settings → Apple Account** cleanly without hanging on unavailable hardware services.
- **App Store Browsing, Search & Purchase**: Browse the App Store, search apps, view icons/ratings/entitlements, and install free or purchased universal `.ipa` apps. Includes the `/auth/v1/native/fast` no-trailing-slash fix, expired **Media & Purchases** header hooks in Settings, `/buy/v1/confirmBuy` support, Japanese incompatibility fallback, and an automatic Apple Configurator channel (`Configurator/2.21`) for iPhone-only apps opted out of Apple Silicon Mac.
- **Encrypted App Store Apps (opt-in)**: After importing your own FairPlay authorization (`.fpauth` from an Apple Silicon Mac, or a 16-byte iPhone key), `idroid-fairplayd` downloads the CDN IPA (with retries on transient failures), decrypts encrypted Mach-O pages offline, and hands the decrypted IPA to the normal install path. Without an authorization, encrypted apps still install but cannot launch.
- **iAuth app (`AppleAuthImporter.app`)**: A home-screen UIKit app localized into **25 languages** (`*.lproj`, including English and Simplified/Traditional Chinese) with:
  - A built-in local file browser that auto-detects `.fpauth` and 16-byte credentials under **On My iPhone**, **iAuth Documents**, **iDroid Shared Folder**, **Downloads**, and the bootstrap's `/tmp`, plus manual path input and "Open in iAuth" from Files.
  - Authorization status view and one-tap **Erase Authorization**.
  - In-app **iPhone-only apps** Apple Account + 2FA sign-in to bootstrap the Configurator download channel.
- **Standalone & Privacy-Minded**:
  - Works completely on device after initial setup—no Mac relay needed.
  - Bundles **zero** Apple binaries (required macOS `AppleAccount` components are fetched on demand directly from Apple's official CDN and SHA-256 verified on device).
  - Background daemons bind strictly to loopback (`127.0.0.1`) and never log account emails, passwords, raw cookies, or auth tokens.

### Known Limitations

- **Launching encrypted App Store apps (`cryptid=1`)**: Requires an authorization exported from the **same Apple Account** that downloaded the app (see [Enable Encrypted App Store Apps](#3-enable-encrypted-app-store-apps-optional)); iDroid cannot generate these on its own. Unencrypted IPAs (`cryptid=0`) launch normally.
- **iPhone-only apps opted out of Apple Silicon Mac**: When Apple's Mac App Store endpoint rejects an iOS-only app (such as WeChat or Tiimo) with *"App Not Compatible"*, `AuthCompat.dylib` automatically falls back to `idroid-anisetted`'s Apple Configurator channel (`Configurator/2.21`). If prompted, sign in inside **iAuth → iPhone-only apps** (or via `POST http://127.0.0.1:6969/v1/configurator/auth`) to complete 2FA.
- **Not supported yet**: Sign in with Apple inside third-party apps, Apple Music, and iCloud Drive.

---

## Requirements

- **iDroid** (`0.13.0` or later, or beta `0.12.0-408+`) running `iOS 27.2.1` (`24B156`, `iPhone14,7`), or **O3 1513 / iPhone Duo** (`24B91034`, `iPhone19,4`) on an arm64 Android device. Earlier iDroid versions used Sileo and a legacy `/var/jb` environment that current iDroid no longer starts; see [After an iDroid update](https://new.zyga.me/iauth/troubleshooting/#after-update).
- In the Android host app (**Settings** → **Device** → **Package environment**), a bootstrap installed and **Enable tweak injection** turned on. On **O3**, enable both the **Sileo/Irisin** and **Tweaks** switches for the selected model (`iPhone14,7` or `iPhone19,4`). Without tweak injection, the package installs but iOS never loads its hooks.
- **[ElleKit](https://github.com/owngoal-dev/ellekit) (`>= 1.2`)**, which loads the hooks. This fork's APT repository (`https://new.zyga.me/iauth/`) automatically indexes the official upstream ElleKit packages (from `https://apt.owngoal.dev` for RootHide and `https://ellekit.space` for Rootless), so Irisin/Sileo installs both together. When installing a `.deb` manually without the repo, install ElleKit from those official sources first.
- Internet access on the device (the first iCloud sign-in downloads ~55 MB from Apple's official CDN once to initialize on-device qualification and caches it locally).

---

## O3 / iPhone Duo & Fork Changes

`main` is the primary branch of `zygame/iauth` (promoted from `feat/o3-iphone-duo`). The current release is **`0.9.0-duo1`**, based on upstream `tiann/iauth v0.9.0` (`52fdb79`).

### Fork-Specific Additions

- **GSA provisioning profile hardening (`src/idroid_anisetted.mm`)**: Upstream `v0.9.0` (PR #56) now ships the Xcode app identity headers (`Accept: text/x-xml-plist`, `X-Apple-Client-App-Name: Xcode`, `X-Apple-I-Client-Bundle-Id`, `X-Apple-App-Info`, `X-Xcode-Version`) and `X-Apple-I-SRL-NO` that this fork first added in `0.8.2-duo2`; the fork keeps its `gsa_prov_headers_version` marker so a legacy `Setup`-provisioned `gsa_profile.bin` is invalidated once on startup and re-provisioned with the Xcode headers (refs [`tiann/iauth#46`](https://github.com/tiann/iauth/issues/46), [`ianis58/iauth#1`](https://github.com/ianis58/iauth/pull/1), [`Derrors/iphone-control#466`](https://github.com/Derrors/iphone-control/pull/466)).

- **O3 / iPhone Duo deployment tooling (`scripts/deploy.py` & `scripts/test_deploy.py`)**:
  - Adds `--app {panel,o3}` and `--guest {phone,duo}` (`iPhone19,4` / `24B91034`, `files/duo/root`), plus per-model `panel.xml` (`sileo_enabled_*` and `tweaks_enabled_*`) checks on O3.
  - Adds read-only `--check` preflight mode and automatic root `su` fallback when `run-as` is unavailable on non-debuggable release APKs.
  - Auto-detects RootHide (`.jbroot-*` / `iphoneos-arm64e`) vs Rootless (`/var/jb` / `iphoneos-arm64`), detects whether `libikernel.so` expects `--packages` or `--sileo`, verifies `ellekit` is installed, installs offline via `dpkg --no-triggers -i` (avoiding offline `uicache` FIFO hangs), cleans up lingering `idroid-anisette*` / `idroid-nacd*` / `idroid-fairplay*` processes, and includes 10 unit tests.
- **Fork-only APT repository & Xcode CI publishing**:
  - `https://new.zyga.me/iauth/` (backed by GitHub Pages via [`.github/workflows/sileo-repo.yml`](.github/workflows/sileo-repo.yml) and [`.github/workflows/release.yml`](.github/workflows/release.yml) on `macos-15` Xcode) hosts **only adapted fork `.deb` builds** (never raw upstream `.deb` packages) and indexes official upstream ElleKit externally.
  - Adds LF line-ending and trailing-newline validation for `DEBIAN/control` in `release.yml`.
- **Fork metadata, site & in-app links**:
  - `DEBIAN/control`, Sileo depiction (`repo/depiction/dev.idroid.ext.appleauth.json`), bilingual website (`site/`), the iAuth app **View Instructions** button (`openDocs`), and the `ICLOUD_UNSUPPORTED_DEVICE` alert button all point to `zygame/iauth` (`main`) and `https://new.zyga.me/iauth/`.

### Synced Upstream `v0.9.0` Highlights

- **PR #56** (`v0.9.0`): Sends Xcode app identity headers and the device serial on GSA provisioning requests (the same fix this fork shipped in `0.8.2-duo2`), ending the late-December 2026 Apple HTTP 433 / `nat_erase` sign-in loop.
- **PR #60** (`v0.9.0`): `idroid-anisetted`, `idroid-nacd`, and `idroid-fairplayd` reject browser-originated requests with `403` (`Origin` present, `Sec-Fetch-Site` other than `none`, or non-loopback `Host`), and `/store/erase` / `/md/erase` are POST-only.
- **PR #54** (`v0.9.0`): Aligns Apple Account settings (`/appleid/settings/`) GSA requests for iOS RemoteUI (iPhone Client-Info, drops `X-Apple-GS-Token`), signs subscription `offers/device` requests with NAC, falls back to the Configurator channel when `/up/updateProduct` fails (App Store update button no longer reverts), and ignores `iTunesMetadata` version mismatches when installing decrypted IPAs.
- **PR #61** (`v0.9.0`): Detects stale or rejected (HTTP 401, including wrapped in HTTP 502) Configurator sessions, erases them, and prompts the user to sign in again in iAuth.

### Synced Upstream `v0.8.0`–`v0.8.2` Highlights

- **PR #25** (`v0.8.0`): Improves App Store **Get** reliability on first tap, fixes password prompt placeholder text, renews sessions older than 10 minutes, and adds 25-language iAuth app localizations plus Configurator 2FA sign-in UI.
- **PR #50** (`v0.8.1`): Drops the trailing slash on `/auth/v1/native/fast` so `auth.itunes.apple.com` no longer 301-redirects and breaks App Store / Media & Purchases sign-in.
- **PR #39** (`v0.8.0`): Gives Settings the store device header hooks so **Media & Purchases** loads cleanly when the store sign-in has expired (avoiding `AMSErrorDomain 307`).
- **PR #33** (`v0.8.0`): Supports `buylite.itunes.apple.com` `/buy/v1/confirmBuy` and Japanese incompatibility fallback.
- **PR #40** (`v0.8.1`): Retries transient FairPlay CDN downloads and aborts installation cleanly on download failure.
- **PR #36** (`v0.8.0`): Auto-heals undecryptable generic password Keychain items in `src/function_hooks.mm`.
- **PR #34, #35 & #38** (`v0.8.0`): Avoids unnecessary UI prompts, throttles background Apple Account renewals, preserves usable accounts when `idroid-anisetted` is temporarily offline, covers `/setup/prefpane/loginDelegates`, injects SIWA UI services (`AuthCompat.plist`), and aligns `cloudd` iCloud headers.
- **PR #22** (`v0.8.0`): Supports Xcode paths containing spaces and forces the iOS SDK when building Unicorn in `build_deps.sh`.
- **Issue #1** (`v0.8.1`–`v0.8.2`): Documents the `icloud.com` / `icloud.com.cn` web sign-in workaround and intercepts `ICLOUD_UNSUPPORTED_DEVICE` alerts with a localized explanation and troubleshooting link.

---

## Installation

### Option 1: Install via Irisin / Sileo (Recommended)

1. Open **Irisin** (or **Sileo**) inside iDroid / O3 → **Repositories / Sources** → **`+`** and add:
   ```text
   https://new.zyga.me/iauth/
   ```
   *(Upstream official repo: `https://iauth.cc/`.)*
2. Search for **iDroid Apple Auth** (`dev.idroid.ext.appleauth`) and install (ElleKit `>= 1.2` is indexed automatically from upstream and will be installed with it).
3. **Restart iDroid / O3** (settings → **Shut down all instances**, then open it again) so the background daemons and hooks start cleanly.

> **O3 Duo Sileo note**: On some O3 Duo builds, Sileo's root spawn silently fails, preventing newly added sources from persisting in `sileo.sources` or causing installs to finish without taking effect. If that happens, use **Option 3** (`./deploy.sh --app o3 --guest duo`) over `adb` instead.

### Option 2: Install a `.deb` Package Manually

1. Download the matching package for your bootstrap from [GitHub Releases](https://github.com/zygame/iauth/releases):

   | Bootstrap | Package |
   | --- | --- |
   | RootHide | `dev.idroid.ext.appleauth_<version>_iphoneos-arm64e.deb` |
   | Rootless | `dev.idroid.ext.appleauth_<version>_iphoneos-arm64.deb` |
2. Make sure **ElleKit (`>= 1.2`)** is already installed from `https://apt.owngoal.dev` (RootHide) or `https://ellekit.space` (Rootless).
3. Open the `.deb` in **Irisin** / **Sileo**, or run `dpkg -i <file>.deb` as root inside the guest.
4. **Restart iDroid / O3**.

### Option 3: Build from Source & Deploy via `adb`

Requires macOS with Xcode iOS SDK, `cmake`, `ninja`, `git`, `curl`, `python3`, and `adb`.

```sh
# Build both .deb packages (automatically fetches verified dependencies)
./build.sh

# Preflight check only (no changes made on device)
./deploy.sh --app o3 --guest duo --check

# Deploy an already-built matching .deb to O3 / iPhone Duo
./deploy.sh --app o3 --guest duo

# Build and deploy to O3 / iPhone14,7
./deploy.sh --app o3 --guest phone --build

# Build and deploy to iDroid (dev.idroid.panel) on a specific device
ANDROID_SERIAL=<device-serial> ./deploy.sh --build
```

Built packages are output to `out/dev.idroid.ext.appleauth_<version>_iphoneos-{arm64,arm64e}.deb`.

#### `./deploy.sh` (`scripts/deploy.py`) Options

| Flag / Env | Values / Default | Purpose |
| --- | --- | --- |
| `--app` | `panel` (default), `o3` | Target Android host app (`dev.idroid.panel` or `dev.idroid.o3`). |
| `--guest` | `phone` (default), `duo` | Guest profile (`iPhone14,7` / `24B156` in `files/root` or `iPhone19,4` / `24B91034` in `files/duo/root`). |
| `--check` | flag | Verify target model, iOS build, switches, bootstrap, and `ellekit` without modifying the device. |
| `--build` | flag | Run `./build.sh` before deploying (mutually exclusive with `--check`). |
| `--no-launch` | flag | Do not automatically relaunch the Android host app after installation. |
| `ANDROID_SERIAL` | env var | Select a target Android device when multiple `adb` devices are connected. |

---

## How to Use

### 1. Sign In to Your Apple Account & iCloud

1. Restart iDroid / O3 after installation and open **Settings**.
2. Tap **Sign in to your iPhone** and enter your Apple Account **email address** and password (avoid using a phone number as the username, which can trigger error `433` / `-29004` *"Verification Failed"*).
3. Complete the **Two-Factor Authentication (2FA)** prompt when asked.
4. **First-time iCloud login note**: On the very first iCloud sign-in, the on-device qualification service automatically downloads and caches ~55 MB from Apple's official CDN (typically ~30 seconds). Subsequent sign-ins use the local cache and complete in under a second. If a new account or one that has never enabled iCloud fails with `ICLOUD_UNSUPPORTED_DEVICE`, sign in once on the web at [icloud.com](https://www.icloud.com/) (or [icloud.com.cn](https://www.icloud.com.cn/) for mainland China accounts) to accept the iCloud terms first, then retry on iDroid (see [Troubleshooting](https://new.zyga.me/iauth/troubleshooting/#unsupported-device) / [issue #1](https://github.com/tiann/iauth/issues/1)).

### 2. Browse & Install Apps from the App Store

1. Open the **App Store** (either while signed in or after signing in through App Store account settings).
2. Browse, search, and tap **Get** / **Install** on supported apps.
3. Enter your Apple Account password when prompted to authorize the download.
4. **iPhone-only apps (Configurator channel)**: If the App Store asks you to **Sign In with iAuth** for an app opted out of Apple Silicon Mac, open **iAuth** on the Home Screen → **iPhone-only apps** (`仅限 iPhone 的 App`) → **Sign In to Download…** (`登录以下载…`), enter your Apple Account credentials and 2FA code, then return to the App Store and tap **Get** again.

### 3. Enable Encrypted App Store Apps (Optional)

App Store IPAs are FairPlay-encrypted (`cryptid=1`) even when Apple delivers them with `dp=0`. To launch them, import an authorization **for the same Apple Account that owns the apps**:

1. Export one on a real Apple device signed in to the same Apple Account:
   - **Apple Silicon Mac**: Install at least one iPhone/iPad app from the Mac App Store, then export `authorization.fpauth` with [`WindySha/iOSStore`](https://github.com/WindySha/iOSStore)'s `ipadownload-fpauth` tool or `ipatool-rs fairplay-export-auth` (portable `IPATFPA1` `.fpauth` format).
   - **Jailbroken iPhone**: Use `ipadecrypt` to export a 16-byte credential (or copy an existing `~/.ipadecrypt/credentials/*.bin`; must be exactly 16 bytes).
2. Transfer the file into iDroid—for example into **Files → On My iPhone** (via the Android↔iOS file bridge or Safari Downloads), **Files → On My iPhone → iAuth** (`iAuth`'s `Documents` folder), `/var/mobile/Media/iDroidShare`, or the bootstrap's `/tmp`.
3. Open the **iAuth** app on the Home Screen and tap **Choose Authorization File** (`选择授权文件`):
   - The built-in file browser automatically scans and lists `.fpauth` (`IPATFPA1`) and 16-byte credential files under **Authorization Files Found** (`已发现的授权文件`) for one-tap import.
   - You can also use **Browse Folders** (`浏览本地目录`), **Enter File Path** (`输入文件路径`), or open a `.fpauth` file directly from **Files** into **iAuth**.
   - Confirm the status card shows **Authorization imported** (`授权已导入`). Tap **Erase Authorization** (`清除授权`) at any time to remove it.
   - CLI fallback (inside a guest shell): `idroid-fairplayd import /path/to/authorization.fpauth --replace`, then confirm `idroid-fairplayd status` reports `available=yes`.
4. Download or reinstall the app from the **App Store**. `AuthCompat.dylib` asks `idroid-fairplayd` to download the CDN IPA, inject store `SC_Info/*.sinf` when absent, and decrypt encrypted Mach-O pages offline, then points `appstored` at the decrypted local IPA while `AuthCompat.dylib` in `installd` verifies those decrypted executable SHA-256 digests (preserving original Apple entitlements). Any encrypted app installed before importing an authorization must be reinstalled.

Both files are account-level secrets—do not share them. The package contains neither. See [docs/compatibility.md](docs/compatibility.md#5-offline-fairplay-decryption-opt-in-user-imported-authorization) for technical details and limits.

### 4. Sign Out

Open **Settings → [Your Name] → Sign Out** as usual.

### 5. Optional: Change Default Signed-Out Storefront

When signed out of the App Store, the default storefront is `143465-19,29`. To use a different storefront code, write it to `/var/db/idroid-auth/storefront.txt` in the bootstrap (see [paths](#troubleshooting--uninstall); for example, `143441-1,29` for the US storefront) and relaunch the App Store.

---

## Installed Components

| Component | Arch | Listen | Role |
| --- | --- | --- | --- |
| `usr/lib/TweakInject/AuthCompat.dylib` | `arm64e` | — | ElleKit-loaded compatibility & C-function hooks (AuthKit, iCloud, Keychain, CDP, AMS, `installd`). |
| `usr/libexec/idroid-anisetted` | `arm64e` | `127.0.0.1:6969` | Local Anisette, Store AMD, per-DSID MD, KBSYNC, SAP-200, and Configurator auth daemon. |
| `usr/libexec/idroid-nacd` | `arm64` | `127.0.0.1:19836` | On-device Absinthe/NAC daemon (Unicorn ARM64 + `iOSStore`). |
| `usr/libexec/idroid-fairplayd` | `arm64` | `127.0.0.1:6968` | Opt-in offline FairPlay IPA download/decrypt daemon and SHA-256 registry. |
| `Applications/AppleAuthImporter.app` (**iAuth**) | `arm64e` | — | 25-language UIKit app for importing/erasing FairPlay auth and Configurator 2FA sign-in. |
| `usr/libexec/idroid-auth-selftest` | `arm64e` | — | On-device smoke test triggered by `/tmp/.run-auth-selftest`. |

See [docs/architecture.md](docs/architecture.md) for the full layout and LaunchDaemon plists.

---

## Troubleshooting & Uninstall

The paths below are inside the bootstrap. On **RootHide** a terminal in the iOS guest uses them as they are; on **Rootless** put `/var/jb` in front.

- **No effect after installing**: Confirm **Enable tweak injection** is on in the Android host app, confirm **ElleKit** is installed, and perform a full restart (**Shut down all instances**).
- **`ICLOUD_UNSUPPORTED_DEVICE` after 2FA**: Sign in once on the web at [icloud.com](https://www.icloud.com/) (or [icloud.com.cn](https://www.icloud.com.cn/) for mainland China accounts) and accept the iCloud terms—signing in only at `account.apple.com` is not enough. Accounts already used on a real Apple device also succeed more reliably; if it persists, see [Troubleshooting](https://new.zyga.me/iauth/troubleshooting/#unsupported-device) or [issue #1](https://github.com/tiann/iauth/issues/1).
- ***"Verification Failed"***: Use your Apple Account **email address** instead of a phone number.
- **O3 Duo Sileo fails to save repos or install silently**: Deploy over `adb` with `./deploy.sh --app o3 --guest duo` (see [Option 3](#option-3-build-from-source--deploy-via-adb)).
- **Check service logs** (all rotate at 512 KB and contain no PII):
  - `/tmp/anisetted.log` — Apple Account & App Store signing daemon
  - `/tmp/nacd.log` — On-device iCloud qualification daemon
  - `/tmp/fairplayd.log` — Offline FairPlay decryption daemon
  - `/tmp/auth-compat.log` — Compatibility layer trace log
- **Run built-in self-test**: Create `/tmp/.run-auth-selftest` before booting iDroid / O3; after startup, inspect `/tmp/auth-selftest.log`.
- **Reset local auth state**: Remove files under `/var/db/idroid-auth/` and restart iDroid / O3 to reprovision a fresh device identity.
- **Uninstall**: Remove `dev.idroid.ext.appleauth` via **Irisin** / **Sileo** or `dpkg -r dev.idroid.ext.appleauth`, then restart iDroid / O3.

---

## Local Verification & Release Workflow

Run the unit test suites locally before committing:

```sh
# Deployment script tests (O3 Duo, RootHide/Rootless, su fallback, ellekit check)
python3 -m unittest discover -s scripts -p 'test_*.py' -v

# Repo, site, jbroot, tweak filter, and 25-language localization tests
python3 -m unittest discover -s tests -v
```

Smoke-test the APT repository and bilingual website locally:

```sh
python3 scripts/build_sileo_repo.py \
  --debs-dir out \
  --out-dir _site \
  --static-dir repo \
  --site-dir site \
  --base-url https://new.zyga.me/iauth
```

Release workflow on `main`:

1. Bump `Version:` in `DEBIAN/control` (keep LF line endings and a trailing newline), commit, and push to `main`.
2. Tag and push: `git tag -a v<Version> -m "Release v<Version>" && git push origin v<Version>`.
3. [`.github/workflows/release.yml`](.github/workflows/release.yml) compiles both `iphoneos-arm64` and `iphoneos-arm64e` `.deb` packages on `macos-15` Xcode, verifies architectures/contents, publishes the GitHub Release, and invokes [`.github/workflows/sileo-repo.yml`](.github/workflows/sileo-repo.yml) to update `https://new.zyga.me/iauth/`. Changes to `repo/` or `site/` pushed directly to `main` also refresh GitHub Pages automatically.

---

## Technical Documentation

- [Architecture & Components](docs/architecture.md)
- [How Compatibility Works & Known Boundaries](docs/compatibility.md)
- [Local Daemon HTTP APIs, Runtime State & Diagnostics](docs/daemons-and-runtime.md)
- [Building & Deploying](docs/building-and-deploying.md)
- [AI Agent Guide](AGENTS.md)

---

## Credits

iAuth is built for [iDroid](https://github.com/tiann/iDroid) by [tiann/iauth](https://github.com/tiann/iauth) and links these open-source projects:

- [iOSStore](https://github.com/WindySha/iOSStore) by WindySha (MIT): on-device iCloud qualification (NAC) and the offline FairPlay decryption engine
- [apple-auth](https://github.com/apple-auth/apple-auth) (MIT): Anisette provisioning and Apple Account / App Store request signing
- [Unicorn](https://github.com/unicorn-engine/unicorn) (GPL-2.0-or-later): ARM64 CPU emulation for on-device NAC
- [Mbed TLS](https://github.com/Mbed-TLS/mbedtls) (Apache-2.0): cryptography

iOSStore's FairPlay support in turn builds on work from [ipatool-rs](https://github.com/everettjf/ipatool-rs), [ipatool](https://github.com/majd/ipatool), [UnfairPlay](https://github.com/DrWhax/unfairplay), [ipadecrypt](https://github.com/londek/ipadecrypt), and [fairplay-decrypt](https://github.com/EthanArbuckle/fairplay-decrypt). `ipatool-rs` and `ipadecrypt` can also export the authorization files that iAuth imports.

Thanks to all upstream authors and contributors.

---

## License

Licensed under [GPL-3.0-or-later](LICENSE). See [docs/architecture.md](docs/architecture.md#repository--license-hygiene) for third-party dependency licenses and repository hygiene details.
