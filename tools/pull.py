#!/usr/bin/env python3
"""Copy the radio's settings and models from its SD card into the repo.

Copies RADIO/radio.yml and MODELS/*.yml to radios/<radio>/sd/, and asks before removing
models that are no longer on the card. The radio and the card are detected when not given.
Review the result with git diff before committing.
"""
import filecmp
import shutil
import sys

from lib import cli
from lib.card import radio_data, select
from lib.config import RADIOS, ROOT


def pull(args):
    radio, card = select(args.radio, args.card)
    repo = RADIOS / radio / "sd"
    on_card, in_repo = radio_data(card), radio_data(repo)

    changed = [rel for rel in on_card if rel not in in_repo or not filecmp.cmp(on_card[rel], in_repo[rel], shallow=False)]
    for rel in sorted(changed):
        dest = in_repo.get(rel) or repo / on_card[rel].relative_to(card)
        print(f"  {'~' if rel in in_repo else '+'} {dest.relative_to(ROOT).as_posix()}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(on_card[rel], dest)

    gone = [in_repo[rel] for rel in sorted(in_repo) if rel not in on_card]
    if gone:
        print("Not on the card any more:")
        for path in gone:
            print(f"  - {path.relative_to(ROOT).as_posix()}")
        if args.yes or cli.confirm("Remove them from the repo?"):
            for path in gone:
                path.unlink()

    if changed or gone:
        print(f"Review with: git diff radios/{radio}")
    else:
        print("The repo already matches the card.")


if __name__ == "__main__":
    parser = cli.parser(__doc__)
    parser.add_argument("radio", nargs="?", help="folder name in radios/ (default: detected from the card)")
    parser.add_argument("card", nargs="?", help="path of the mounted SD card (default: detected)")
    parser.add_argument("--yes", action="store_true", help="remove models that are gone from the card without asking")
    sys.exit(cli.run(pull, parser))
