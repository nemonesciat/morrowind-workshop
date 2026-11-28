"""A DDS texture made smaller for the 3D view by leaving out its largest pictures.

A DDS file holds its picture at full size and then at each half size (its mipmaps). For the view, a texture larger
than it needs is sent starting from the first mipmap that fits, with the header put right: the same bytes, nothing
recompressed. A texture pack's 1024 and 2048 pixel textures were 294 MB for one far view of the Ascadian Isles
(2026-11-28), most of the minutes things stood pale waiting for them.

Anything this doesn't read plainly (no mipmaps, cube maps, the DX10 header, an odd format) is sent as it is."""
import struct

_BLOCK = {b'DXT1': 8, b'DXT2': 16, b'DXT3': 16, b'DXT4': 16, b'DXT5': 16, b'ATI1': 8, b'BC4U': 8, b'ATI2': 16, b'BC5U': 16}


def _level_size(w, h, fourcc, bits):
    if fourcc:
        return max(1, (w + 3) // 4) * max(1, (h + 3) // 4) * _BLOCK[fourcc]
    return w * h * bits // 8


def shrink(data, most):
    """`data` (a whole .dds file) with its pictures larger than `most` pixels left out; `data` itself when it can't."""
    try:
        if len(data) < 128 or data[:4] != b'DDS ' or most < 4:
            return data
        h, w, _linear, _depth, mips = struct.unpack_from('<5I', data, 12)
        caps2 = struct.unpack_from('<I', data, 112)[0]
        pf_flags, fourcc, bits = struct.unpack_from('<I4sI', data, 80)
        if caps2 & 0x200 or caps2 & 0x200000:             # (cube maps and volume textures: as they are)
            return data
        if pf_flags & 0x4:                                # (compressed: one of the block formats we know)
            if fourcc not in _BLOCK:
                return data
        elif bits not in (8, 16, 24, 32):
            return data
        else:
            fourcc = None
        if mips < 2 or max(w, h) <= most:
            return data
        skip, off = 0, 128
        while max(w, h) > most and skip < mips - 1:
            off += _level_size(w, h, fourcc, bits)
            w, h, skip = max(1, w // 2), max(1, h // 2), skip + 1
        if skip == 0 or off >= len(data):
            return data
        head = bytearray(data[:128])
        first = _level_size(w, h, fourcc, bits)
        struct.pack_into('<3I', head, 12, h, w, first if fourcc else w * bits // 8)
        struct.pack_into('<I', head, 28, mips - skip)
        return bytes(head) + data[off:]
    except (struct.error, KeyError, ZeroDivisionError):
        return data
