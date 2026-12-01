#!/usr/bin/env python3
"""Build a radio and copy the result to its SD card, so the card matches the build.

The radio and the card are detected when not given. LOGS/ and SCREENSHOTS/ on the card are
never touched. If the card's RADIO/radio.yml or MODELS/*.yml were changed on the radio,
deploy stops: run pull.py first to keep those changes, or use --force to overwrite them.
"""
import filecmp
import shutil
import sys

from build import build
from lib import cli
from lib.card import radio_data, sd_files, select
from lib.config import BUILD, BuildError, load_versions


def deploy(args):
    radio, card = select(args.radio, args.card)
    build(radio, load_versions())

    source, target = sd_files(BUILD / radio), sd_files(card)
    add = [rel for rel in source if rel not in target]
    update = [rel for rel in source if rel in target and not filecmp.cmp(source[rel], target[rel], shallow=False)]
    delete = [rel for rel in target if rel not in source]

    on_radio = radio_data(card)
    edited = [str(target[rel]) for rel in update + delete if rel in on_radio]
    if edited and not args.force:
        raise BuildError("these files on the card differ from the repo (changed on the radio?):\n  "
                         + "\n  ".join(edited)
                         + "\nRun pull.py first to keep them, or deploy with --force to overwrite them.")

    for rel in update:
        print(f"  ~ {target[rel]}")
    for rel in delete:
        print(f"  - {target[rel]}")
    print(f"{len(add)} to add, {len(update)} to update, {len(delete)} to delete")
    if not (add or update or delete):
        print("The card is up to date.")
        return
    if args.dry_run or not (args.yes or cli.confirm("Apply these changes to the card?")):
        return

    for rel in delete:  # first, so case-only renames don't delete freshly copied files
        target[rel].unlink()
        folder = target[rel].parent
        while folder != card and not any(folder.iterdir()):  # remove folders left empty
            folder.rmdir()
            folder = folder.parent
    for rel in add + update:
        dest = target.get(rel) or card / source[rel].relative_to(BUILD / radio)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source[rel], dest)
    print("Done. Eject the card before unplugging the radio.")


if __name__ == "__main__":
    parser = cli.parser(__doc__)
    parser.add_argument("radio", nargs="?", help="folder name in radios/ (default: detected from the card)")
    parser.add_argument("card", nargs="?", help="path of the mounted SD card (default: detected)")
    parser.add_argument("--dry-run", action="store_true", help="only show what would change")
    parser.add_argument("--yes", action="store_true", help="don't ask for confirmation")
    parser.add_argument("--force", action="store_true", help="overwrite settings and models changed on the radio")
    sys.exit(cli.run(deploy, parser))
