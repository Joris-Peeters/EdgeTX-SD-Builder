#!/usr/bin/env python3
"""Create radios/<name>/ from template/radio/, and versions.yaml (from template/) on first use.

Asks for every value that isn't passed as an argument, with a suggested default and the
valid options (latest EdgeTX releases, targets in the firmware, voices in the sounds release).
"""
import argparse
import json
import re
import shutil
import sys

from lib import upstream
from lib.config import RADIOS, REPOS, ROOT, BuildError, choices, layer_names, load_versions

TEMPLATE = ROOT / "template"


def get(given, question, default=None, valid=None):
    """The argument if it was given (checked against valid), otherwise ask until the answer is valid."""
    if given is not None:
        if valid is not None and given not in valid:
            raise BuildError(f"unknown {question} '{given}'. Available: {choices(valid)}")
        return given
    if valid is not None:
        print(f"Available: {choices(valid)}")
    while True:
        answer = input(f"{question} [{default}]: " if default else f"{question}: ").strip() or default
        if answer and (valid is None or answer in valid):
            return answer
        if answer:
            print(f"  '{answer}' is not one of the available values")


def create(args):
    new_versions = not (ROOT / "versions.yaml").exists()
    if new_versions:
        print("No versions.yaml yet: choose the EdgeTX releases to pin.")
        versions = {key: get(None, key, upstream.latest_tag(repo)) for key, repo in REPOS.items()}
    else:
        versions = load_versions()

    name = get(args.name, "radio folder name, e.g. pocket")
    if not re.fullmatch(r"[\w-]+", name):
        raise BuildError(f"radio name '{name}' may only contain letters, digits, '-' and '_'")
    if (RADIOS / name).exists():
        raise BuildError(f"radios/{name}/ already exists")

    targets = upstream.firmware_targets(versions["edgetx_firmware"])
    target = get(args.target, "firmware target", name, targets)
    display_name = get(args.display_name, "display name", targets[target])

    # The build looks the package up in sdcard.json; ask only for targets missing from it.
    packages = upstream.sdcard_packages(versions["edgetx_sdcard"])
    package = args.package
    if package or target not in packages:
        if not package:
            print(f"Target '{target}' isn't in sdcard.json, so it needs a package.")
        package = get(package, "package", None, sorted(set(packages.values())))

    voice = get(args.voice, "voice", "en", upstream.voices(versions["edgetx_sounds"]))

    layers = args.layers
    if layers is None and layer_names():
        layers = input(f"layers, comma-separated ({choices(layer_names())}) []: ")
    layers = [layer.strip() for layer in (layers or "").split(",") if layer.strip()]
    for layer in layers:
        if layer not in layer_names():
            raise BuildError(f"layer '{layer}' not found in layers/. Available: {choices(layer_names())}")

    # Everything is known and checked: now write the files.
    if new_versions:
        text = (TEMPLATE / "versions.yaml").read_text(encoding="utf-8")
        for key, tag in versions.items():
            text = text.replace(f"<{key}>", tag)
        (ROOT / "versions.yaml").write_text(text, encoding="utf-8")
        print(f"created versions.yaml ({', '.join(versions.values())})")

    shutil.copytree(TEMPLATE / "radio", RADIOS / name)
    manifest = RADIOS / name / "radio.yaml"
    text = manifest.read_text(encoding="utf-8")
    if package:
        text = text.replace("# package: <package>", f"package: {package}")
    text = (text.replace("<name>", json.dumps(display_name))
                .replace("<target>", target)
                .replace("<voice>", voice)
                .replace("<layers>", f"[{', '.join(layers)}]"))
    manifest.write_text(text, encoding="utf-8")
    print(f"created radios/{name}/ (target {target}, voice {voice}, layers {', '.join(layers) or 'none'})")
    print(f"next: python tools/build.py {name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("name", nargs="?", help="radio folder name, e.g. pocket")
    parser.add_argument("--display-name", help="suggested: the radio's name in fw.json, e.g. 'RadioMaster Pocket'")
    parser.add_argument("--target", help="firmware target, e.g. pocket")
    parser.add_argument("--package", help="edgetx-sdcard package, only for targets missing from sdcard.json")
    parser.add_argument("--voice", help="voice pack, e.g. en_gb-libby")
    parser.add_argument("--layers", help="comma-separated layers, e.g. common,elrs ('' for none)")
    try:
        create(parser.parse_args())
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print()
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
