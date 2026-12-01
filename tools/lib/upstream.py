"""Download EdgeTX release assets (cached) and find the files we need in them.

What the releases contain (the three repos are released separately):
- EdgeTX/edgetx-sdcard: <package>.zip per screen type (bw128x64, c480x272, ...) holding the SD card
  root, and sdcard.json mapping each radio to its package: [name, "<target>-", package].
- EdgeTX/edgetx-sdcard-sounds: edgetx-sdcard-sounds-<voice>-<X.Y.Z>.zip (voice e.g. en_gb-libby),
  holding SOUNDS/<lang>/... so it also unpacks at the SD card root.
- EdgeTX/edgetx: edgetx-firmware-<tag>.zip holding <target>-<sha>.bin (.uf2 on STM32H7 radios)
  and fw.json: [name, "<target>-"]. fw.json can list targets without a file, so use the file names.
"""
import json
import re
import shutil
import urllib.error
import urllib.request
import zipfile

from .config import CACHE, FIRMWARE, SDCARD, SOUNDS, BuildError, choices

FIRMWARE_FILE = re.compile(r"(?P<target>.+)-[0-9a-f]+\.(bin|uf2)")


def download(repo, tag, asset):
    """Return the path of a release asset in .cache/, downloading it only if missing."""
    path = CACHE / repo.split("/")[1] / tag / asset
    if path.exists():
        return path
    url = f"https://github.com/{repo}/releases/download/{tag}/{asset}"
    print(f"  downloading {url}")
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(path.name + ".part")
    try:
        with urllib.request.urlopen(url) as response, open(partial, "wb") as f:
            shutil.copyfileobj(response, f)
    except urllib.error.URLError as e:
        raise BuildError(f"cannot download {url}: {e}") from None
    partial.replace(path)  # only complete downloads end up in the cache
    return path


def github_api(path):
    url = f"https://api.github.com/repos/{path}"
    try:
        with urllib.request.urlopen(url) as response:
            return json.load(response)
    except urllib.error.URLError as e:
        raise BuildError(f"cannot fetch {url}: {e}") from None


def latest_tag(repo):
    """Latest stable release tag (GitHub skips prereleases such as 'latest' and 'nightly')."""
    return github_api(f"{repo}/releases/latest")["tag_name"]


def voices(tag):
    """Voice names in an edgetx-sdcard-sounds release, from its asset names."""
    asset = re.compile(rf"edgetx-sdcard-sounds-(.+)-{re.escape(tag.lstrip('v'))}\.zip")
    assets = github_api(f"{SOUNDS}/releases/tags/{tag}")["assets"]
    return sorted(m[1] for a in assets if (m := asset.fullmatch(a["name"])))


def sdcard_packages(tag):
    """{target: package} from the sdcard.json of an edgetx-sdcard release."""
    sdcard_json = json.loads(download(SDCARD, tag, "sdcard.json").read_text(encoding="utf-8"))
    return {prefix.rstrip("-"): package for _, prefix, package in sdcard_json["targets"]}


def sdcard_zip(tag, target, package=None):
    """The <package>.zip of an edgetx-sdcard release, and the package name.

    Without a package, it is looked up from the firmware target in the release's sdcard.json.
    """
    by_target = sdcard_packages(tag)
    packages = set(by_target.values())
    if not package:
        if target not in by_target:
            raise BuildError(f"edgetx-sdcard {tag} has no package for target '{target}'; "
                             f"set 'package:' in radio.yaml. Available: {choices(packages)}")
        package = by_target[target]
    elif package not in packages:
        raise BuildError(f"unknown package '{package}' in edgetx-sdcard {tag}. Available: {choices(packages)}")
    return download(SDCARD, tag, f"{package}.zip"), package


def sounds_zip(tag, voice):
    """The voice pack zip of an edgetx-sdcard-sounds release, e.g. voice 'en_gb-libby'."""
    try:
        return download(SOUNDS, tag, f"edgetx-sdcard-sounds-{voice}-{tag.lstrip('v')}.zip")
    except BuildError as e:
        raise BuildError(f"{e}\n  Is voice '{voice}' right? Voices are listed at "
                         f"https://github.com/{SOUNDS}/releases/tag/{tag}") from None


def firmware_zip(tag):
    """The firmware zip of an EdgeTX release, and {target: file name} of the firmware files in it."""
    path = download(FIRMWARE, tag, f"edgetx-firmware-{tag}.zip")
    with zipfile.ZipFile(path) as z:
        return path, {m["target"]: name for name in z.namelist() if (m := FIRMWARE_FILE.fullmatch(name))}


def firmware_targets(tag):
    """{target: radio name} for the firmware files in a release, with the names from its fw.json."""
    path, files = firmware_zip(tag)
    with zipfile.ZipFile(path) as z:
        names = {prefix.rstrip("-"): name for name, prefix in json.loads(z.read("fw.json"))["targets"]}
    return {target: names.get(target, target) for target in files}


def firmware_file(tag, target):
    """The firmware zip of an EdgeTX release and the name of the target's file in it."""
    path, files = firmware_zip(tag)
    if target not in files:
        raise BuildError(f"unknown firmware target '{target}' in EdgeTX {tag}. Available: {choices(files)}")
    return path, files[target]
