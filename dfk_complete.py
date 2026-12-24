#!/usr/bin/env python3
"""DoDonPachi Resurrection Complete Edition: patcher for the Xbox 360 game (Japanese and PAL/NTSC versions).

  Drop the game folder on the program, or:  python dfk_complete.py <game folder> [<iPhone copy.ipa>]

The game folder is only read. The finished files go into a new folder, "COPY TO XBOX", next to the program.
The iPhone copy (.ipa) can also be in the game folder or next to the program.
Running from source: see requirements.txt.
"""
import hashlib
import io
import json
import multiprocessing
import os
import shutil
import struct
import sys
import zipfile

os.environ["OPENBLAS_NUM_THREADS"] = "1"                         # before numpy is loaded: saves a lot of memory
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ios_art  # noqa: E402
import iphone  # noqa: E402
import soundtrack  # noqa: E402
from respatch import apply_runs, build_res  # noqa: E402
from stfs import Stfs, walk  # noqa: E402
from xexbuild import build_xex  # noqa: E402
from xexcommon import unpack_basic  # noqa: E402
from xexpatch import apply_patch  # noqa: E402

PROGRAM_DIR = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else HERE
DATA_NAME = "dfk_data.bin"                                      # dfk_qol.py sets its own
OUT_NAME = "COPY TO XBOX"
GAME_PART, PACK_PART = "1 - Game folder", "2 - Hard drive"
VERSIONS = {"jp": ("Japanese version", "435A07DC"), "pal": ("PAL/NTSC version", "545A07D2")}
TU_NAME = "TU_11LK1US_000000C000000.00000000000G3"
DLC_NAMES = {"dat15.bin": "Black Label", "dat111.bin": "Ver 1.51"}


class Problem(Exception):
    """Something the player can fix; the text is shown as it is."""


def sha1(b):
    return hashlib.sha1(b).hexdigest()


def read(path, size=-1):
    with open(path, "rb") as f:
        return f.read(size)


def local(folder, key):
    return os.path.join(folder, *key.split("/"))


def is_game(folder):
    return os.path.isfile(os.path.join(folder, "default.xex")) and os.path.isfile(os.path.join(folder, "dat12.bin"))


def find_game(arg):
    if arg:
        p = os.path.abspath(arg.strip().strip('"'))
        if os.path.isfile(p):
            p = os.path.dirname(p)
        if is_game(p):
            return p
        if os.path.isdir(p):                                     # one folder too high?
            inner = [os.path.join(p, n) for n in os.listdir(p) if n != OUT_NAME and is_game(os.path.join(p, n))]
            if len(inner) == 1:
                return inner[0]
        raise Problem("This is not the game folder:\n  %s\n"
                      "The right folder has default.xex, dat12.bin and a res folder in it." % p)
    if is_game(PROGRAM_DIR):
        return PROGRAM_DIR
    return find_game(input("Drag the game folder into this window and press Enter: ") or ".")


def nearby(game):
    """All files next to the patcher and in the game folder."""
    paths = [os.path.join(PROGRAM_DIR, n) for n in sorted(os.listdir(PROGRAM_DIR))]
    for folder, dirs, names in os.walk(game):
        dirs[:] = [d for d in dirs if d != OUT_NAME]
        paths += [os.path.join(folder, n) for n in sorted(names)]
    return [p for p in dict.fromkeys(os.path.normpath(p) for p in paths) if os.path.isfile(p)]


def read_iphone(paths, wanted):
    """Pictures and music of the iPhone version, from the first .ipa that has the right ones."""
    ipas = [p for p in paths if p.lower().endswith(".ipa")]
    if not ipas:
        raise Problem("Your copy of the iPhone version is missing.\n"
                      "Put its .ipa file into the game folder or next to the patcher, then try again.\n"
                      "Hibachi and the soundtrack of Smartphone mode are made from it.")
    states = []
    for p in ipas:
        found, state = iphone.files(p, wanted)
        if state == "ok":
            print("iPhone copy: %s" % os.path.basename(p))
            return found
        states.append("  %s: %s" % (os.path.basename(p), {
            "other": "this is not DoDonPachi Resurrection, or the file is damaged",
            "different": "this is another edition of the game, the patcher needs the HD version"}[state]))
    raise Problem("This iPhone copy can't be used:\n%s\n"
                  "The patcher needs the HD version of DoDonPachi Resurrection (1.0.0 or 1.0.1.3)." % "\n".join(states))


def packages(paths, title):
    """Title update and DLC packages of this game, in the game folder or next to the patcher."""
    out = []
    for p in paths:
        if os.path.getsize(p) > 0xB000:
            head = read(p, 0x364)
            if head[:4] in (b"LIVE", b"CON ", b"PIRS") and head[0x360:0x364].hex().upper() == title:
                out.append(p)
    return out


def from_packages(found, wanted):
    """{file name: bytes} for the wanted files (name -> SHA-1) that are in one of the packages."""
    out = {}
    for p in found:
        try:
            package = Stfs(p)
            entries = {e.path().replace("\\", "/"): e for e in walk(package.read_tree()) if not e.is_dir}
        except Exception:
            continue                                             # not a package with files, for example the game itself
        for name in wanted:
            if name in entries and name not in out:
                data = package.read_file(entries[name], verify=True)
                if sha1(data) == wanted[name]:
                    out[name] = data
    return out


def not_original(key):
    return Problem("%s is not the original file from the game disc.\n"
                   "Copy the game from your disc again (or from an unpatched backup) and try once more." % key.replace("/", "\\"))


def original(game, key, want):
    path = local(game, key)
    if not os.path.isfile(path):
        raise Problem("%s is missing in the game folder." % key.replace("/", "\\"))
    data = read(path)
    if sha1(data) != want:
        raise not_original(key)
    return data


def read_title_update(found, game, want):
    ups = [p for p in found if sha1(read(p)) == want] if found else []
    if not ups:
        raise Problem("The title update file is missing, or it is a different one.\n"
                      "Copy this file from your console into the game folder and try again:\n  %s\n"
                      "It is in Content\\0000000000000000\\435A07DC\\000B0000\\ on the console." % TU_NAME)
    package = Stfs(ups[0])
    out = {e.path().replace("\\", "/"): package.read_file(e, verify=True) for e in walk(package.read_tree()) if not e.is_dir}
    good, total = package.hash_checks
    if not total or good != total:
        raise Problem("The title update file is damaged. Copy it from the console again.")
    return out


def build_program(info, raw, updates):
    if info["patch"]:
        header, image, state = apply_patch(raw, updates[info["patch"]])
        if not state.get("signature_digest_match"):
            raise RuntimeError("title update check failed: " + info["source"])
    else:
        image, _ = unpack_basic(raw)
        header = raw[:struct.unpack_from(">I", raw, 8)[0]]
    done = build_xex(apply_runs(header, info["header"]), apply_runs(image, info["runs"]))
    if sha1(done) != info["out_sha1"]:
        raise RuntimeError("check failed: " + info["source"])
    return done


def run(args):
    data = os.path.join(HERE, DATA_NAME)
    if not os.path.isfile(data):
        raise Problem("%s is missing. Download the patcher again." % DATA_NAME)
    with zipfile.ZipFile(io.BytesIO(read(data))) as z:
        about = json.loads(z.read("info.json"))
        print("%s %s\n" % (about["name"], about["version"]))
        extra = [os.path.abspath(a) for a in args if a.lower().endswith(".ipa")]
        rest = [a for a in args if not a.lower().endswith(".ipa")]
        game = find_game(rest[0] if rest else None)
        have = sha1(read(os.path.join(game, "default.xex")))
        for version, (label, title) in VERSIONS.items():
            patch = json.loads(z.read(version + ".json"))
            if patch["default_sha1"] == have:
                break
        else:
            raise not_original("default.xex")
        new = z.read(version + ".new")
    print("Game folder: %s\nFound the %s.\n" % (game, label))

    out = os.path.join(PROGRAM_DIR, OUT_NAME)
    if os.path.normcase(os.path.realpath(out)) == os.path.normcase(os.path.realpath(game)):
        raise Problem("That is the finished folder. Use the original game folder instead.")
    if os.path.isdir(out) and os.listdir(out):
        raise Problem("There is already a \"%s\" folder next to the patcher.\nMove or delete it, then try again." % OUT_NAME)
    size = sum(v["size"] for v in list(patch["files"].values()) + list(patch["res"].values()))
    if shutil.disk_usage(PROGRAM_DIR).free < size + (100 << 20):
        raise Problem("Not enough free space next to the patcher. It needs about %d MB." % ((size >> 20) + 100))

    paths = extra + nearby(game)
    music = patch.get("music")                                   # the QoL patch has no Smartphone mode: no soundtrack, no iPhone copy
    phone = read_iphone(paths, {int(n): h for n, h in about["iphone"].items()}) if music else {}
    game_part = GAME_PART if music else ""
    found = packages(paths, title)
    updates = {}
    if patch["tu_sha1"]:
        updates = read_title_update([p for p in found if os.path.getsize(p) < (16 << 20)], game, patch["tu_sha1"])
    dlc = from_packages(found, {v["source"]: v["source_sha1"] for v in patch["files"].values() if v["dlc"]})
    missing = [DLC_NAMES[v["source"]] for v in patch["files"].values() if v["dlc"] and v["source"] not in dlc]
    disc_music = original(game, *music["mm"]) if music else None
    steps = len(patch["files"]) + len(patch["res"]) - len(missing) + (len(soundtrack.TRACKS) if music else 0)
    n = 0
    pending = []

    def step():
        nonlocal n
        n += 1
        print("\rWorking: step %d of %d " % (n, steps), end="", flush=True)

    def keep(part, key, content):
        path = local(os.path.join(out, part), key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        pending.append(path)
        with open(path + ".tmp", "wb") as f:
            f.write(content)

    try:
        for key, info in patch["files"].items():
            if info["dlc"]:
                if info["source"] not in dlc:
                    continue
                raw = dlc[info["source"]]
            else:
                raw = original(game, info["source"], info["source_sha1"])
            keep(game_part, key, build_program(info, raw, updates))
            step()
        pieces = ios_art.pieces({k: ios_art.page(phone[k]) for k in ios_art.PAGES}) if music else {}
        for key, info in patch["res"].items():
            done = build_res(info, original(game, key, info["source_sha1"]) if info["source_sha1"] else b"", new, pieces)
            if sha1(done) != info["sha1"]:
                raise RuntimeError("check failed: " + key)
            keep(game_part, key, done)
            step()
        if music:
            cut = lambda at: new[at[0]:at[0] + at[1]]
            tracks = soundtrack.make_tracks({k: phone[k] for k in soundtrack.FILES}, max(1, min(4, (os.cpu_count() or 2) // 2)), step)
            archives = {name + ".bin": soundtrack.archive(cut(music["archives"][name]), data) for name, data in tracks.items()}
            pack, content = soundtrack.package(cut(music["head"]), {**archives, "mm.bin": disc_music})
            keep(PACK_PART, "Content/0000000000000000/%s/00000002/%s" % (title, pack), content)
        for path in pending:
            os.replace(path + ".tmp", path)
    except BaseException:
        print()
        for path in pending:
            if os.path.exists(path + ".tmp"):
                os.remove(path + ".tmp")
        for folder, _dirs, _names in os.walk(out, topdown=False):     # no empty folder after an error
            if not os.listdir(folder):
                os.rmdir(folder)
        raise

    print("\n\nDone! Your game folder was not changed.\n")
    print("The new files are here:\n  %s\n" % out)
    todo = ["Copy everything inside \"%s\" over the game on your console and replace the old files." % (game_part or OUT_NAME)]
    if music:
        todo.append("Copy the Content folder inside \"%s\" to the hard drive of your console (Hdd1), where there is already\n"
                    "   a Content folder. This adds the iPhone soundtrack, nothing is replaced." % PACK_PART)
    if patch["tu_sha1"]:
        todo.append("Turn off the game's title update in Aurora or FSD. The new files already include it.")
    for i, line in enumerate(todo, 1):
        print("%d. %s" % (i, line))
    if missing:
        print("\nNot patched, because the DLC was not in the game folder: %s." % ", ".join(missing))
        print("If you have this DLC on your console, copy its file into the game folder and run the patcher again.")


def main(argv):
    code = 0
    try:
        run(argv[1:])
    except Problem as e:
        print("\n%s" % e)
        code = 1
    except (KeyboardInterrupt, EOFError):
        print("\nStopped.")
        code = 1
    except PermissionError as e:
        print("\nWindows did not allow writing here:\n  %s\nMove the patcher to another folder, for example the desktop, "
              "and try again." % (e.filename or PROGRAM_DIR))
        code = 1
    except Exception as e:
        print("\nSomething went wrong: %s: %s\nPlease report this on the GitHub page." % (type(e).__name__, e))
        code = 1
    if sys.stdin is not None and sys.stdin.isatty():
        try:
            input("\nPress Enter to close this window.")
        except (KeyboardInterrupt, EOFError):
            pass
    return code


if __name__ == "__main__":
    multiprocessing.freeze_support()
    sys.exit(main(sys.argv))
