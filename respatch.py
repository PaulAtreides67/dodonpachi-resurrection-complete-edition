"""Puts the patched files together from the player's own files and the patch data."""

import numpy as np

BITS = [format(i, "08b") for i in range(256)]


def apply_runs(data, runs):
    out = bytearray(data)
    for off, new in runs:
        new = bytes.fromhex(new)
        if off + len(new) > len(out):
            raise ValueError("patch data out of range")
        out[off:off + len(new)] = new
    return bytes(out)


def sheet_guess(art, size, pieces):
    """What the player's iPhone pictures say about a sprite sheet: 16-bit TGA with only those sprites on it, the rest 0.
    art: [scale, sheet width, [[sprite, row, column], ...]]"""
    scale, width, places = art
    sheet = np.zeros((size - 18) // 2, "<u2")
    sheet = sheet[:len(sheet) // width * width].reshape(-1, width)
    for name, y, x in places:
        p = pieces[name, scale]
        part = sheet[y:y + p.shape[0], x:x + p.shape[1]]
        seen = p >> 15 == 1
        part[seen] = p[seen]
    return (bytes(18) + sheet.tobytes()).ljust(size, b"\0")


def add_guess(flags, payload, at, guess):
    """Single bytes of a changed piece are stored as the difference from the guess. at = where the piece starts in the picture"""
    out = bytearray(payload)
    i = 0
    for c in flags:
        if c == "0":
            out[i] ^= guess[at]
            i += 1
            at += 1
        else:
            at += (out[i + 1] & 31) + 3
            i += 2
    return bytes(out)


def edit_picture(packed, ops, new, guess=None):
    """A packed picture is a string of flag bits and a payload. Kept pieces come from the original, changed ones are new.
    ops: ["k", first flag, flags, payload start, payload length] = keep;
    ["w", flags, new start, payload length, place in the picture] = new
    (new data: the flags as bits, filled up to a whole byte, then the payload)"""
    n = int.from_bytes(packed[4:8], "big")
    size = (n + 7) // 8
    flags = "".join([BITS[b] for b in packed[12:12 + size]])[:n]
    payload = packed[12 + size:]
    f, p = [], []
    for kind, *op in ops:
        if kind == "k":
            f.append(flags[op[0]:op[0] + op[1]])
            p.append(payload[op[2]:op[2] + op[3]])
        else:
            at = op[1] + (op[0] + 7) // 8
            f.append("".join([BITS[b] for b in new[op[1]:at]])[:op[0]])
            piece = new[at:at + op[2]]
            p.append(add_guess(f[-1], piece, op[3], guess) if guess else piece)
    f = "".join(f)
    n = len(f)
    size = (n + 7) // 8
    return (packed[:4] + n.to_bytes(4, "big") + (size + 12).to_bytes(4, "big")
            + int(f + "0" * (-n % 8), 2).to_bytes(size, "big") + b"".join(p))


def build_res(info, source, new, pieces):
    """One res file. Pieces: n = new data, f = part of the game's file, z = a packed picture of the game's file with changes
    (with the size of the unpacked picture and its iPhone sprites, if there are any)."""
    out = []
    for op in info["ops"]:
        if op[0] == "n":
            piece = new[op[1]:op[1] + op[2]]
        else:
            piece = source[op[1]:op[1] + op[2]]
        if len(piece) != op[2]:
            raise ValueError("a source file is too short")
        if op[0] == "z":
            piece = edit_picture(piece, op[3], new, sheet_guess(op[5], op[4], pieces) if len(op) > 4 else None)
        out.append(piece)
    return b"".join(out)
