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
        shutil.copytree(os.path.join(ROOT, "tools"),
                        os.path.join(tmp, "tools"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        return tmp

    def _edit_uproject(self, tmp, mutate):
        path = os.path.join(tmp, "RichGangRoom.uproject")
        with open(path) as fh:
            project = json.load(fh)
        mutate(project)
        with open(path, "w") as fh:
            json.dump(project, fh)
        return validate_scaffold.validate(tmp)

    def _append(self, tmp, relpath, text):
        with open(os.path.join(tmp, relpath), "a") as fh:
            fh.write(text)
        return validate_scaffold.validate(tmp)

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

    # --- round 2: malformed shapes must fail, never crash ---
    def test_malformed_uproject_shapes_fail_without_crashing(self):
        cases = [
            lambda p: p.update(Plugins={"PixelStreaming": True}),
            lambda p: p.update(Modules="RichGangRoom"),
            lambda p: p.update(EngineAssociation=54),
            lambda p: p.update(Plugins=["PixelStreaming"]),
            lambda p: p.update(Plugins=[{"Name": "PixelStreaming",
                                         "Enabled": "yes"}]),
            lambda p: p.update(FileVersion=2),
        ]
        for mutate in cases:
            tmp = self._copy_scaffold()
            failures = self._edit_uproject(tmp, mutate)
            self.assertTrue(failures, mutate)

    def test_duplicate_plugin_entry_fails(self):
        tmp = self._copy_scaffold()
        failures = self._edit_uproject(tmp, lambda p: p.update(Plugins=[
            {"Name": "PixelStreaming", "Enabled": False},
            {"Name": "PixelStreaming", "Enabled": True}]))
        self.assertTrue(any("declared twice" in f for f in failures), failures)

    def test_module_name_path_traversal_rejected(self):
        tmp = self._copy_scaffold()
        failures = self._edit_uproject(tmp, lambda p: p.update(Modules=[
            {"Name": "../../etc", "Type": "Runtime",
             "LoadingPhase": "Default"}]))
        self.assertTrue(any("plain identifier" in f for f in failures), failures)

    def test_module_bad_type_and_phase_fail(self):
        tmp = self._copy_scaffold()
        failures = self._edit_uproject(tmp, lambda p: p.update(Modules=[
            {"Name": "RichGangRoom", "Type": "Banana",
             "LoadingPhase": "Whenever"}]))
        self.assertTrue(any("module type" in f for f in failures), failures)
        self.assertTrue(any("LoadingPhase" in f for f in failures), failures)

    # --- round 2: INI drift ---
    def test_ini_duplicate_plain_key_fails(self):
        tmp = self._copy_scaffold()
        failures = self._append(tmp, "Config/DefaultEngine.ini",
                                "\nbUseUrllibForSignalling=True\n")
        self.assertTrue(any("duplicate key" in f for f in failures), failures)

    def test_ini_url_under_any_key_fails(self):
        tmp = self._copy_scaffold()
        failures = self._append(tmp, "Config/DefaultEngine.ini",
                                "\nDeployEndpoint=https://example.invalid\n")
        self.assertTrue(any("hardcodes a URL" in f for f in failures), failures)

    def test_ini_bad_typed_values_fail(self):
        for line, needle in [
                ("r.Streaming.PoolSize=banana", "PoolSize"),
                ("bSmoothFrameRate=maybe", "not True/False")]:
            tmp = self._copy_scaffold()
            ini = os.path.join(tmp, "Config", "DefaultEngine.ini")
            text = open(ini).read()
            key = line.split("=")[0]
            import re as _re
            text = _re.sub(rf"(?m)^{_re.escape(key)}=.*$", line, text)
            open(ini, "w").write(text)
            failures = validate_scaffold.validate(tmp)
            self.assertTrue(any(needle in f for f in failures), (line, failures))

    def test_ini_inverted_frame_range_fails(self):
        tmp = self._copy_scaffold()
        ini = os.path.join(tmp, "Config", "DefaultEngine.ini")
        text = open(ini).read().replace("Value=55", "Value=99")
        open(ini, "w").write(text)
        failures = validate_scaffold.validate(tmp)
        self.assertTrue(any("SmoothedFrameRateRange" in f for f in failures),
                        failures)

    # --- round 2: secrets anywhere, placeholders exempt ---
    def test_secret_in_ini_fails(self):
        tmp = self._copy_scaffold()
        failures = self._append(tmp, "Config/DefaultEngine.ini",
                                "\napi_key=" + "A1b2C3d4" * 3 + "\n")
        self.assertTrue(any("secret-shaped" in f for f in failures), failures)

    def test_secret_in_uproject_fails(self):
        tmp = self._copy_scaffold()
        failures = self._edit_uproject(
            tmp, lambda p: p.update(Description="ghp_" + "a" * 24))
        self.assertTrue(any("secret-shaped" in f for f in failures), failures)

    def test_placeholder_secret_value_not_flagged(self):
        tmp = self._copy_scaffold()
        failures = self._append(tmp, "README.md",
                                "\napi_key=example-placeholder-value\n")
        self.assertFalse(any("secret-shaped" in f for f in failures), failures)

    # --- round 2: gitignore + doc references ---
    def test_gitignore_missing_saved_fails(self):
        tmp = self._copy_scaffold()
        path = os.path.join(tmp, ".gitignore")
        lines = [ln for ln in open(path).read().splitlines()
                 if ln.strip() != "Saved/"]
        open(path, "w").write("\n".join(lines) + "\n")
        failures = validate_scaffold.validate(tmp)
        self.assertTrue(any("Saved/" in f for f in failures), failures)

    def test_doc_ghost_reference_fails(self):
        tmp = self._copy_scaffold()
        failures = self._append(tmp, "README.md",
                                "\nSee `Config/Ghost.ini` for details.\n")
        self.assertTrue(any("Ghost.ini" in f for f in failures), failures)

    def test_main_rejects_extra_args(self):
        self.assertEqual(validate_scaffold.main(["x", "a", "b"]), 2)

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
