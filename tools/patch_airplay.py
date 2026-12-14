#!/usr/bin/env python3
"""Patch XGIMI's AirPlay receiver (com.xgimi.wirelessscreen) so recent iOS/macOS (27+) clients do pair-verify.

Usage: patch_airplay.py ORIG_libapscore.so ORIG_wirelessscreen.apk OUT_DIR

Both inputs are pulled from your own projector (deploy.sh does that). Nothing from the
vendor is shipped in this repository; this script only rewrites two strings:

  libapscore.so      "0x527FFFF7,0x1E" -> "0x5A7FFFF7,0x1E"   (features bit 27 on)
  wirelessscreen.apk classes2.dex, XgimiMDNS mDNS TXT "features":
                     "0x527FFFF7,0x1E" -> "0x5A7FFFE7,0x1E"   (bit 27 on; bit 4 dropped so the
                     dex string table stays sorted and unique), then fixes the dex checksum,
                     the dex SHA-1 signature and the zip CRCs.
"""
import hashlib
import struct
import sys
import zlib
from pathlib import Path

# Firmware 1.6.52 (G0078). Other firmware may work, but the script refuses unknown inputs
# unless --force is given, so a mismatching file is never patched blindly.
KNOWN = {
    "libapscore.so": "e42c118ed34111a697ca2d3b6304b4831f60c15e65e4418fde420b0b36e6e517",
    "wirelessscreen.apk": "3da9c65e8890eebb432c4aa675aba4ebd5606ef4565f7da9c3afbf5fb814e7b7",
}
OLD = b"0x527FFFF7,0x1E"


def sha256(b):
    return hashlib.sha256(b).hexdigest()


def patch_lib(data):
    new = b"0x5A7FFFF7,0x1E"
    if data.count(OLD) != 1:
        raise SystemExit("libapscore.so: features string not found exactly once")
    return data.replace(OLD, new)


def patch_apk(apk):
    apk = bytearray(apk)
    # Find classes2.dex via the central directory; it must be stored (uncompressed).
    eocd = apk.rfind(b"PK\x05\x06")
    count = struct.unpack_from("<H", apk, eocd + 10)[0]
    cd = struct.unpack_from("<I", apk, eocd + 16)[0]
    for _ in range(count):
        assert apk[cd:cd + 4] == b"PK\x01\x02"
        method = struct.unpack_from("<H", apk, cd + 10)[0]
        csize, usize = struct.unpack_from("<II", apk, cd + 20)
        nlen, xlen, clen = struct.unpack_from("<HHH", apk, cd + 28)
        lh = struct.unpack_from("<I", apk, cd + 42)[0]
        name = bytes(apk[cd + 46:cd + 46 + nlen])
        if name == b"classes2.dex":
            break
        cd += 46 + nlen + xlen + clen
    else:
        raise SystemExit("wirelessscreen.apk: classes2.dex not found")
    if method != 0 or csize != usize:
        raise SystemExit("wirelessscreen.apk: classes2.dex is compressed, unsupported")
    lnlen, lxlen = struct.unpack_from("<HH", apk, lh + 26)
    start = lh + 30 + lnlen + lxlen
    dex = bytearray(apk[start:start + usize])

    new = b"0x5A7FFFE7,0x1E"
    if dex.count(OLD) != 1 or dex.count(new) != 0:
        raise SystemExit("classes2.dex: features string not found exactly once")
    # Same length, and it must sort between its neighbours in the string table.
    if not (b"0x4" < new < b"0x5A7FFFF7,0x1E"):
        raise SystemExit("classes2.dex: replacement would break string order")
    i = dex.find(OLD)
    dex[i:i + len(OLD)] = new
    dex[12:32] = hashlib.sha1(dex[32:]).digest()
    dex[8:12] = struct.pack("<I", zlib.adler32(bytes(dex[12:])))

    crc = zlib.crc32(bytes(dex)) & 0xFFFFFFFF
    apk[start:start + usize] = dex
    struct.pack_into("<I", apk, lh + 14, crc)
    struct.pack_into("<I", apk, cd + 16, crc)
    return bytes(apk)


def main():
    args = [a for a in sys.argv[1:] if a != "--force"]
    force = "--force" in sys.argv
    if len(args) != 3:
        raise SystemExit(__doc__)
    lib, apk, out = Path(args[0]), Path(args[1]), Path(args[2])
    out.mkdir(parents=True, exist_ok=True)
    for path, key, fn in ((lib, "libapscore.so", patch_lib), (apk, "wirelessscreen.apk", patch_apk)):
        data = path.read_bytes()
        h = sha256(data)
        if h != KNOWN[key] and not force:
            raise SystemExit(f"{path}: sha256 {h} is not the tested firmware; re-run with --force to try anyway")
        patched = fn(data)
        (out / key).write_bytes(patched)
        (out / (key + ".orig.sha256")).write_text(h + "\n")
        print(f"{key}: {h[:12]}… -> {sha256(patched)[:12]}…")


if __name__ == "__main__":
    main()
