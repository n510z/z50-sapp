"""KERNLOG.BIN v2 decoder shared by the PC reader and the Unicorn bench.

linux-r2: sector 0 header, ring = sectors 1..count-2, the last sector is the early-mark record of the
loader service (z50_service.decode_record)."""
import struct

KNONCE = struct.pack('<4I', 0x5a3c9e21, 0x0b7d4f66, 0xd2e81a93, 0x6c45b0f7)
MAGIC = 0x474f4c4b


def decode(sectors):
    """sectors: list of 512-byte blocks (index = position in KERNLOG.BIN).
    Returns (header_text, fields, console_text, boot_id) or (None, {}, '', 0) when untouched."""
    def trailer(s):
        if len(s) != 512 or s[496:] != KNONCE or struct.unpack_from('<I', s, 480)[0] != MAGIC:
            return None
        return struct.unpack_from('<4I', s, 480)
    head = sectors[0] if sectors else b''
    t0 = trailer(head)
    text0 = head[:480].split(b'\0')[0].decode('utf-8', 'replace')
    if not t0 or not text0.startswith('Z50 KERNLOG v2'):
        return None, {}, '', 0
    boot = t0[3]
    fields = dict(kv.split('=', 1) for kv in text0.split()[3:] if '=' in kv)
    ring = []
    for i, s in enumerate(sectors[1:-1], 1):
        t = trailer(s)
        if t and t[1] == i and t[3] == boot and t[2]:
            ring.append((t[2], i, s[:480]))
    if not ring:
        return text0, fields, '', boot
    newest = max(ring)[1]
    by_index = {i: data for _, i, data in ring}
    n = len(sectors) - 2
    order = [((newest + k) % n) + 1 for k in range(1, n + 1)]   # oldest .. newest
    text = b''.join(by_index[i] for i in order if i in by_index)
    return text0, fields, text.replace(b'\0', b'').decode('utf-8', 'replace'), boot
