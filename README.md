# EdgeTX-SD-Builder

Keep the SD cards of your EdgeTX radios in git, and rebuild them from scratch at any time.

For each radio, the tool builds a complete SD card from:
1. the official [EdgeTX SD card package](https://github.com/EdgeTX/edgetx-sdcard) for its screen,
2. a [voice pack](https://github.com/EdgeTX/edgetx-sdcard-sounds),
3. your own **layers** (Lua scripts, widgets, sounds, images...),
4. the radio's own settings and models,
5. the matching [EdgeTX firmware](https://github.com/EdgeTX/edgetx), placed in `FIRMWARE/` for you to flash.

The tool never flashes anything itself.

## Setup

Your files can contain private data, such as ELRS binding phrases, and a GitHub fork of a public repo can't be made private. So create an empty **private** repo (e.g. `you/my-radios`) and set it up like this:

```sh
git clone https://github.com/Joris-Peeters/EdgeTX-SD-Builder.git my-radios
cd my-radios
git remote rename origin upstream
git remote add origin git@github.com:you/my-radios.git
git push -u origin main

pip install -r requirements.txt    # Python 3.9+
```

The tools are written for Linux.

## Usage

```sh
python tools/new_radio.py          # add a radio; asks for what it needs (the first time also the EdgeTX versions)
python tools/build.py              # build every radio into build/<radio>/ (or name some: build.py pocket)
python tools/deploy.py             # build and copy to the SD card
python tools/pull.py               # copy settings and models from the SD card into the repo
```

**Arguments:**
- Without arguments, `deploy` and `pull` find the radio's SD card themselves and work out which radio it belongs to. Connect the radio by USB and choose *USB Storage (SD)*. You can also name the radio and the card: `deploy.py pocket /media/me/SD`. A blank card can't be detected, so the first deploy to it needs both.
- `new_radio` only asks for what you don't pass, e.g. `new_radio.py heli --target tx16s --voice en_gb-libby --layers common,elrs`. Run any command with `--help` for the details.

**What `deploy` does:**
- It makes the card match the build, deleting files that aren't in it. It never touches `LOGS/` or `SCREENSHOTS/`.
- It shows what it will change and asks first. `--dry-run` only shows the changes; `--yes` skips the question.

**Day-to-day:**
- **Changed something on the radio** (settings, models): run `pull`, check `git diff`, commit.
- **Changed something in the repo** (layers, scripts, versions): commit, then run `deploy`. If the card has settings or models you haven't pulled yet, `deploy` stops and asks you to pull first. `--force` overwrites them.

## Your files

```
versions.yaml                  pinned EdgeTX releases (exact tags)
layers/<name>/...              reusable add-ons, e.g. layers/elrs/SCRIPTS/TOOLS/elrs.lua
radios/<radio>/radio.yaml      firmware target, voice, layers
radios/<radio>/sd/...          this radio's own files: RADIO/radio.yml, MODELS/model01.yml, ...
```

Layers and `sd/` folders are laid out like the root of the SD card. The build copies, in order:
1. the EdgeTX package,
2. the voice pack,
3. the layers listed in `radio.yaml`,
4. the radio's `sd/` folder.

Later files win.

Only edit these files. `tools/`, `template/` and this README belong to the tool, so leaving them alone keeps updates conflict-free.

## Updating

- **The tool:** `git pull upstream main`.
- **EdgeTX:** change the tags in `versions.yaml` (see the release pages of [edgetx](https://github.com/EdgeTX/edgetx/releases), [edgetx-sdcard](https://github.com/EdgeTX/edgetx-sdcard/releases) and [edgetx-sdcard-sounds](https://github.com/EdgeTX/edgetx-sdcard-sounds/releases)), then `deploy`. Keep firmware and sdcard on the same major.minor version.

## Flashing firmware

`deploy` puts the firmware on the card, e.g. `FIRMWARE/pocket-d218bfe.bin`. To flash it:

- **`.bin` radios:** with the radio off, hold both horizontal trims inward and power on. In the bootloader, choose *Write Firmware* and pick the file ([manual](https://manual.edgetx.org/installing-and-updating-edgetx/update-from-an-earlier-version-of-edgetx-using-the-bootloader)).
- **`.uf2` radios (STM32H7, e.g. TX16S MK3, TX15, GX15):** start the bootloader, connect USB and copy the `.uf2` onto the `EDGETX_UF2` drive ([manual](https://manual.edgetx.org/installing-and-updating-edgetx/updating-your-stm32h7-radio)).
- Or use [EdgeTX Buddy](https://buddy.edgetx.org/) or EdgeTX Companion.
