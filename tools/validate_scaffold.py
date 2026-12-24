#!/usr/bin/env python3
"""Validate the Rich Gang Room UE5 scaffold without an Unreal install.

Checks the things that can honestly be checked here (no editor build
exists in this environment and none is claimed):
- RichGangRoom.uproject parses as JSON with the expected shape
  (FileVersion, engine version, plugin/module entries well-typed,
  no duplicates), enables PixelStreaming, and declares no C++ module
  that has no Source/<Module> directory (a declared-but-missing
  module makes the editor fail to open/build the project; this
  scaffold is Blueprint-only until real C++ lands with its Source
  tree). Module names must be plain identifiers — a name like
  "../../etc" must never turn the Source check into a path escape.
- Config/DefaultEngine.ini has the expected sections, sane typed
  values (bools, pool size, frame-rate range), no duplicate plain
  keys silently overriding each other, and no hardcoded URL of any
  kind on a non-comment line (signalling/deploy addresses are
  operator input at deploy time, never guessed in source).
- Docs agree with the .uproject on engine version, keep the honest
  NOT-built / NOT-live labelling, and every repo-local path they
  reference in backticks actually exists.
- .gitignore keeps generated/credential material out (Saved/ holds
  per-user config that can carry a real signalling address).
- No secret-shaped strings in any scaffold text file (docs, config,
  .uproject, tools) — not just the four docs.

Malformed input produces failure lines, never a traceback: a
validator that crashes on the exact drift it exists to catch is a
false green in CI logs that only check the exit code loosely.

Usage: python3 tools/validate_scaffold.py [repo_root]
Exit 0 = pass, 1 = failures listed, 2 = usage error.
"""
import json
import os
import re
import sys

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}\b"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._-]{20,}"),
    re.compile(r"(?i)(api[_-]?key|secret|password|access[_-]?token)"
               r"\s*[:=]\s*[\"']?[^\"'\s]{12,}"),
]
# Values that are obviously placeholders, not secrets.
PLACEHOLDER = re.compile(
    r"(?i)example|placeholder|to-be|not[-_ ]?(set|configured|connected)|"
    r"unavailable|redacted|xxx+|<[^>]*>|\$\{|os\.environ|getenv")

DOCS = ("README.md", "GPU_HOST_REQUIREMENTS.md",
        "SIGNALLING_STREAM_CONTRACT.md", "ROOM_SCENE_SPEC.md")

MODULE_TYPES = {
    "Runtime", "RuntimeNoCommandlet", "Developer", "DeveloperTool",
    "Editor", "EditorNoCommandlet", "EditorAndProgram", "Program",
    "ServerOnly", "ClientOnly", "ClientOnlyNoCommandlet",
    "CookedOnly", "UncookedOnly", "RuntimeAndProgram",
}
LOADING_PHASES = {
    "EarliestPossible", "PostConfigInit", "PostSplashScreen",
    "PreEarlyLoadingScreen", "PreLoadingScreen", "PreDefault",
    "Default", "PostDefault", "PostEngineInit", "None", "Max",
}
IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z0-9_]*\Z")
TEXT_EXTS = {".md", ".ini", ".uproject", ".py", ".txt", ".json",
             ".gitignore", ".toml", ".yaml", ".yml", ".cfg"}
SKIP_DIRS = {".git", "__pycache__", "Saved", "Intermediate",
             "Binaries", "DerivedDataCache", "Build", ".vs"}
REQUIRED_GITIGNORE = ("Saved/", "Intermediate/", "Binaries/",
                      "DerivedDataCache/", ".env")


def _read(path):
    with open(path, encoding="utf-8-sig") as fh:
        return fh.read()


def _secret_hit(text):
    for pat in SECRET_PATTERNS:
        for match in pat.finditer(text):
            if not PLACEHOLDER.search(match.group(0)):
                return True
    return False


def _validate_uproject(root, failures):
    """Returns the engine version string ('' if unknown)."""
    path = os.path.join(root, "RichGangRoom.uproject")
    try:
        project = json.loads(_read(path))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        failures.append(f"RichGangRoom.uproject unreadable/invalid JSON: {exc}")
        return ""
    if not isinstance(project, dict):
        failures.append("RichGangRoom.uproject is not a JSON object")
        return ""

    if project.get("FileVersion") != 3:
        failures.append(
            f"FileVersion {project.get('FileVersion')!r} is not 3 "
            "(the .uproject format this scaffold targets)")

    engine = project.get("EngineAssociation")
    if not isinstance(engine, str) or not re.fullmatch(r"5\.\d+", engine):
        failures.append(f"EngineAssociation {engine!r} is not a UE5 version")
        engine = engine if isinstance(engine, str) else ""

    plugins = project.get("Plugins", [])
    if not isinstance(plugins, list):
        failures.append("Plugins is not a list")
        plugins = []
    seen_plugins = {}
    for entry in plugins:
        if not isinstance(entry, dict) or not isinstance(entry.get("Name"), str):
            failures.append(f"plugin entry {entry!r} has no string Name")
            continue
        name = entry["Name"]
        if not IDENTIFIER.match(name):
            failures.append(f"plugin name {name!r} is not a plain identifier")
        if not isinstance(entry.get("Enabled"), bool):
            failures.append(f"plugin {name!r} Enabled is not a boolean")
        if name in seen_plugins:
            failures.append(
                f"plugin {name!r} declared twice "
                f"(Enabled {seen_plugins[name]!r} then {entry.get('Enabled')!r}); "
                "duplicate entries make the effective state ambiguous")
        seen_plugins[name] = entry.get("Enabled")
    if seen_plugins.get("PixelStreaming") is not True:
        failures.append("PixelStreaming plugin is not enabled in .uproject")

    modules = project.get("Modules", [])
    if not isinstance(modules, list):
        failures.append("Modules is not a list")
        modules = []
    seen_modules = set()
    for module in modules:
        if not isinstance(module, dict) or not isinstance(module.get("Name"), str):
            failures.append(f"module entry {module!r} has no string Name")
            continue
        name = module["Name"]
        if name in seen_modules:
            failures.append(f"module {name!r} declared twice in .uproject")
        seen_modules.add(name)
        if not IDENTIFIER.match(name):
            failures.append(
                f"module name {name!r} is not a plain identifier; "
                "refusing to resolve it as a Source path")
            continue
        if module.get("Type") not in MODULE_TYPES:
            failures.append(
                f"module {name!r} Type {module.get('Type')!r} is not a "
                "known UE module type (update the validator allowlist "
                "deliberately if Epic added one)")
        if module.get("LoadingPhase") not in LOADING_PHASES:
            failures.append(
                f"module {name!r} LoadingPhase "
                f"{module.get('LoadingPhase')!r} is not a known phase")
        build_cs = os.path.join(root, "Source", name, f"{name}.Build.cs")
        if not os.path.isfile(build_cs):
            failures.append(
                f"module {name!r} declared in .uproject but {build_cs} "
                "does not exist (editor build would fail); either add "
                "the Source tree or keep the scaffold Blueprint-only")
    return engine


def _validate_ini(root, failures):
    path = os.path.join(root, "Config", "DefaultEngine.ini")
    try:
        ini = _read(path)
    except (OSError, UnicodeDecodeError) as exc:
        failures.append(f"Config/DefaultEngine.ini unreadable: {exc}")
        return
    for section in ("[/Script/Engine.RendererSettings]",
                    "[/Script/PixelStreaming.PixelStreamingSettings]"):
        if section not in ini:
            failures.append(f"DefaultEngine.ini missing section {section}")

    section = ""
    seen_keys = set()
    values = {}
    for lineno, raw in enumerate(ini.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith((";", "#")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line
            continue
        if "=" not in line:
            failures.append(
                f"DefaultEngine.ini:{lineno} is neither a section, "
                f"comment, nor key=value: {line[:60]!r}")
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        # UE array syntax (+Key=, -Key=, !Key=) legitimately repeats;
        # a repeated plain key silently last-wins, which is drift.
        if key[:1] not in "+-!":
            ident = (section, key)
            if ident in seen_keys:
                failures.append(
                    f"DefaultEngine.ini:{lineno} duplicate key {key!r} "
                    f"in {section or 'no section'} (later value silently wins)")
            seen_keys.add(ident)
            values[key] = value
        if re.search(r"(?i)\b(?:wss?|https?|ftp)://", value):
            failures.append(
                f"DefaultEngine.ini:{lineno} hardcodes a URL in {key!r} "
                "(signalling URL / deploy address must be supplied at "
                "deploy time, never guessed in source)")

    for key in ("r.DefaultFeature.AutoExposure", "r.DefaultFeature.Bloom",
                "r.DefaultFeature.AmbientOcclusion",
                "r.DefaultFeature.MotionBlur", "bSmoothFrameRate",
                "bUseUrllibForSignalling"):
        if key in values and values[key] not in ("True", "False"):
            failures.append(
                f"DefaultEngine.ini {key}={values[key]!r} is not True/False")
    pool = values.get("r.Streaming.PoolSize")
    if pool is not None and not (pool.isdigit() and 0 < int(pool) <= 65536):
        failures.append(
            f"DefaultEngine.ini r.Streaming.PoolSize={pool!r} is not a "
            "sane pool size in MB (1..65536)")
    frame = values.get("SmoothedFrameRateRange", "")
    bounds = re.findall(r"Value=([0-9]+(?:\.[0-9]+)?)", frame)
    if frame and (len(bounds) != 2 or not 0 < float(bounds[0]) < float(bounds[1]) <= 1000):
        failures.append(
            "DefaultEngine.ini SmoothedFrameRateRange lower bound must "
            f"be positive and below the upper bound, got {frame[:80]!r}")


def _validate_docs(root, engine, failures):
    for doc in DOCS:
        path = os.path.join(root, doc)
        try:
            text = _read(path)
        except (OSError, UnicodeDecodeError):
            failures.append(f"missing doc {doc}")
            continue
        versions = set(re.findall(r"\bUE ?(5\.\d+)\b", text))
        versions |= set(re.findall(r"Unreal Engine (5\.\d+)", text))
        versions |= set(re.findall(r"target UE (5\.\d+)", text))
        if engine and versions and versions != {engine}:
            failures.append(
                f"{doc} mentions engine versions {sorted(versions)} "
                f"but .uproject targets {engine}")
        # Repo-local paths referenced in backticks must exist, so a
        # rename cannot leave the docs pointing at ghosts. Cross-repo
        # paths (flutter_app/...) are not this repo's to verify.
        basenames = set()
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            basenames.update(filenames)
        for ref in re.findall(r"`([A-Za-z0-9_./-]+\.(?:md|ini|uproject|py))`", text):
            first = ref.split("/")[0]
            if "/" in ref and first not in ("Config", "tools", "Source", "Content"):
                continue
            # A bare filename (`DefaultEngine.ini`) is shorthand for
            # the file wherever it lives in the tree; a path must
            # resolve exactly.
            exists = (os.path.exists(os.path.join(root, ref)) if "/" in ref
                      else ref in basenames)
            if not exists:
                failures.append(f"{doc} references `{ref}` which does not exist")

    try:
        readme = _read(os.path.join(root, "README.md"))
    except (OSError, UnicodeDecodeError):
        readme = ""
    if "no editor build" not in readme.lower():
        failures.append(
            "README.md lost its honest 'no editor build' labelling")


def _validate_gitignore_and_secrets(root, failures):
    try:
        gitignore = _read(os.path.join(root, ".gitignore"))
    except (OSError, UnicodeDecodeError):
        gitignore = ""
        failures.append(".gitignore missing (generated/credential "
                        "material would be committable)")
    lines = {ln.strip() for ln in gitignore.splitlines()}
    for required in REQUIRED_GITIGNORE:
        if required not in lines:
            failures.append(
                f".gitignore does not ignore {required} "
                "(per-user/generated UE output can carry real "
                "signalling addresses and credentials)")

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for filename in filenames:
            path = os.path.join(dirpath, filename)
            ext = os.path.splitext(filename)[1].lower()
            if ext not in TEXT_EXTS and filename != ".gitignore":
                continue
            try:
                if os.path.getsize(path) > 1_000_000:
                    continue
                text = _read(path)
            except (OSError, UnicodeDecodeError):
                continue
            if _secret_hit(text):
                failures.append(
                    f"{os.path.relpath(path, root)} contains a "
                    "secret-shaped string")


def validate(root):
    failures = []
    engine = _validate_uproject(root, failures)
    _validate_ini(root, failures)
    _validate_docs(root, engine, failures)
    _validate_gitignore_and_secrets(root, failures)
    return failures


def main(argv):
    if len(argv) > 2:
        print("usage: validate_scaffold.py [repo_root]", file=sys.stderr)
        return 2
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
