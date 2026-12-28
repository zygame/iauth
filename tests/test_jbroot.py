# SPDX-License-Identifier: GPL-3.0-or-later
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("jbroot_test.c")


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class JbrootTests(unittest.TestCase):
    def test_root_of_each_bootstrap(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "jbroot_test"
            subprocess.run(
                ["cc", "-Wall", "-Wextra", "-Werror", str(SOURCE), "-o", str(binary), "-ldl"],
                check=True,
            )
            env = {k: v for k, v in os.environ.items() if k != "IDROID_JB_ROOT"}
            result = subprocess.run([str(binary)], env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout)


if __name__ == "__main__":
    unittest.main()
