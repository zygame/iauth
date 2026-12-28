# SPDX-License-Identifier: GPL-3.0-or-later
import plistlib
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TweakFilterTests(unittest.TestCase):
    def test_every_hooked_process_loads_the_tweak(self):
        """ElleKit loads AuthCompat.dylib only where the filter allows it."""
        plist = ROOT / "pkg/var/jb/usr/lib/TweakInject/AuthCompat.plist"
        rules = plistlib.loads(plist.read_bytes())["Filter"]
        allowed = set(rules["Executables"])
        if "com.apple.purplebuddy" in rules["Bundles"]:
            allowed.add("Setup")  # the bundle's executable
        for name in ("function_hooks.mm", "auth_compat.mm"):
            source = (ROOT / "src" / name).read_text(encoding="utf-8")
            lists = re.findall(r"k(?:Auth|Keychain|Store)Procs\[\] = \{(.*?)\};", source, re.S)
            self.assertEqual(len(lists), 2, name)
            hooked = set(re.findall(r'"([^"]+)"', "".join(lists)))
            self.assertEqual(hooked - allowed, set(), name)


if __name__ == "__main__":
    unittest.main()
