#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Install iauth into the selected iDroid guest over adb."""
import argparse
import plistlib
import shlex
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPS = {"panel": "dev.idroid.panel", "o3": "dev.idroid.o3"}
GUESTS = {
    "phone": ("iPhone14,7", "24B156", "files"),
    "duo": ("iPhone19,4", "24B91034", "files/duo"),
}


def shell(*args, stdin=None):
    # adb honors ANDROID_SERIAL. Quote once for the Android shell.
    command = " ".join(shlex.quote(str(arg)) for arg in args)
    return subprocess.run(["adb", "shell", "-T", command], check=True,
                          stdin=stdin or subprocess.DEVNULL, stdout=subprocess.PIPE).stdout


def make_runner(app):
    probe = subprocess.run(["adb", "shell", "-T", f"run-as {shlex.quote(app)} true"],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if probe.returncode == 0:
        def run_as(*cmd, **kwargs):
            return shell("run-as", app, *cmd, **kwargs)
        return run_as

    print(f"==> {app} is not debuggable; falling back to su...", flush=True)
    uid_probe = subprocess.run(
        ["adb", "shell", "-T", f"su -c {shlex.quote(f'stat -c %u /data/user/0/{app}/files')}"],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    uid = uid_probe.stdout.decode().strip()
    if uid_probe.returncode != 0 or not uid.isdigit():
        raise SystemExit(
            f"Cannot access {app} via run-as or su. Use Sileo/Irisin inside the selected guest for non-rooted release APKs."
        )

    def run_su(*cmd, **kwargs):
        inner = f"cd /data/user/0/{app} && " + " ".join(shlex.quote(str(a)) for a in cmd)
        return shell("su", uid, "-c", inner, **kwargs)
    return run_su


def detect_bootstrap(run, root):
    try:
        raw = run("sh", "-ec", r'''
            root=$1
            if grep -q '/\.jbroot-' "$root/private/var/db/idroid/bootstrap.plist" 2>/dev/null; then
                for d in "$root"/private/var/containers/Bundle/Application/.jbroot-*; do
                    [ -d "$d" ] || continue
                    jbroot="/${d#$root/}"
                    printf 'roothide\t%s\t%s\tiphoneos-arm64e\t\n' "$jbroot" "$d"
                    exit 0
                done
            fi
            if [ -d "$root/private/var/jb/usr" ] || [ -f "$root/private/var/jb/Library/dpkg/status" ]; then
                printf 'rootless\t/var/jb\t%s/private/var/jb\tiphoneos-arm64\t/var/jb\n' "$root"
                exit 0
            fi
            exit 1
        ''', "detect", root)
    except subprocess.CalledProcessError:
        raise SystemExit(
            f"No bootstrap in {root}; complete Sileo/Irisin setup in this guest first."
        ) from None
    parts = raw.decode().rstrip("\r\n").split("\t")
    if len(parts) != 5:
        raise SystemExit(f"Unexpected bootstrap detection output for {root}: {raw!r}")
    return tuple(parts)


def deploy(args):
    app = APPS[args.app]
    model, build, home = GUESTS[args.guest]
    root = home + "/root"

    run = make_runner(app)

    if args.build:
        subprocess.run([str(ROOT / "build.sh")], check=True)

    selected = run("sh", "-ec", 'if [ -f files/device ]; then cat files/device; fi').decode().strip()
    if (selected or "iPhone14,7") != model:
        raise SystemExit(f"Select {model} in {app} before deploying.")
    info = plistlib.loads(run("cat", root + "/System/Library/CoreServices/SystemVersion.plist"))
    actual = (info.get("ProductVersion"), info.get("ProductBuildVersion"))
    if actual != ("27.2.1", build):
        raise SystemExit(f"Expected iOS 27.2.1 ({build}) in {root}, got {actual}")

    if args.app == "o3":
        # O3 stores independent per-model switches. Read only those boolean entries.
        entries = run("sh", "-ec", """
            grep -F -e "sileo_enabled_$1" -e "tweaks_enabled_$1" shared_prefs/panel.xml ||
                test "$?" = 1
        """, "settings", model)
        prefs = ET.fromstring(b"<map>" + entries + b"</map>")
        enabled = {item.get("name") for item in prefs.findall("boolean") if item.get("value") == "true"}
        if not {"sileo_enabled_" + model, "tweaks_enabled_" + model} <= enabled:
            raise SystemExit(f"Enable both Sileo and Tweaks for {model} in O3 first.")

    mode, jbroot, android_jb, arch, prefix = detect_bootstrap(run, root)

    paths = shell("pm", "path", app).decode().splitlines()
    base = next((p[8:] for p in paths if p.startswith("package:/") and p.endswith("/base.apk")), None)
    if not base:
        raise SystemExit(f"Cannot find base.apk for {app}")
    kernel = str(Path(base).parent / "lib/arm64/libikernel.so")
    run("sh", "-ec", '''
        test -x "$1" || { echo "Missing arm64 libikernel.so" >&2; exit 1; }
        if { [ "$4" = "rootless" ] && [ -e "$2/.sileo-installing" ]; } ||
           [ ! -f "$3/Library/dpkg/status" ] || [ ! -x "$3/usr/bin/dpkg" ]; then
            echo "Complete Sileo/Irisin setup in this guest first" >&2
            exit 1
        fi
    ''', "check", kernel, home, android_jb, mode)
    print(f"Target: {app} / {model} / {build} / {root} ({arch})", flush=True)
    if args.check:
        return

    control = dict(line.split(": ", 1) for line in (ROOT / "DEBIAN/control").read_text().splitlines()
                   if ": " in line and not line.startswith(" "))
    package, version = control["Package"], control["Version"]
    deb = ROOT / "out" / f"{package}_{version}_{arch}.deb"
    if not deb.is_file():
        raise SystemExit(f"Missing {deb}. Run ./build.sh or use --build.")

    # Stream into private storage. Android cannot follow guest-absolute /var links.
    with deb.open("rb") as data:
        shell("am", "force-stop", app)
        try:
            run("sh", "-c", '''
                for p in $(ps -o pid= -u $(id -u) 2>/dev/null || true); do
                    [ "$p" = "$$" ] && continue
                    [ "$p" = "$PPID" ] && continue
                    comm=$(cat "/proc/$p/comm" 2>/dev/null || true)
                    case "$comm" in
                        sh|run-as|su|ps|cat|grep) continue ;;
                        *libikernel*|*ikernel*|launchd|idroid-anisette*|idroid-nacd*|idroid-fairplay*)
                            kill -9 "$p" 2>/dev/null || true
                            ;;
                    esac
                done
            ''')
        except subprocess.CalledProcessError:
            pass
        result = run("sh", "-ec", '''
            kernel=$1 home=$2 jbroot=$3 android_jb=$4 prefix=$5 package=$6
            mkdir -p "$home/dev/dpkg"
            [ -d "$android_jb/tmp" ] || { mkdir -p "$android_jb/tmp"; chmod 1777 "$android_jb/tmp"; }
            stage=$(mktemp -d "$android_jb/tmp/iauth.XXXXXXXX")
            trap 'rm -f "$stage/pkg.deb"; rmdir "$stage"' EXIT
            cat > "$stage/pkg.deb"
            # The switch was --sileo up to iDroid 0.12.0; an unknown one makes ikernel exit.
            packages=--packages
            grep -q -e --packages "$kernel" || packages=--sileo
            guest_dpkg() {
                "$kernel" --root "$home/root" --scratch "$home/dev/dpkg" \\
                    --panel-port 0 "$packages" "$jbroot/usr/bin/dpkg" "$@"
            }
            if ! guest_dpkg -s ellekit 2>/dev/null | grep -q '^Status: install ok installed'; then
                echo "error: ElleKit is not installed; install it in Sileo/Irisin first" >&2
                exit 1
            fi
            guest_dpkg --no-triggers -i "$prefix/tmp/${stage##*/}/pkg.deb" >&2
            guest_dpkg -s "$package"
        ''', "install", kernel, home, jbroot, android_jb, prefix, package, stdin=data)
    fields = set(result.decode().splitlines())
    expected = {
        f"Package: {package}",
        "Status: install ok installed",
        f"Version: {version}",
        f"Architecture: {arch}",
    }
    if not expected <= fields:
        raise SystemExit("Guest dpkg did not confirm the expected package, status, version and architecture")
    print(f"Installed {package} {version} ({arch})")
    if not args.no_launch:
        shell("am", "start", "-n", app + "/dev.idroid.panel.MainActivity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", choices=APPS, default="panel")
    parser.add_argument("--guest", choices=GUESTS, default="phone")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="only check deployment prerequisites")
    mode.add_argument("--build", action="store_true")
    parser.add_argument("--no-launch", action="store_true")
    try:
        deploy(parser.parse_args())
    except (ET.ParseError, OSError, plistlib.InvalidFileException, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Deployment failed: {error}\n")


if __name__ == "__main__":
    main()
