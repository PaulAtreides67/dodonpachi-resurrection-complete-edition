"""xexpatch.py: apply a XEX2 delta patch (.xexp / .dllp) to a base executable's loaded image.

  python xexpatch.py <base.xex> <patch.xexp> <out_image.bin> [<out_header.bin>]

Port of Xenia's delta patch path (xenia-project/xenia master):
  src/xenia/cpu/xex_module.cc
    XexModule::ApplyPatch (line 200): header delta at 250-297, key derivation at 330-350,
      image delta at 360-400, delta blocks at 401-430. Comments below cite the matching step.
    XexModule::ReadImage (469) / ReadImageBasicCompressed (564): the base image (xexcommon.unpack_basic).
    aes_decrypt_buffer (line 39) / xe_xex2_retail_key (line 25): AES helpers (xexcommon.py).
  src/xenia/cpu/lzx.cc
    lzxdelta_apply_patch (line 148): the record walker (copy, fill, LZX delta record).
    lzx_decompress (line 96): window pre-loaded with the reference bytes (lzx.py).
  src/xenia/kernel/util/xex2_info.h
    xex2_delta_patch (line 439), xex2_opt_delta_patch_descriptor (447, opt header 0x5FF).

Output: the target loaded image (security info image_size bytes) and the target header
(size_of_target_headers bytes). Check the result with xexverify.py; the page-descriptor chain in
the target header is only correct if the patch port is.
"""
import hashlib
import struct
import sys

from lzx import lzx_decompress
from xexcommon import (COMP_DELTA, ENC_NONE, ENC_NORMAL, OPT_DELTA_PATCH_DESCRIPTOR, RETAIL_KEY, Xex2,
                       aes_cbc_decrypt_zero_iv, aes_ecb_decrypt, be32, unpack_basic)

MODULE_PATCH = 0x10
PAGE = 0x10000


class PatchError(Exception):
    pass


def lzxdelta_apply_patch(recs, dest, window_size):
    """lzx.cc lzxdelta_apply_patch. recs: the records (patch_len bytes); dest: bytearray, written in place.

    Record layout (xex2_delta_patch): old_addr be32, new_addr be32, uncompressed_len be16,
    compressed_len be16, patch_data. Advance is 12 + compressed_len for an LZX record (the
    struct is 16 bytes and cur_patch += compressed_len - 4), and 12 for fill (0) and copy (1)."""
    pos = 0
    n = len(recs)
    while pos < n:
        if pos + 12 > n:
            raise PatchError('truncated delta record at %d' % pos)
        old, new, ulen, clen = struct.unpack_from('>IIHH', recs, pos)
        if clen == 0 and ulen == 0 and new == 0 and old == 0:
            break  # terminator record
        if new + ulen > len(dest):
            raise PatchError('delta writes past the image: new 0x%X len 0x%X' % (new, ulen))
        if clen == 0:  # fill with zero
            dest[new:new + ulen] = bytes(ulen)
            pos += 12
        elif clen == 1:  # copy old -> new (memcpy; source snapshot taken first)
            if old + ulen > len(dest):
                raise PatchError('delta copy source past the image')
            dest[new:new + ulen] = bytes(dest[old:old + ulen])
            pos += 12
        else:  # LZX delta record, reference data = the old bytes at old_addr
            if old + ulen > len(dest):
                raise PatchError('delta reference past the image')
            ref = bytes(dest[old:old + ulen])
            out = lzx_decompress(recs[pos + 12:pos + 12 + clen], ulen, window_size, ref)
            dest[new:new + ulen] = out
            pos += 12 + clen


def apply_patch(base_xex, patch_xexp):
    """Returns (target_header bytes, target_image bytes, info dict)."""
    base = Xex2(base_xex)
    base_sec = base.security()
    base_image, _ = unpack_basic(base_xex)
    base_session = base.session_key()

    # --- patch file: header, descriptor, file format ---
    patch = Xex2(patch_xexp)
    if not (patch.module_flags & MODULE_PATCH):
        raise PatchError('input is not a patch (module flags 0x%X)' % patch.module_flags)
    pd = patch.opt(OPT_DELTA_PATCH_DESCRIPTOR)
    if pd is None:
        raise PatchError('no delta patch descriptor (opt 0x5FF)')
    ph = patch.header
    pff = patch.file_format()
    window = pff['window_size']
    desc = {
        'size': be32(ph, pd),
        'target_version': be32(ph, pd + 4),
        'source_version': be32(ph, pd + 8),
        'digest_source': bytes(ph[pd + 0xC:pd + 0x20]),
        'image_key_source': bytes(ph[pd + 0x20:pd + 0x30]),
        'size_of_target_headers': be32(ph, pd + 0x30),
        'dh_src_off': be32(ph, pd + 0x34),
        'dh_src_size': be32(ph, pd + 0x38),
        'dh_tgt_off': be32(ph, pd + 0x3C),
        'di_src_off': be32(ph, pd + 0x40),
        'di_src_size': be32(ph, pd + 0x44),
        'di_tgt_off': be32(ph, pd + 0x48),
        'info_clen': struct.unpack_from('>H', ph, pd + 0x56)[0],
    }
    info_off = pd + 0x4C  # xex2_delta_patch info, the header-delta record

    # ApplyPatch: the base signature hash is only checked (warning in Xenia)
    sig_ok = hashlib.sha1(base_sec['rsa_signature']).digest() == desc['digest_source']

    # --- step 1: header delta (ApplyPatch "Patch base XEX header") ---
    size = base.header_size
    if desc['dh_src_off'] > size:
        raise PatchError('header patch source outside base header')
    if desc['dh_src_size'] > size - desc['dh_src_off']:
        raise PatchError('header patch source too large')
    if desc['dh_tgt_off'] > desc['size_of_target_headers']:
        raise PatchError('header patch target outside header')
    if desc['dh_src_size'] > desc['size_of_target_headers'] - desc['dh_tgt_off']:
        raise PatchError('header patch source larger than target area')
    original_image_size = base_sec['image_size']
    target_hdr_size = desc['size_of_target_headers']
    if not target_hdr_size:
        target_hdr_size = desc['dh_tgt_off'] + desc['dh_src_size']
    H = bytearray(base.header)
    if target_hdr_size > len(H):
        H += bytes(target_hdr_size - len(H))
    if desc['dh_src_off']:
        src = bytes(H[desc['dh_src_off']:desc['dh_src_off'] + desc['dh_src_size']])
        H[desc['dh_tgt_off']:desc['dh_tgt_off'] + desc['dh_src_size']] = src
    if target_hdr_size < len(H):
        H[target_hdr_size:] = bytes(len(H) - target_hdr_size)
    rec_len = desc['info_clen'] + 0xC  # headerpatch_size
    lzxdelta_apply_patch(ph[info_off:info_off + rec_len], H, window)
    H = H[:target_hdr_size]

    # ReadSecurityInfo on the patched header
    t_sec = Xex2(bytes(H)).security()
    new_image_size = t_sec['image_size']

    # --- step 2: session keys (ApplyPatch "Header patch updated the base XEX key") ---
    module_session = aes_ecb_decrypt(RETAIL_KEY, t_sec['aes_key'])
    patch_aes = patch.security()['aes_key']
    patch_session = aes_ecb_decrypt(module_session, patch_aes)
    test_key = aes_ecb_decrypt(module_session, desc['image_key_source'])
    if test_key != base_session:
        raise PatchError('patch image key does not match the original XEX key')

    # --- step 3: image buffer (base memory, zero beyond the basic-compression data) ---
    img = bytearray(base_image)
    need = max(new_image_size, original_image_size, len(img))
    img += bytes(need - len(img))
    # image delta: copy source -> target, then clear what the target no longer covers
    if desc['di_src_off']:
        src = bytes(img[desc['di_src_off']:desc['di_src_off'] + desc['di_src_size']])
        img[desc['di_tgt_off']:desc['di_tgt_off'] + desc['di_src_size']] = src
    image_target_size = desc['di_tgt_off'] + desc['di_src_size']
    if image_target_size < original_image_size:
        img[image_target_size:original_image_size] = bytes(original_image_size - image_target_size)

    # --- step 4: decrypt the patch data and walk the delta blocks ---
    body = patch_xexp[patch.header_size:]
    if pff['encryption'] == ENC_NORMAL:
        body = aes_cbc_decrypt_zero_iv(patch_session, body[:len(body) // 16 * 16])
    elif pff['encryption'] != ENC_NONE:
        raise PatchError('unsupported patch encryption %d' % pff['encryption'])
    cur_size, cur_hash = pff['first_block']
    p = 0
    nblocks = 0
    while cur_size:
        region = body[p:p + cur_size]
        if len(region) != cur_size:
            raise PatchError('delta block runs past the patch data')
        if hashlib.sha1(region).digest() != cur_hash:
            raise PatchError('delta block %d hash mismatch' % nblocks)
        next_size = be32(body, p)
        next_hash = bytes(body[p + 4:p + 24])
        data_size = cur_size - 20 - 4
        lzxdelta_apply_patch(body[p + 24:p + 24 + data_size], img, window)
        p += cur_size
        cur_size, cur_hash = next_size, next_hash
        nblocks += 1

    info = {
        'base_version': '0x%08X' % desc['source_version'],
        'target_version': '0x%08X' % desc['target_version'],
        'base_image_size': original_image_size,
        'target_image_size': new_image_size,
        'target_header_size': target_hdr_size,
        'window': window,
        'delta_blocks': nblocks,
        'signature_digest_match': sig_ok,
        'image_key_check': 'ok',
    }
    return bytes(H), bytes(img[:new_image_size]), info


def main(argv):
    if len(argv) not in (3, 4):
        print(__doc__)
        return 2
    base_path, patch_path, out_img = argv[:3]
    out_hdr = argv[3] if len(argv) == 4 else None
    hdr, image, info = apply_patch(open(base_path, 'rb').read(), open(patch_path, 'rb').read())
    open(out_img, 'wb').write(image)
    if out_hdr:
        open(out_hdr, 'wb').write(hdr)
    for k, v in info.items():
        print('%s: %s' % (k, v))
    print('wrote %s (%d bytes)%s' % (out_img, len(image),
                                    ', %s (%d bytes)' % (out_hdr, len(hdr)) if out_hdr else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
