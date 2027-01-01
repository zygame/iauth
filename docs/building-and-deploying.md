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

## Building the `.deb` Packages (`./build.sh`)

```sh
./build.sh
```

What `./build.sh` does:
1. Reads `Version:` from `DEBIAN/control` (single source of truth, passed as `-DIDROID_PKG_VERSION`).
2. Calls `./build_deps.sh` if static libraries are not yet cached.
3. Compiles and ad-hoc signs (`codesign -f -s -`):
   - `idroid-anisetted`, `AuthCompat.dylib`, `idroid-auth-selftest` (with `selftest.entitlements`) as `arm64e`
   - `idroid-nacd` as pure `arm64` non-PAC
   - `idroid-fairplayd` as pure `arm64` non-PAC (no JIT; offline FairPlay decrypt)
   - `AppleAuthImporter.app` as `arm64e` UIKit, installed at `<jbroot>/Applications/`
4. Copies static plists from `pkg/var/jb/` and validates them with `plutil -lint`. The result is `out/payload/`, laid out from the bootstrap's root.
5. Packs it twice, setting `Architecture:` and the paths in the LaunchDaemon plists:
   - `out/dev.idroid.ext.appleauth_<Version>_iphoneos-arm64.deb` with the files under `/var/jb` (rootless)
   - `out/dev.idroid.ext.appleauth_<Version>_iphoneos-arm64e.deb` with the files at `/` (RootHide)

The package architecture names the bootstrap, not the CPU type of the binaries. See [Bootstraps](architecture.md#bootstraps).

## Deploying to an Android Device (`./deploy.sh`)

```sh
# Build + push + stop iDroid + install via guest dpkg + relaunch app:
ANDROID_SERIAL=<device-serial> ./deploy.sh --build

# Deploy an already-built .deb without rebuilding:
ANDROID_SERIAL=<device-serial> ./deploy.sh

# Install without automatically relaunching dev.idroid.panel:
ANDROID_SERIAL=<device-serial> ./deploy.sh --no-launch
```

`./deploy.sh` delegates to `scripts/deploy.py` (tested by `scripts/test_deploy.py`), supporting `--app {panel,o3}`, `--guest {phone,duo}`, `--check`, `--build`, and `--no-launch`. For O3 1513 (`dev.idroid.o3`), select iPhone Duo (`iPhone19,4` / `24B91034` / `files/duo/root`) and enable both Sileo/Irisin and Tweaks for that model first.

The deployer uses `run-as` (falling back to root `su` on rooted devices for non-debuggable release APKs), auto-detects RootHide (`.jbroot-*` / `iphoneos-arm64e`) or rootless (`/var/jb` / `iphoneos-arm64`), stops the app and lingering guest daemons (`idroid-anisette*`, `idroid-nacd*`, `idroid-fairplay*`), detects whether `libikernel.so` expects `--packages` or `--sileo`, verifies `ellekit` is installed, installs offline via `dpkg --no-triggers -i` (skipping offline `uicache` triggers so the `.wake` FIFO does not block while iDroid is stopped), verifies `Package`/`Status`/`Version`/`Architecture`, cleans up temporary files, and relaunches the app.

Fork release `0.9.0-duo1` merges upstream `tiann/iauth v0.9.0` (`52fdb79`) and keeps the fork's one-time legacy GSA profile invalidation (`gsa_prov_headers_version`) on top of upstream's Xcode provisioning headers. ElleKit (`>= 1.2`) must already be installed because `dpkg` does not download dependencies. Alternatively, copy the matching `.deb` into the device and install it through Irisin/Sileo or `dpkg -i` inside booted iOS, then reboot iDroid / O3.

## Automated Release & APT Repository Publishing (GitHub Actions)

Building `.deb` packages and publishing GitHub Releases are automated via GitHub Actions:

- **`.github/workflows/release.yml`** (`macos-15`, overridable via the `runner` workflow_dispatch input):
  1. Triggered automatically on pushing a `v*` tag (e.g. `git tag v0.9.0-duo1 && git push origin v0.9.0-duo1`) or manually via **Actions → Build & Release → Run workflow** (with an optional build-only dry-run mode).
  2. Verifies the tag matches `Version:` in `DEBIAN/control`, caches compiled `deps/` + `build/deps/`, runs `./build.sh`, checks `arm64` (`idroid-nacd`, `idroid-fairplayd`) vs `arm64e` (`idroid-anisetted`, `AuthCompat.dylib`, `idroid-auth-selftest`, `AppleAuthImporter.app`) architectures and the paths in both packages, uploads the `.deb` artifacts, and creates/updates the GitHub Release with both `.deb` assets.
  3. Invokes `.github/workflows/sileo-repo.yml` (upstream deploys GitHub Pages at `https://iauth.cc/`; this fork publishes adapted Xcode-built `.deb` packages to `https://new.zyga.me/iauth/`).
- **`.github/workflows/sileo-repo.yml`** (`ubuntu-latest`):
  - Downloads `.deb` release assets (and indexes upstream ElleKit external URLs), runs `scripts/build_sileo_repo.py` to generate `Packages`, `Packages.{gz,bz2,xz}`, `Release`, and native depictions (`repo/depiction/*.json`), and renders the website from `site/`.

Typical release flow for this fork:
1. Bump `Version:` in `DEBIAN/control`, commit, and push to `main`.
2. Tag and push: `git tag v<Version> && git push origin v<Version>` (or trigger **Build & Release** manually in GitHub Actions).
3. Publish only the adapted Xcode-built `.deb` package(s) to `https://new.zyga.me/iauth/` via `scripts/build_sileo_repo.py`.

To test repository generation locally against built packages:

```sh
python3 scripts/build_sileo_repo.py \
  --debs-dir out \
  --out-dir out/repo \
  --static-dir repo \
  --site-dir site
python3 -m http.server -d out/repo   # then open http://localhost:8000/
python3 -m unittest discover -s tests      # links, anchors, translations, structured data
```

### Website (`site/`)

`scripts/build_site.py` (standard library only) turns `site/` into the pages of `https://iauth.cc/`, with the version, sizes and SHA-256 values of the newest `.deb` packages filled in:

- `site/pages/en/*.html` and `site/pages/zh/*.html` hold one page each: `title`, `description`, `heading`, `nav`, `lede` and `updated`, a `---` line, then the HTML. Change both languages together and set `updated`, which becomes `lastmod` in the sitemap; the tests fail if the sections of the two differ.
- `site/site.json` has the interface strings and the order of the guides. A new guide is a file in each language plus its name there.
- A `<section data-faq>` or `<details data-faq>` also becomes a question in the page's `FAQPage` data. Canonical and `hreflang` links, breadcrumbs, `sitemap.xml` and `robots.txt` are generated. `site/llms.txt` is a summary for AI tools: update it when a fact on the pages changes.
- CSS, script, icons and share images are in `repo/assets/`; `site/og.html` is the source of the share images.
