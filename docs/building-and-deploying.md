# Building & Deploying

## Prerequisites

- macOS with Xcode iOS SDK (`xcrun --sdk iphoneos --show-sdk-path`, targeting `iOS 27.0+`)
- `cmake`, `git`, `curl`, `python3` (optional: `ninja` for faster Unicorn builds)
- `adb` (only required for deploying to a connected Android device with `./deploy.sh`)

## Dependency Fetching (`./fetch_deps.sh`)

Third-party sources are fetched and verified automatically by `./fetch_deps.sh` (invoked automatically by `./build_deps.sh` and `./build.sh`) into `deps/` (git-ignored):

| Dependency | Pinned Ref / Verification | License | Notes |
| --- | --- | --- | --- |
| `apple-auth/apple-auth` | `v0.1.3` (`98c862f7bebc...`) | MIT | Patched with `patches/apple-auth-per-dsid.patch` for per-DSID Store V1 (`X-Apple-MD`). |
| `WindySha/iOSStore` | `9883225cbacb...` | MIT | `core`/`emu`/`assets`/`sap` subset used by `idroid-nacd`; `fairplay`/`current` offline-decrypt subset used by `idroid-fairplayd`. |
| `unicorn-engine/unicorn` | `v2.1.1` (`d568885d64c8...`) | GPL-2.0-or-later | Built for `aarch64` target only. |
| `Mbed-TLS/mbedtls` | `3.6.2` (SHA-256 verified) | Apache-2.0 | Crypto + X.509 static libraries. |

## Cross-Compilation (`./build_deps.sh`)

`./build_deps.sh` caches static libraries under `build/deps/lib/`:

- **`arm64e`** (`-arch arm64e -miphoneos-version-min=27.0`):
  - `libmbedcrypto.a`, `libmbedx509.a`
  - `libapple_auth.a`
- **Pure `arm64` non-PAC** (`-target arm64-apple-ios27.0`):
  - `libunicorn_arm64.a`: Patched in a temporary build directory to disable `USE_MAP_JIT`, shrink `DEFAULT_CODE_GEN_BUFFER_SIZE_1` to `32 MiB`, allocate `PROT_READ | PROT_WRITE`, and toggle `mprotect(RW <-> RX)` for strict W^X on iOS `arm64`. Verified with `lipo -info` to ensure no `arm64e` slice.
  - `libipa_nac_ios.a`: Compiled from the `iOSStore` `core`, `emu`, `assets`, and `sap` sources.
  - `libipa_fairplay_ios.a`: Compiled from the `iOSStore` `fairplay/*` (including `current/*`) and `core/plist.cpp` sources. It links with the `libipa_nac_ios.a` core objects in `idroid-fairplayd`; its host test suite is iOSStore's `tests/fairplay` (public vectors + synthetic encrypted IPA).

To force a clean rebuild of cached dependencies, remove `build/deps/`.

## Building the `.deb` (`./build.sh`)

```sh
./build.sh
```

What `./build.sh` does:
1. Reads `Version:` from `DEBIAN/control` (single source of truth, passed as `-DIDROID_PKG_VERSION`).
2. Calls `./build_deps.sh` if static libraries are not yet cached.
3. Compiles and ad-hoc signs (`codesign -f -s -`):
   - `idroid-anisetted`, `TweakInject.dylib`, `AuthCompat.dylib`, `idroid-auth-selftest` (with `selftest.entitlements`) as `arm64e`
   - `idroid-nacd` as pure `arm64` non-PAC
   - `idroid-fairplayd` as pure `arm64` non-PAC (no JIT; offline FairPlay decrypt)
   - `AppleAuthImporter.app` as `arm64e` UIKit, installed at `/var/jb/Applications/`
4. Copies static plists from `pkg/var/` and validates them with `plutil -lint`.
5. Packs `out/dev.idroid.ext.appleauth_<Version>_iphoneos-arm64.deb`.

## Deploying to an Android Device (`./deploy.sh`)

```sh
# Build + push + stop iDroid + install via guest dpkg + relaunch app:
ANDROID_SERIAL=<device-serial> ./deploy.sh --build

# Deploy an already-built .deb without rebuilding:
ANDROID_SERIAL=<device-serial> ./deploy.sh

# Install without automatically relaunching dev.idroid.panel:
ANDROID_SERIAL=<device-serial> ./deploy.sh --no-launch
```

Python 3 and adb are required. Defaults are `--app panel --guest phone`.
For O3 1513 use `--app o3` (dev.idroid.o3) and select the corresponding guest
in the app first. Enable Sileo and Tweaks for that model, finish setup and
save your work. Exit safe mode. The installer stops the entire Android app.

| Guest | Model | iOS 27.2.1 build | Android guest root |
|---|---|---|---|
| phone | iPhone14,7 | 24B156 | files/root |
| duo | iPhone19,4 | 24B91034 | files/duo/root |

```sh
./deploy.sh --app o3 --guest duo --check
./deploy.sh --app o3 --guest duo --no-launch
python3 -B scripts/test_deploy.py
```

The read-only check needs no deb. For installation place the matching release
deb in `out/` using the filename from build.sh, or add `--build` on macOS.
`scripts/deploy.py` replaces the shell flow with the same steps: it uses adb
`run-as` (falling back to `su` on rooted devices for non-debuggable APKs), stops
running `dev.idroid.panel` and lingering guest daemons before install (including
`idroid-fairplayd`), checks the selected guest and SystemVersion, O3 switches,
kernel and dpkg, streams the package into private guest storage, installs it
offline via `libikernel.so --sileo /var/jb/usr/bin/dpkg --no-triggers -i`
(skipping offline `uicache` triggers so the `.wake` FIFO does not block while
iDroid is stopped; iDroid re-syncs `/var/jb/Applications/*.app` automatically on
boot), and checks the installed version and status before relaunch. For a
non-rooted release APK without `run-as`, use Sileo inside the selected guest
(`https://new.zyga.me/iauth/`) instead.

O3's Duo loader accepts arm64 and arm64e alongside arm64e_x1. Keep the existing
architecture split. Fork release `0.6.0-duo1` merges upstream `tiann/iauth v0.6.0`
(Apple Configurator fallback, per-device serial, GSA reprovision loop fix `#6`,
Sileo output-dir overlap guard `#8`, offline FairPlay decryption with the iAuth
importer app, and the bilingual documentation website) with `scripts/deploy.py`
(`su` fallback, lingering daemon cleanup, `--no-triggers` install, and
`scripts/test_deploy.py`).
Mock tests cover deployment only. On O3 1513 / iPhone Duo (`iPhone19,4` / `24B91034`),
installation and daemon initialization (`identity.json`, `gsa_profile.bin`,
`store_profile.bin`, `AppleAccount_26A434`) have been verified; full iCloud and
App Store end-to-end testing is ongoing, and the v0.6.0 FairPlay / iAuth
additions have not yet been exercised on the Duo. On hardware boot normally and
run `/var/jb/usr/libexec/idroid-auth-selftest` before testing account services.
If Sileo fails to persist newly added repos into `sileo.sources` on O3 Duo,
add the source entry via ADB or install via `./deploy.sh --app o3 --guest duo`.

Alternatively, copy the `.deb` into the device and install it through Sileo or `dpkg -i` inside booted iOS, then reboot iDroid.

## Automated Release & Sileo Repository Publishing (GitHub Actions)

Building `.deb` packages and publishing GitHub Releases are automated via GitHub Actions:

- **`.github/workflows/release.yml`** (`macos-latest`):
  1. Triggered automatically on pushing a `v*` tag (e.g. `git tag v0.6.0-duo1 && git push origin v0.6.0-duo1`) or manually via **Actions → Build & Release → Run workflow** (with an optional build-only dry-run mode).
  2. Verifies the tag matches `Version:` in `DEBIAN/control`, caches compiled `deps/` + `build/deps/`, runs `./build.sh`, checks `arm64` (`idroid-nacd`, `idroid-fairplayd`) vs `arm64e` (`idroid-anisetted`, `TweakInject.dylib`, `AuthCompat.dylib`, `idroid-auth-selftest`, `AppleAuthImporter.app`) architectures, uploads the `.deb` artifact, and creates/updates the GitHub Release.
  3. Invokes `.github/workflows/sileo-repo.yml` to deploy GitHub Pages (upstream uses `https://iauth.cc/`; this fork publishes adapted Xcode-built `.deb` packages and the bilingual website to the self-hosted Sileo repo at `https://new.zyga.me/iauth/`).
- **`.github/workflows/sileo-repo.yml`** (`ubuntu-latest`):
  - Downloads all `.deb` release assets, runs `scripts/build_sileo_repo.py` to generate `Packages`, `Packages.{gz,bz2,xz}`, `Release`, and Sileo Native Depictions (`repo/depiction/*.json`), renders the website from `site/`, and deploys it.

Typical release flow for this fork:
1. Bump `Version:` in `DEBIAN/control`, commit, and push to `feat/o3-iphone-duo`.
2. Tag and push: `git tag v<Version> && git push origin v<Version>` (or trigger **Build & Release** manually in GitHub Actions).
3. Publish only the adapted Xcode-built `.deb` to `https://new.zyga.me/iauth/` via `scripts/build_sileo_repo.py`.

To test Sileo repository generation locally against built packages:

```sh
python3 scripts/build_sileo_repo.py \
  --debs-dir out \
  --out-dir out/sileo-repo \
  --static-dir repo \
  --site-dir site
python3 -m http.server -d out/sileo-repo   # then open http://localhost:8000/
python3 -m unittest discover -s tests      # links, anchors, translations, structured data
```

### Website (`site/`)

`scripts/build_site.py` (standard library only) turns `site/` into the pages of the Sileo repository website (upstream: `https://iauth.cc/`, this fork: `https://new.zyga.me/iauth/`), with the version, size and SHA-256 of the newest `.deb` filled in:

- `site/pages/en/*.html` and `site/pages/zh/*.html` hold one page each: `title`, `description`, `heading`, `nav`, `lede` and `updated`, a `---` line, then the HTML. Change both languages together and set `updated`, which becomes `lastmod` in the sitemap; the tests fail if the sections of the two differ.
- `site/site.json` has the interface strings and the order of the guides. A new guide is a file in each language plus its name there.
- A `<section data-faq>` or `<details data-faq>` also becomes a question in the page's `FAQPage` data. Canonical and `hreflang` links, breadcrumbs, `sitemap.xml` and `robots.txt` are generated. `site/llms.txt` is a summary for AI tools: update it when a fact on the pages changes.
- CSS, script, icons and share images are in `repo/assets/`; `site/og.html` is the source of the share images.