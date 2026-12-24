#!/usr/bin/env python3
"""Tests for tools/validate_scaffold.py, including the regression that
motivated it: a .uproject declaring a C++ module with no Source tree.
Run: python3 -m unittest discover -s tools -p 'test_*.py'
"""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import validate_scaffold

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestValidateScaffold(unittest.TestCase):
    def test_real_scaffold_passes(self):
        self.assertEqual(validate_scaffold.validate(ROOT), [])

    def _copy_scaffold(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        for name in os.listdir(ROOT):
            src = os.path.join(ROOT, name)
            if os.path.isfile(src):
                shutil.copy(src, tmp)
        shutil.copytree(os.path.join(ROOT, "Config"),
                        os.path.join(tmp, "Config"))
        return tmp

    def test_declared_module_without_source_fails(self):
        tmp = self._copy_scaffold()
        path = os.path.join(tmp, "RichGangRoom.uproject")
        project = json.load(open(path))
        project["Modules"] = [{"Name": "RichGangRoom", "Type": "Runtime",
                               "LoadingPhase": "Default"}]
        json.dump(project, open(path, "w"))
        failures = validate_scaffold.validate(tmp)
        self.assertTrue(any("no Source" in f or "does not exist" in f
                            for f in failures), failures)

    def test_hardcoded_signalling_url_fails(self):
        tmp = self._copy_scaffold()
        ini = os.path.join(tmp, "Config", "DefaultEngine.ini")
        with open(ini, "a") as fh:
            fh.write("\nSignallingServerURL=wss://example.invalid:8888\n")
        failures = validate_scaffold.validate(tmp)
        self.assertTrue(any("signalling URL" in f for f in failures),
                        failures)

    def test_engine_version_drift_fails(self):
        tmp = self._copy_scaffold()
        path = os.path.join(tmp, "RichGangRoom.uproject")
        project = json.load(open(path))
        project["EngineAssociation"] = "5.3"
        json.dump(project, open(path, "w"))
        failures = validate_scaffold.validate(tmp)
        self.assertTrue(any("engine versions" in f for f in failures),
                        failures)


if __name__ == "__main__":
    unittest.main()
