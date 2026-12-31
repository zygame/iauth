# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks that every text the iAuth app shows exists, with the same placeholders, in every language."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "pkg/var/jb/Applications/AppleAuthImporter.app"
STRING = r'"((?:[^"\\]|\\.)*)"'
# The languages iDroid itself is translated into.
LANGUAGES = {
    "ar", "bn", "cs", "de", "en", "es", "fil", "fr", "hi", "id", "it", "ja", "ko", "ms", "nl",
    "pl", "pt-BR", "ro", "ru", "th", "tr", "uk", "vi", "zh-Hans", "zh-Hant",
}


def strings(path):
    pairs = {}
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        match = re.fullmatch(STRING + " = " + STRING + ";", line)
        if not match:
            raise AssertionError(f"{path}:{number}: not a strings entry")
        if match[1] in pairs:
            raise AssertionError(f"{path}:{number}: duplicate key")
        pairs[match[1]] = match[2]
    return pairs


class AppLocalizations(unittest.TestCase):
    def test_languages(self):
        self.assertEqual({p.name.removesuffix(".lproj") for p in APP.glob("*.lproj")}, LANGUAGES)

    def test_every_text_is_translated(self):
        app = (ROOT / "src/idroid_importer.m").read_text(encoding="utf-8")
        used = set(re.findall(r"IDroidText\(@" + STRING, app))
        hook = (ROOT / "src/auth_compat.mm").read_text(encoding="utf-8")
        for function in ("static id ask_for_configurator_sign_in(id response) {",
                         "static void explain_unsupported_device(UIAlertController* alert) {"):
            body = hook[hook.index(function):]
            texts = re.findall(r"NSString\* (?:title|body|guide) = @" + STRING, body[:body.index("\n}")])
            self.assertGreaterEqual(len(texts), 2)
            used |= set(texts)
        self.assertGreater(len(used), 70)
        for language in sorted(LANGUAGES):
            with self.subTest(language=language):
                pairs = strings(APP / f"{language}.lproj/Localizable.strings")
                self.assertEqual(set(pairs), used)
                for key, value in pairs.items():
                    self.assertTrue(value.strip(), key)
                    self.assertEqual(re.findall(r"%\w*[@d]", value), re.findall(r"%\w*[@d]", key), key)
                    if language == "en":
                        self.assertEqual(value, key)
                info = strings(APP / f"{language}.lproj/InfoPlist.strings")
                self.assertEqual(set(info), {"NSLocalNetworkUsageDescription"})

    def test_no_text_bypasses_the_tables(self):
        app = (ROOT / "src/idroid_importer.m").read_text(encoding="utf-8")
        self.assertIsNone(re.search("[\u3000-\u30ff\u4e00-\u9fff]", app))


if __name__ == "__main__":
    unittest.main()
