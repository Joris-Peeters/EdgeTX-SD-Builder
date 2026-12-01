"""Mounted EdgeTX SD cards (Linux): finding them, the radio they belong to, and their files."""
import os
import re
from pathlib import Path

from .cli import get
from .config import BuildError, choices, load_radio, radio_names

KEEP = ("logs", "screenshots")  # top-level folders on the card that are never touched


def find_cards():
    """Mounted FAT filesystems that look like an EdgeTX SD card."""
    mounts = [line.split() for line in Path("/proc/mounts").read_text().splitlines()]
    points = [Path(m[1].replace("\\040", " ")) for m in mounts if m[2] in ("vfat", "exfat")]
    # os.path.isfile, unlike Path.is_file, never raises (e.g. on a FAT /boot we may not read).
    return [p for p in points if os.path.isfile(p / "RADIO/radio.yml") or os.path.isfile(p / "edgetx.sdcard.version")]


def fits(card, radio):
    """True if the board in the card's RADIO/radio.yml matches the radio's firmware target.

    EdgeTX writes e.g. 'board: x9d+2019' for target x9dp2019, and 'board: x9e' for target x9e-hall.
    """
    path = card / "RADIO/radio.yml"
    match = path.is_file() and re.search(r"^board:\s*(\S+)", path.read_text(errors="replace"), re.M)
    if not match:
        return False
    board, target = match[1].replace("+", "p"), load_radio(radio)["firmware"]["target"]
    return target == board or target.startswith(board + "-")


def select(radio, card):
    """The (radio, card) to use: what isn't given is detected, asking when there's more than one match."""
    if radio:
        load_radio(radio)  # fails early, listing the radios, if the name is wrong
    if not card:
        cards = find_cards()
        if not cards:
            raise BuildError("no EdgeTX SD card found. Connect the radio in USB storage mode, "
                             "or pass the radio name and the card's path.")
        if radio:
            cards = [c for c in cards if fits(c, radio)] or cards
        card = get(None, "card", valid=[str(c) for c in cards]) if len(cards) > 1 else cards[0]
    card = Path(card)
    if not card.is_dir():
        raise BuildError(f"card not found: {card}")
    if not radio:
        found = [r for r in radio_names() if fits(card, r)]
        if not found:
            raise BuildError(f"can't tell which radio {card} belongs to from its RADIO/radio.yml; "
                             f"pass the radio name. Radios: {choices(radio_names())}")
        radio = get(None, "radio", valid=found) if len(found) > 1 else found[0]
    print(f"radio: {radio}   card: {card}")
    return radio, card


def _index(root, paths):
    """{lowercase relative path: path}: FAT cards are case-insensitive, so compare paths in lowercase."""
    return {p.relative_to(root).as_posix().lower(): p for p in paths}


def sd_files(root):
    """All files under an SD card root (a card or a build), except in LOGS/ and SCREENSHOTS/."""
    return _index(root, [p for p in root.rglob("*") if p.is_file() and p.relative_to(root).parts[0].lower() not in KEEP])


def radio_data(root):
    """The files the radio itself edits: RADIO/radio.yml and MODELS/*.yml."""
    return _index(root, [*root.glob("RADIO/radio.yml"), *root.glob("MODELS/*.yml")])
