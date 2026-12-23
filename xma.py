"""A small XMA2 encoder: 16-bit stereo at 44.1 kHz with a loop, for the Xbox 360.

It uses the same simple frame layout as the game's own music: 512 samples a frame in four blocks of 128, middle / side
coding for all bands, 2 KB packets, a fresh start every 64 KB. Needs numpy only.
"""
import struct

import numpy as np

import xma_tables as T

N = 128                                                          # samples a block
LEAD = 384                                                       # samples in front of the music in the stream
FREQ = [100, 200, 300, 400, 510, 630, 770, 920, 1080, 1270, 1480, 1720, 2000, 2320, 2700, 3150, 3700, 4400, 5300, 6400,
        7700, 9500, 12000, 15500, 20675, 28575, 41375, 63875]
PACKET, BLOCK = 2048, 65536
ROOM = PACKET * 8 - 32                                           # bits of a packet after its header
SF_FIRST, SF_LOW, SF_HIGH = 22, 2, 32                          # scale factors: usual first one (45 / 2), lowest, highest


def bands():
    b = [0]
    for f in FREQ:
        o = (2 * N * f // 44100 + 2) & ~3
        if o > b[-1]:
            b.append(o)
        if o >= N:
            break
    b[-1] = N
    return np.array(b)


BANDS = bands()
WIDTH = np.diff(BANDS)
BAND_OF = np.repeat(np.arange(len(WIDTH)), WIDTH)


def codes(lengths):
    c, out = 0, []
    for n in lengths:
        out.append(c >> (32 - n))
        c += 1 << (32 - n)
    return np.array(out, np.int64), np.array(lengths, np.int64)


def table(lengths, symbols, size, escape):
    """-> code and length for every symbol; symbols without a code get the escape code"""
    c, n = codes(lengths)
    e = symbols.index(escape)
    code, length, has = np.full(size, c[e]), np.full(size, n[e]), np.zeros(size, bool)
    for i, s in enumerate(symbols):
        if s >= 0 and i != e:
            code[s], length[s], has[s] = c[i], n[i], True
    return code, length, has


V4 = table(T.VEC4_LEN, T.VEC4_SYM, 65536, -1)
V2 = table(T.VEC2_LEN, T.VEC2_SYM, 256, -1)
V1 = table(T.VEC1_LEN, T.VEC1_SYM, 101, 100)
SF_CODE, SF_LEN = codes(T.SCALE_LEN)
SF = {s: (int(c), int(n)) for s, c, n in zip(T.SCALE_SYM, SF_CODE, SF_LEN)}


def spectrum(x):
    """x: samples, a multiple of N, block k covers x[k*N : (k+2)*N] -> MDCT lines of every block"""
    k = len(x) // N - 1
    n = np.arange(2 * N)
    seg = np.lib.stride_tricks.as_strided(x, (k, 2 * N), (x.strides[0] * N, x.strides[0]))
    basis = np.cos(np.pi / N * np.outer(n + 0.5 + N / 2, np.arange(N) + 0.5)) * -np.sin(np.pi / (2 * N) * (n + 0.5))[:, None]
    out = np.empty((k, N), np.float32)
    for i in range(0, k, 4096):
        out[i:i + 4096] = seg[i:i + 4096] @ basis
    return out


def pack_vectors(q):
    """q: (blocks, N) whole numbers -> for every group of four lines five (value, length) fields, and the bits of each block"""
    a = np.abs(q).reshape(-1, 4)
    neg = (q.reshape(-1, 4) < 0)
    # signs: one bit for every line that is not zero, 1 = positive
    sign, count = np.zeros(len(a), np.int64), np.zeros(len(a), np.int64)
    for i in range(4):
        nz = a[:, i] > 0
        sign = np.where(nz, sign << 1 | ~neg[:, i], sign)
        count += nz
    small = (a < 16).all(1)
    key = np.where(small, a[:, 0] << 12 | a[:, 1] << 8 | a[:, 2] << 4 | a[:, 3], 0)
    whole = small & V4[2][key]
    val, ln = np.zeros((len(a), 6), np.int64), np.zeros((len(a), 6), np.int64)
    e4 = T.VEC4_SYM.index(-1)
    c4, n4 = codes(T.VEC4_LEN)
    val[:, 0], ln[:, 0] = np.where(whole, V4[0][key], c4[e4]), np.where(whole, V4[1][key], n4[e4])
    for half in (0, 1):
        x, y = a[:, 2 * half], a[:, 2 * half + 1]
        s = (x < 16) & (y < 16)
        key = np.where(s, x << 4 | y, 0)
        pair = s & V2[2][key]
        v, n = V2[0][key], V2[1][key]
        e2 = T.VEC2_SYM.index(-1)
        c2, n2 = codes(T.VEC2_LEN)
        single_v, single_n = np.full(len(a), c2[e2]), np.full(len(a), n2[e2])
        for w in (x, y):
            m = np.minimum(w, 100)
            cv, cn = V1[0][m], V1[1][m]
            big = w >= 100                                       # escape: 0 + 8 bits, or 10 + 16 bits
            r = np.where(big, w - 100, 0)
            two = big & (r > 255)
            cv = np.where(two, (cv << 18) | (2 << 16) | r, np.where(big, (cv << 9) | r, cv))
            cn = np.where(two, cn + 18, np.where(big, cn + 9, cn))
            if w is x:
                single_v, single_n = single_v << cn | cv, single_n + cn
            else:
                last_v, last_n = cv, cn
        f = 1 + 2 * half
        val[:, f], ln[:, f] = np.where(whole, 0, np.where(pair, v, single_v)), np.where(whole, 0, np.where(pair, n, single_n))
        val[:, f + 1], ln[:, f + 1] = np.where(whole | pair, 0, last_v), np.where(whole | pair, 0, last_n)
    val[:, 5], ln[:, 5] = sign, count
    return val.reshape(len(q), -1, 6), ln.reshape(len(q), -1, 6)


def loudness_steps(energy, offset):
    """Quantizer step in dB for every band of a frame: louder bands take more noise, quiet ones less."""
    e = 10 * np.log10(energy + 1e-3)
    spread = e.copy()                                            # noise is masked by louder neighbours, mostly upwards
    for i in range(1, e.shape[1]):
        spread[:, i] = np.maximum(spread[:, i], spread[:, i - 1] - 9)
    for i in range(e.shape[1] - 2, -1, -1):
        spread[:, i] = np.maximum(spread[:, i], spread[:, i + 1] - 18)
    return 0.62 * spread + offset


def expand(val, ln):
    """fields (value, length) -> bits, one byte each"""
    k = ln > 0
    val, ln = val[k], ln[k]
    end = np.cumsum(ln)
    owner = np.repeat(np.arange(len(ln)), ln)
    return (val[owner] >> (end[owner] - 1 - np.arange(int(end[-1]))) & 1).astype(np.uint8)


def encode_frames(pcm, quality, spare=0):
    """pcm: float (samples, 2) starting one block early -> list of frames as bit arrays, without length and last bit"""
    mid, side = (pcm[:, 0] + pcm[:, 1]) / 2, (pcm[:, 1] - pcm[:, 0]) / 2
    spec = np.stack([spectrum(np.ascontiguousarray(c)) for c in (mid, side)], 1)      # block, channel, line
    frames = len(spec) // 4
    spec = spec[:frames * 4].reshape(frames, 4, 2, N)
    out = []
    for f0 in range(0, frames, 512):
        out += encode_part(spec[f0:f0 + 512], quality, f0 == 0, spare if f0 + 512 >= frames else None)
    return out


def encode_part(spec, quality, first, last):
    frames = len(spec)
    s = spec
    left, right = s[:, :, 0] - s[:, :, 1], s[:, :, 0] + s[:, :, 1]
    loud = np.maximum((left ** 2).max(1), (right ** 2).max(1))                        # frame, line: loudest block and side
    energy = np.add.reduceat(loud, BANDS[:-1], axis=1) / WIDTH
    # the same steps for both channels: then it does not matter whether a decoder scales before or after middle / side
    step = np.repeat(loudness_steps(energy, quality)[:, None], 2, 1)
    step = np.maximum(step, 0)
    # one scale factor is 2 dB; first one relative to 45 / 2, the others to the one before
    sf = np.round(step / 2).astype(np.int64)
    sf = np.maximum(sf, sf.max(2, keepdims=True) - (SF_HIGH - SF_LOW))
    for i in range(1, sf.shape[2]):
        sf[:, :, i] = np.clip(sf[:, :, i], sf[:, :, i - 1] - 50, sf[:, :, i - 1] + 50)
    # Only the distance to the loudest band counts, but the console's decoder makes loud noise of values below 0 (FFmpeg does
    # not): keep all of them inside a range that is known to play right.
    low, high = (sf - sf[:, :, :1]).min(2), (sf - sf[:, :, :1]).max(2)
    base = np.maximum(np.minimum(SF_FIRST, SF_HIGH - high), SF_LOW - low)
    if (base + low < SF_LOW).any() or (base + high > SF_HIGH).any():
        raise ValueError("scale factors out of range")
    base = (base - SF_FIRST).tolist()
    top = sf.max(2)                                              # frame, channel: real step of the loudest band / 2 dB
    quant = 2 * top                                              # dB
    # rounding a little towards zero saves bits where it is not heard
    q = np.sign(s).astype(np.int64) * np.floor(np.abs(s) / 10 ** (sf[:, None][..., BAND_OF] / 10.0) + 0.42).astype(np.int64)
    val, ln = pack_vectors(q.reshape(-1, N))
    val, ln = val.reshape(frames, 4, 2, N // 4, 6), ln.reshape(frames, 4, 2, N // 4, 6)
    used = (q.reshape(frames, 4, 2, N // 4, 4) != 0).any(4)
    groups = np.where(used.any(3), N // 4 - used[..., ::-1].argmax(3), 0)             # groups of four up to the last sound
    ln = np.where(np.arange(N // 4)[None, None, None, :, None] < groups[..., None, None], ln, 0)
    vals, lens, bits = [], [], np.zeros(frames, np.int64)        # all fields of all frames, turned into bits at once
    sf, quant, groups = sf.tolist(), quant.tolist(), groups.tolist()
    for f in range(frames):
        v, n = [1, 0b111111, 0, 0], [1, 6, 1, 8]                 # channels alike, 4 x 128 samples, no volume change
        if first and f == 0:
            v += [0b11, 512, 0]
            n += [2, 10, 1]
        elif last is not None and f == frames - 1:
            v += [0b101, last]                                   # samples behind the loop's end
            n += [3, 10]
        else:
            v.append(0)
            n.append(1)
        size0 = len(vals)
        lo, hi = min(quant[f]), max(quant[f])
        size = (hi - lo - 1).bit_length() if hi - lo > 1 else 0
        sent = False
        for b in range(4):
            g = groups[f][b]
            v += [0b00001, g[0] > 0, g[1] > 0]                   # no extra header, reserved, middle / side everywhere
            n += [5, 1, 1]
            if not (g[0] or g[1]):
                continue
            v += [1, g[0], g[1]]
            n += [1, 6, 6]
            d = lo - 90
            if -32 < d < 31:
                v.append(d & 63)
                n.append(6)
            else:
                v.append(31 if d > 0 else 32)
                n.append(6)
                r = d - 31 if d > 0 else -32 - d
                while r >= 31:
                    v.append(31)
                    n.append(5)
                    r -= 31
                v.append(r)
                n.append(5)
            v.append(size)
            n.append(3)
            for c in (0, 1):
                more = quant[f][c] - lo
                v.append(more > 0)
                n.append(1)
                if more and size:
                    v.append(more - 1)
                    n.append(size)
            for c in (0, 1):
                if sent:                                         # same scale factors as in the block before
                    v.append(0)
                    n.append(1)
                    continue
                if b:
                    v.append(1)
                    n.append(1)
                v.append(1)                                      # 2 dB each
                n.append(2)
                prev = sf[f][c][0] - base[f][c]
                for x in sf[f][c]:
                    code, k = SF[x - prev]
                    v.append(code)
                    n.append(k)
                    prev = x
            sent = True
            for c in (0, 1):
                if g[c]:
                    v.append(0)                                  # run-level table 0 for the rest: nothing but its end
                    n.append(1)
                    vals += [np.array(v, np.int64), val[f, b, c, :g[c]].ravel()]
                    lens += [np.array(n, np.int64), ln[f, b, c, :g[c]].ravel()]
                    v, n = [], []
                    if g[c] < N // 4:
                        v.append(T.END0[1])
                        n.append(T.END0[0])
        vals.append(np.array(v, np.int64))
        lens.append(np.array(n, np.int64))
        bits[f] = sum(int(x.sum()) for x in lens[size0:])
    stream = expand(np.concatenate(vals), np.concatenate(lens))
    return np.split(stream, np.cumsum(bits)[:-1])


def packets(frames):
    """frames -> stream of 2 KB packets, 64 KB blocks that start with a whole frame; and the frame count up to each block's end"""
    data, ends, i, n = bytearray(), [], 0, len(frames)
    size = [len(f) + 17 for f in frames]                         # 15 bits length in front, a spare bit, "another frame starts here"
    while i < n:
        room, j, used = ROOM * 32, i, 0
        while j < n and used + size[j] <= room:
            used += size[j]
            j += 1
        count = -(-used // ROOM) if j == n else 32
        bits = np.ones(count * ROOM, np.uint8)
        start, at = [], 0
        for k in range(i, j):
            start.append(at)
            at += size[k]
        where = np.array(start) // ROOM
        for k in range(i, j):
            a = start[k - i]
            L = size[k]
            bits[a:a + 15] = [L >> s & 1 for s in range(14, -1, -1)]
            bits[a + 15:a + L - 2] = frames[k]
            bits[a + L - 2] = 1
            bits[a + L - 1] = k + 1 < j and where[k + 1 - i] == where[k - i]
        for p in range(count):
            here = np.flatnonzero(where == p)
            begin = start[here[0]] - p * ROOM if len(here) else 0x7FFF
            head = len(here) << 26 | begin << 11 | 1 << 8
            data += struct.pack(">I", head) + np.packbits(bits[p * ROOM:(p + 1) * ROOM]).tobytes()
        ends.append(j)
        i = j
    return bytes(data), ends


def encode(pcm, loop_start, quality=0.0):
    """pcm: int16 (samples, 2), loop from loop_start to the end; loop start and length are multiples of 128 -> .xma file"""
    n = len(pcm)
    if loop_start % N or (n - loop_start) % N:
        raise ValueError("loop points must be multiples of 128 samples")
    # behind the end the music goes on with the loop's beginning, so the jump back is seamless
    total = -(-(LEAD + n) // 512) * 512
    tail = total - LEAD - n + 2 * N
    loop = pcm[loop_start:]
    more = np.tile(loop, (-(-tail // len(loop)), 1))[:tail]
    x = np.concatenate([np.zeros((LEAD, 2), np.int16), pcm, more], dtype=np.float32)
    data, ends = packets(encode_frames(x[:total + N], quality, total - LEAD - n))
    fmt = struct.pack("<HHIIHHHHIIIIIIIBBH", 0x166, 2, 44100, int(len(data) * 44100 / n), 4, 16, 34, 1, 0, total, BLOCK, 0, n,
                      LEAD + loop_start, n - loop_start, 0, 4, len(ends))
    seek = b"".join(struct.pack(">I", e * 512) for e in ends)
    body = b"WAVE" + b"".join(k + struct.pack("<I", len(v)) + v for k, v in ((b"fmt ", fmt), (b"seek", seek), (b"data", data)))
    return b"RIFF" + struct.pack("<I", len(body)) + body
