# SPDX-License-Identifier: GPL-3.0-or-later
import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import deploy


class Deployment(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.base)
        context = patch.object(deploy, "ROOT", self.base)
        context.start()
        self.addCleanup(context.stop)
        self.write("DEBIAN/control", "Package: test\nVersion: 1\nArchitecture: iphoneos-arm64\nDepends: ellekit (>= 1.2)\n")
        self.write("out/test_1_iphoneos-arm64.deb", "payload-arm64")
        self.write("out/test_1_iphoneos-arm64e.deb", "payload-arm64e")
        self.write_kernel(supports_packages=False, has_ellekit=True)
        self.write("adb", '''#!/bin/sh
set -eu
test "$1 $2" = "shell -T"
run_as() { shift; "$@"; }
pm() { echo "package:$PWD/base.apk"; }
am() { echo "$@" >> calls; }
eval "$(printf '%s' "$3" | sed 's/^run-as /run_as /')"
''')
        env = patch.dict(os.environ, PATH=str(self.base) + ":" + os.environ["PATH"])
        env.start()
        self.addCleanup(env.stop)
        self.args = SimpleNamespace(app="o3", guest="duo", check=False,
                                              build=False, no_launch=False)

    def write(self, path, data):
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)
        path.chmod(0o755)

    def write_kernel(self, *, supports_packages=False, has_ellekit=True):
        flag_comment = "# supports --packages\n" if supports_packages else ""
        ellekit_out = "Package: ellekit\nStatus: install ok installed\nVersion: 1.2\n" if has_ellekit else ""
        self.write("lib/arm64/libikernel.so", f'''#!/bin/sh
set -eu
{flag_comment}echo "$@" >> calls
root="$2"
dpkg_bin="$8"
case "$dpkg_bin" in
    /var/jb/*)
        jb="$root/private/var/jb"
        arch="iphoneos-arm64"
        want="payload-arm64"
        prefix="/var/jb"
        ;;
    */.jbroot-*/*)
        jb="$root${{dpkg_bin%/usr/bin/dpkg}}"
        arch="iphoneos-arm64e"
        want="payload-arm64e"
        prefix=""
        ;;
    *)
        echo "unexpected dpkg path: $dpkg_bin" >&2
        exit 1
        ;;
esac
if [ "$9" = -s ] && [ "${{10}}" = ellekit ]; then
    printf %s "{ellekit_out}"
elif [ "$9" = --no-triggers ] && [ "${{10}}" = -i ]; then
    rel="${{11#$prefix}}"
    test "$(cat "$jb$rel")" = "$want"
elif [ "$9" = -s ] && [ "${{10}}" = test ]; then
    printf 'Package: test\nStatus: install ok installed\nVersion: 1\nArchitecture: %s\n' "$arch"
else
    echo "unexpected dpkg args: $9 ${{10:-}}" >&2
    exit 1
fi
''')

    def guest(self, home="files/duo", build="24B91034", roothide=False):
        if home == "files/duo":
            self.write("files/device", "iPhone19,4\n")
        model = "iPhone19,4" if home == "files/duo" else "iPhone14,7"
        self.write("shared_prefs/panel.xml", "".join(
            f'<boolean name="{key}_enabled_{model}" value="true" />\n'
            for key in ("sileo", "tweaks")))
        root = home + "/root/"
        info = dict(ProductVersion="27.2.1", ProductBuildVersion=build)
        self.write(root + "System/Library/CoreServices/SystemVersion.plist", plistlib.dumps(info).decode())
        if roothide:
            jbroot = "/private/var/containers/Bundle/Application/.jbroot-TEST1234"
            self.write(root + "private/var/db/idroid/bootstrap.plist", f"<string>{jbroot}</string>\n")
            jb = root + jbroot.lstrip("/")
        else:
            jb = root + "private/var/jb"
        self.write(jb + "/Library/dpkg/status", "")
        self.write(jb + "/usr/bin/dpkg", "")

    def test_duo(self):
        self.guest()
        deploy.deploy(self.args)
        calls = Path("calls").read_text()
        self.assertIn("force-stop dev.idroid.o3", calls)
        self.assertIn("--root files/duo/root --scratch files/duo/dev/dpkg --panel-port 0 --sileo /var/jb/usr/bin/dpkg --no-triggers -i /var/jb/tmp/", calls)
        self.assertIn("start -n dev.idroid.o3/dev.idroid.panel.MainActivity", calls)
        self.assertFalse(Path("files/root").exists())
        self.assertFalse(list(Path("files/duo/root/private/var/jb/tmp").iterdir()))

    def test_panel(self):
        self.guest("files", "24B156")
        self.args.app, self.args.guest, self.args.no_launch = "panel", "phone", True
        deploy.deploy(self.args)
        calls = Path("calls").read_text()
        self.assertIn("force-stop dev.idroid.panel", calls)
        self.assertIn("--root files/root", calls)
        self.assertNotIn("start -n", calls)

    def test_check(self):
        self.guest()
        self.args.check = True
        deploy.deploy(self.args)
        self.assertFalse(Path("calls").exists())

    def test_mismatch(self):
        with self.assertRaisesRegex(SystemExit, "Select"):
            deploy.deploy(self.args)
        self.guest(build="24B156")
        with self.assertRaisesRegex(SystemExit, "Expected"):
            deploy.deploy(self.args)
        self.assertFalse(Path("calls").exists())

    def test_wrong_settings(self):
        self.guest()
        self.write("shared_prefs/panel.xml", '<boolean name="tweaks_enabled_iPhone14,7" value="true" />')
        with self.assertRaisesRegex(SystemExit, "Enable both"):
            deploy.deploy(self.args)
        self.assertFalse(Path("calls").exists())

    def test_o3_phone(self):
        self.guest("files", "24B156")
        self.args.guest = "phone"
        deploy.deploy(self.args)
        self.assertIn("--root files/root", Path("calls").read_text())

    def test_incomplete_sileo(self):
        self.guest()
        self.write("files/duo/.sileo-installing", "")
        with self.assertRaises(subprocess.CalledProcessError):
            deploy.deploy(self.args)
        self.assertFalse(Path("calls").exists())

    def test_su_fallback(self):
        self.guest()
        self.write("adb", f'''#!/bin/sh
set -eu
test "$1 $2" = "shell -T"
run_as() {{ return 1; }}
su() {{
    if [ "$1" = -c ]; then
        echo "su_stat:$2" >> calls
        echo 10483
    else
        echo "su_uid:$1" >> calls
        shift 2
        cmd=$(printf '%s' "$1" | sed 's|/data/user/0/dev\\.idroid\\.o3|{self.base}|g')
        eval "$cmd"
    fi
}}
pm() {{ echo "package:$PWD/base.apk"; }}
am() {{ echo "$@" >> calls; }}
eval "$3"
''')
        deploy.deploy(self.args)
        calls = Path("calls").read_text()
        self.assertIn("su_stat:stat -c %u /data/user/0/dev.idroid.o3/files", calls)
        self.assertIn("su_uid:10483", calls)
        self.assertIn("force-stop dev.idroid.o3", calls)
        self.assertIn("--root files/duo/root --scratch files/duo/dev/dpkg", calls)
        self.assertIn("start -n dev.idroid.o3/dev.idroid.panel.MainActivity", calls)

    def test_roothide(self):
        self.write_kernel(supports_packages=True, has_ellekit=True)
        self.guest(roothide=True)
        deploy.deploy(self.args)
        calls = Path("calls").read_text()
        self.assertIn("--panel-port 0 --packages /private/var/containers/Bundle/Application/.jbroot-TEST1234/usr/bin/dpkg --no-triggers -i /tmp/", calls)
        self.assertNotIn("/var/jb/tmp/", calls)
        tmp_dir = Path("files/duo/root/private/var/containers/Bundle/Application/.jbroot-TEST1234/tmp")
        self.assertFalse(list(tmp_dir.iterdir()))

    def test_missing_ellekit(self):
        self.write_kernel(supports_packages=True, has_ellekit=False)
        self.guest(roothide=True)
        with self.assertRaises(subprocess.CalledProcessError):
            deploy.deploy(self.args)
        calls = Path("calls").read_text()
        self.assertIn("-s ellekit", calls)
        self.assertNotIn("-i ", calls)


if __name__ == "__main__":
    unittest.main()
