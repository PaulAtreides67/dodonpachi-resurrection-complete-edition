"""Reads the pictures and the music out of the player's own copy of the iPhone version (.ipa)."""
import hashlib
import re
import zipfile

import numpy as np

KEY = np.frombuffer(bytes.fromhex("6c375173"), "u1")
DATA = re.compile(r"^Payload/[^/]+\.app/data(\d{4})\.bin$")


def files(path, wanted):
    """wanted: {number: SHA-1} -> ({number: data}, state), state = "ok", "other" (not this game) or "different" (another edition)"""
    try:
        with zipfile.ZipFile(path) as z:
            names = {int(m.group(1)): n for n in z.namelist() for m in [DATA.match(n)] if m}
            if not all(n in names for n in wanted):
                return {}, "other"
            out = {}
            for n, want in wanted.items():
                b = np.frombuffer(z.read(names[n]), "u1")
                b = (b ^ np.resize(KEY, len(b))).tobytes()
                if hashlib.sha1(b).hexdigest() != want:
                    return {}, "different"
                out[n] = b
            return out, "ok"
    except (zipfile.BadZipFile, RuntimeError, NotImplementedError, EOFError, OSError):
        return {}, "other"
