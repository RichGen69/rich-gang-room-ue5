#!/usr/bin/env python3
"""Validate the Rich Gang Room UE5 scaffold without an Unreal install.

Checks the things that can honestly be checked here (no editor build
exists in this environment and none is claimed):
- RichGangRoom.uproject parses as JSON, targets the documented engine
  version, enables PixelStreaming, and declares no C++ module that has
  no Source/<Module> directory (a declared-but-missing module makes
  the editor fail to open/build the project; this scaffold is
  Blueprint-only until real C++ lands with its Source tree).
- Config/DefaultEngine.ini has the expected sections and does not
  hardcode a signalling server URL (deploy-time operator input).
- Docs agree with the .uproject on engine version and keep the
  honest NOT-built / NOT-live labelling.
- No secret-shaped strings in tracked scaffold files.

Usage: python3 tools/validate_scaffold.py [repo_root]
Exit 0 = pass, 1 = failures listed.
"""
import json
import os
import re
import sys

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"(?i)(api[_-]?key|secret|password)\s*[:=]\s*[\"'][^\"'\s]{12,}[\"']"),
]


def validate(root):
    failures = []

    uproject_path = os.path.join(root, "RichGangRoom.uproject")
    try:
        with open(uproject_path) as fh:
            project = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        return [f"RichGangRoom.uproject unreadable/invalid JSON: {exc}"]

    engine = project.get("EngineAssociation", "")
    if not re.fullmatch(r"5\.\d+", engine or ""):
        failures.append(f"EngineAssociation {engine!r} is not a UE5 version")

    plugins = {p.get("Name"): p.get("Enabled") for p in project.get("Plugins", [])}
    if plugins.get("PixelStreaming") is not True:
        failures.append("PixelStreaming plugin is not enabled in .uproject")

    for module in project.get("Modules", []):
        name = module.get("Name", "")
        build_cs = os.path.join(root, "Source", name, f"{name}.Build.cs")
        if not os.path.isfile(build_cs):
            failures.append(
                f"module {name!r} declared in .uproject but {build_cs} "
                "does not exist (editor build would fail); either add "
                "the Source tree or keep the scaffold Blueprint-only"
            )

    ini_path = os.path.join(root, "Config", "DefaultEngine.ini")
    try:
        ini = open(ini_path).read()
    except OSError as exc:
        failures.append(f"Config/DefaultEngine.ini unreadable: {exc}")
        ini = ""
    for section in ("[/Script/Engine.RendererSettings]",
                    "[/Script/PixelStreaming.PixelStreamingSettings]"):
        if section not in ini:
            failures.append(f"DefaultEngine.ini missing section {section}")
    if re.search(r"(?i)signalling\w*\s*=\s*\S*(?:ws|wss|https?)://", ini):
        failures.append(
            "DefaultEngine.ini hardcodes a signalling URL; it must be "
            "supplied at deploy time, never guessed in source"
        )

    for doc in ("README.md", "GPU_HOST_REQUIREMENTS.md",
                "SIGNALLING_STREAM_CONTRACT.md", "ROOM_SCENE_SPEC.md"):
        path = os.path.join(root, doc)
        try:
            text = open(path).read()
        except OSError:
            failures.append(f"missing doc {doc}")
            continue
        versions = set(re.findall(r"\bUE ?(5\.\d+)\b", text))
        versions |= set(re.findall(r"Unreal Engine (5\.\d+)", text))
        versions |= set(re.findall(r"target UE (5\.\d+)", text))
        if versions and versions != {engine}:
            failures.append(
                f"{doc} mentions engine versions {sorted(versions)} "
                f"but .uproject targets {engine}"
            )
        for pat in SECRET_PATTERNS:
            if pat.search(text):
                failures.append(f"{doc} contains a secret-shaped string")
                break

    readme = ""
    try:
        readme = open(os.path.join(root, "README.md")).read()
    except OSError:
        pass
    if "no editor build" not in readme.lower():
        failures.append(
            "README.md lost its honest 'no editor build' labelling"
        )
    return failures


def main(argv):
    root = argv[1] if len(argv) > 1 else os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))
    failures = validate(root)
    for failure in failures:
        print(f"FAIL {failure}")
    if failures:
        print(f"validate_scaffold: {len(failures)} failure(s)")
        return 1
    print("validate_scaffold: PASS (scaffold consistency only — "
          "no editor build exists or is claimed)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
