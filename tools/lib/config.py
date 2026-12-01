"""Repo paths and loading of versions.yaml / radio.yaml."""
from pathlib import Path

import yaml

FIRMWARE = "EdgeTX/edgetx"
SDCARD = "EdgeTX/edgetx-sdcard"
SOUNDS = "EdgeTX/edgetx-sdcard-sounds"
REPOS = {"edgetx_firmware": FIRMWARE, "edgetx_sdcard": SDCARD, "edgetx_sounds": SOUNDS}  # versions.yaml keys

ROOT = Path(__file__).resolve().parents[2]
RADIOS = ROOT / "radios"
LAYERS = ROOT / "layers"
BUILD = ROOT / "build"
CACHE = ROOT / ".cache"


class BuildError(Exception):
    """An error with a message meant for the user (printed without a traceback)."""


def choices(items):
    return ", ".join(sorted(items)) or "(none)"


def radio_names():
    return sorted(p.parent.name for p in RADIOS.glob("*/radio.yaml"))


def layer_names():
    return [p.name for p in LAYERS.glob("*") if p.is_dir()]


def _load(path):
    if not path.is_file():
        raise BuildError(f"missing {path.relative_to(ROOT)}")
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


def load_versions():
    versions = _load(ROOT / "versions.yaml")
    for key in REPOS:
        if not versions.get(key):
            raise BuildError(f"versions.yaml: missing '{key}'")
    return versions


def load_radio(name):
    path = RADIOS / name / "radio.yaml"
    if not path.is_file():
        raise BuildError(f"unknown radio '{name}'. Available: {choices(radio_names())}")
    radio = _load(path)
    where = path.relative_to(ROOT).as_posix()

    if radio.get("schema") != 1:
        raise BuildError(f"{where}: unsupported schema {radio.get('schema')!r} (this tool supports schema: 1)")
    if not (radio.get("firmware") or {}).get("target"):
        raise BuildError(f"{where}: missing 'firmware: target'")
    for layer in radio.get("layers") or []:
        if not (LAYERS / layer).is_dir():
            raise BuildError(f"{where}: layer '{layer}' not found in layers/. Available: {choices(layer_names())}")
    return radio
