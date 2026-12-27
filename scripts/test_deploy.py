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
        self.write("DEBIAN/control", "Package: test\nVersion: 1\nArchitecture: iphoneos-arm64\n")
        self.write("out/test_1_iphoneos-arm64.deb", "payload")
        self.write("lib/arm64/libikernel.so", '''#!/bin/sh
set -eu
echo "$@" >> calls
if [ "$9" = --no-triggers ] && [ "$10" = -i ]; then
    test "$(cat "$2/private${11}")" = payload
else
    printf 'Package: test\nStatus: install ok installed\nVersion: 1\n'
fi
''')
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

    def guest(self, home="files/duo", build="24B91034"):
        if home == "files/duo":
            self.write("files/device", "iPhone19,4\n")
        model = "iPhone19,4" if home == "files/duo" else "iPhone14,7"
        self.write("shared_prefs/panel.xml", "".join(
            f'<boolean name="{key}_enabled_{model}" value="true" />\n'
            for key in ("sileo", "tweaks")))
        root = home + "/root/"
        info = dict(ProductVersion="27.2.1", ProductBuildVersion=build)
        self.write(root + "System/Library/CoreServices/SystemVersion.plist", plistlib.dumps(info).decode())
        self.write(root + "private/var/jb/Library/dpkg/status", "")
        self.write(root + "private/var/jb/usr/bin/dpkg", "")

    def test_duo(self):
        self.guest()
        deploy.deploy(self.args)
        calls = Path("calls").read_text()
        self.assertIn("force-stop dev.idroid.o3", calls)
        self.assertIn("--root files/duo/root --scratch files/duo/dev/dpkg", calls)
        self.assertIn("--no-triggers -i /var/jb/tmp/iauth.", calls)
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


if __name__ == "__main__":
    unittest.main()
