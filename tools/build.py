#!/usr/bin/env python3
"""Build the SD card image of each radio (default: all of them) into build/<radio>/.

Order: edgetx-sdcard package, voice pack, layers (in order), the radio's sd/ overlay,
then the firmware file in FIRMWARE/. Later steps overwrite earlier ones.
"""
import argparse
import shutil
import sys
import zipfile

from lib import upstream
from lib.config import BUILD, LAYERS, RADIOS, ROOT, BuildError, load_radio, load_versions, radio_names


def copy_tree(src, dest):
    """Copy src on top of dest, skipping dotfiles such as .gitkeep."""
    shutil.copytree(src, dest, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".*"))


def build(name, versions):
    radio = load_radio(name)
    voice = (radio.get("sounds") or {}).get("voice")
    layers = radio.get("layers") or []
    print(f"Building {name} ({radio.get('name', name)})")

    # Fetch everything first, so a bad setting fails before build/<radio>/ is touched.
    # Firmware goes first: it checks the target, which the package lookup relies on.
    target = radio["firmware"]["target"]
    firmware_zip, firmware = upstream.firmware_file(versions["edgetx_firmware"], target)
    sdcard, package = upstream.sdcard_zip(versions["edgetx_sdcard"], target, radio.get("package"))
    sounds = upstream.sounds_zip(versions["edgetx_sounds"], voice) if voice else None

    out = BUILD / name
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)

    for archive in filter(None, [sdcard, sounds]):
        with zipfile.ZipFile(archive) as z:
            z.extractall(out)
    for layer in layers:
        copy_tree(LAYERS / layer, out)
    if (RADIOS / name / "sd").is_dir():
        copy_tree(RADIOS / name / "sd", out)
    with zipfile.ZipFile(firmware_zip) as z:
        z.extract(firmware, out / "FIRMWARE")

    files = [p for p in out.rglob("*") if p.is_file()]
    size_mb = sum(p.stat().st_size for p in files) / 1e6
    print(f"  sdcard    {versions['edgetx_sdcard']}  {package}{'' if radio.get('package') else ' (from sdcard.json)'}")
    print(f"  sounds    {versions['edgetx_sounds']}  {voice or '(none)'}")
    print(f"  layers    {', '.join(layers) or '(none)'}")
    print(f"  firmware  {versions['edgetx_firmware']}  FIRMWARE/{firmware}")
    print(f"  output    {out.relative_to(ROOT).as_posix()}/  ({len(files)} files, {size_mb:.1f} MB)")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("radios", nargs="*", help="folder names in radios/ (default: all of them)")
    names = parser.parse_args().radios or radio_names()
    failed = []
    try:
        versions = load_versions()
        if not names:
            raise BuildError("no radios found in radios/")
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    for name in names:
        try:
            build(name, versions)
        except BuildError as e:
            print(f"error: {e}", file=sys.stderr)
            failed.append(name)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
