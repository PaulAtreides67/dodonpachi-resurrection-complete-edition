"""The iPhone soundtrack as a Sound Pack for the Xbox 360 game, made from the player's own iPhone copy.

Each tune is an intro and a loop (WAV, 22.05 kHz). Both are brought to 44.1 kHz, joined, encoded as XMA2 with a loop point and put
into a content package.
"""
import hashlib
import struct
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import xma

QUALITY = 25.0                                                   # dB, higher = smaller files
TRACKS = {                                                       # archive: (intro, loop) = numbers of the iPhone files
    "ma01": (None, 108), "ma02": (109, 110), "ma03": (97, 98), "ma04": (93, 94), "ma05": (None, 107), "ma06": (105, 106),
    "ma07a": (111, 112), "ma07b": (113, 114), "ma08a": (115, 116), "ma08b": (117, 118), "ma09a": (119, 120),
    "ma09b": (121, 122), "ma10": (123, 124), "ma11": (100, 101), "ma12": (102, 103), "ma13": (95, 96)}
SAME = {"ma14": "ma12"}                                          # the secret boss has no tune of its own on the iPhone
FILES = sorted({n for t in TRACKS.values() for n in t if n is not None})
TAPS, PHASES = 32, 2048


def wav(data):
    """-> samples of a 22.05 kHz 16-bit stereo WAV"""
    at = 12
    form = body = None
    while at + 8 <= len(data):
        name, size = data[at:at + 4], struct.unpack_from("<I", data, at + 4)[0]
        if name == b"fmt ":
            form = struct.unpack_from("<HHIIHH", data, at + 8)
        elif name == b"data":
            body = data[at + 8:at + 8 + size]
        at += 8 + size + (size & 1)
    if form is None or body is None or (form[0], form[1], form[2], form[5]) != (1, 2, 22050, 16):
        raise ValueError("unexpected sound format")
    return np.frombuffer(body[:len(body) // 4 * 4], "<i2").reshape(-1, 2)


def stretch(x, start, step, count):
    """16-bit: count samples of x (band limited, 11 kHz) at start, start + step, ..."""
    out = np.empty((count, 2), np.int16)
    k = np.arange(1 - TAPS // 2, TAPS // 2 + 1)
    d = np.arange(PHASES + 1)[:, None] / PHASES - k
    table = np.sinc(d) * np.cos(np.pi * d / (TAPS + 2)) ** 2
    table /= table.sum(1, keepdims=True)
    slope = np.diff(table, axis=0)
    for i in range(0, count, 1 << 16):
        t = start + step * np.arange(i, min(i + (1 << 16), count))
        base = np.floor(t).astype(np.int64)
        phase = (t - base) * PHASES
        p = phase.astype(np.int64)
        w = table[p] + slope[p] * (phase - p)[:, None]
        out[i:i + len(t)] = np.clip(np.rint(np.einsum("ntc,nt->nc", x[base[:, None] + k], w)), -32768, 32767)
    return out


def tune(intro, loop):
    """-> (samples at 44.1 kHz, loop start); loop start and loop length are multiples of 128 samples"""
    n = len(loop)
    length = int(round(2 * n / 128)) * 128
    step = n / length                                            # 0.5 but for a few parts in 100,000
    pad = 64
    before = intro if intro is not None else loop[-pad:]
    x = np.concatenate([np.zeros((pad, 2)), before, loop, loop[:pad]]).astype(np.float64)
    zero = pad + len(before)                                     # the loop's first sample
    lead = -(-int(len(before) / step) // 128) * 128 if intro is not None else 0
    skip = max(0, int(np.ceil((lead * step - zero + TAPS) / step)))                   # silence in front of the intro
    y = np.zeros((lead + length, 2), np.int16)
    y[skip:] = stretch(x, zero - (lead - skip) * step, step, lead + length - skip)
    return y, lead


def make_track(job):
    name, intro, loop = job
    pcm, start = tune(wav(intro) if intro is not None else None, wav(loop))
    return name, xma.encode(pcm, start, QUALITY)


def make_tracks(files, workers, progress=lambda: None):
    """files: {number: WAV file} -> {archive: XMA file}"""
    jobs = [(k, files[a] if a is not None else None, files[b]) for k, (a, b) in TRACKS.items()]
    jobs.sort(key=lambda j: -len(j[2]))
    out = {}
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            for name, data in pool.map(make_track, jobs):
                out[name] = data
                progress()
    else:
        for j in jobs:
            out[j[0]] = make_track(j)[1]
            progress()
    for a, b in SAME.items():
        out[a] = out[b]
    return out


# ---- package

BLOCK, PER0, PER1 = 0x1000, 170, 28900


def archive(head, payload):
    """one-file archive: the header of the game's own music archive with new sizes"""
    h = bytearray(head)
    name = h.index(b".\\")
    struct.pack_into(">I", h, 4, len(h) + len(payload))
    struct.pack_into(">I", h, name - 4, len(h))
    size = next(o for o in (name - 8, name - 12) if struct.unpack_from(">I", h, o)[0])
    struct.pack_into(">I", h, size, len(payload))
    return bytes(h) + payload


def package(head, files):
    """head: first 0xB000 bytes of a content package, files: {name: data} -> (file name, package)"""
    u24 = lambda v: v.to_bytes(3, "little")
    blocks, chain, table = [b""], [0xFFFFFF], bytearray()
    for name, data in sorted(files.items()):
        n, start = -(-len(data) // BLOCK), len(blocks)
        for k in range(n):
            blocks.append(data[k * BLOCK:(k + 1) * BLOCK].ljust(BLOCK, b"\0"))
            chain.append(start + k + 1 if k + 1 < n else 0xFFFFFF)
        b = name.encode("ascii")
        table += b.ljust(0x28, b"\0") + bytes([len(b)]) + u24(n) + u24(n) + u24(start) + b"\xff\xff" + struct.pack(">I", len(data)) + bytes(8)
    blocks[0] = bytes(table).ljust(BLOCK, b"\0")
    total = len(blocks)
    if not PER0 < total <= PER1:
        raise ValueError("package size")
    sha = lambda b: hashlib.sha1(b).digest()
    out, top = bytearray(head[:0xB000]), bytearray()
    for g in range(0, total, PER0):
        part = range(g, min(g + PER0, total))
        t = b"".join(sha(blocks[b]) + struct.pack(">I", 0x80000000 | chain[b]) for b in part).ljust(BLOCK, b"\0")
        if g == PER0:
            top_at = len(out)
            out += bytes(BLOCK)                                  # the table of tables lies in front of the second group
        out += t
        top += sha(t) + bytes(4)
        for b in part:
            out += blocks[b]
    top = bytes(top).ljust(BLOCK, b"\0")
    out[top_at:top_at + BLOCK] = top
    out[0x381:0x395] = sha(top)
    struct.pack_into(">I", out, 0x395, total)
    struct.pack_into(">Q", out, 0x34C, len(out) - 0xB000)
    out[0x32C:0x340] = sha(bytes(out[0x344:0xB000]))
    return out[0x32C:0x340].hex().upper() + "43", bytes(out)
