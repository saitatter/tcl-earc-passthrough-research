#!/usr/bin/env python3
"""Verify a Magisk-patched Android boot image against its stock base (offline, read-only).
Checks the bounds of boot v3/v4 sections, compares kernels and requires a
changed, nonempty patched ramdisk. Plaintext Magisk markers are informational.

Usage: verify_magisk_boot.py <stock_boot.img> <patched_boot.img>
"""
import hashlib, struct, sys

PAGE = 4096
BOOT_V4_SIGNATURE_SIZE_OFFSET = 1580


def aligned_size(size):
    return ((size + PAGE - 1) // PAGE) * PAGE

def parse(path):
    with open(path, "rb") as image:
        d = image.read()
    if d[:8] != b"ANDROID!":
        raise SystemExit(f"{path}: not an Android boot image")
    if len(d) < PAGE:
        raise SystemExit(f"{path}: truncated boot header page")
    kern = struct.unpack_from("<I", d, 8)[0]
    rd   = struct.unpack_from("<I", d, 12)[0]
    hv   = struct.unpack_from("<I", d, 40)[0]
    if hv not in (3, 4):
        # v0-2 have different layout; this tool targets the v3/v4 used by this device
        raise SystemExit(f"{path}: header version {hv} not supported by this verifier")
    if not kern:
        raise SystemExit(f"{path}: empty kernel")
    koff = PAGE
    kernel_end = koff + kern
    if kernel_end > len(d):
        raise SystemExit(f"{path}: truncated kernel (header declares {kern} bytes)")

    roff = koff + aligned_size(kern)
    ramdisk_end = roff + rd
    if rd and ramdisk_end > len(d):
        raise SystemExit(f"{path}: truncated ramdisk (header declares {rd} bytes)")

    if hv == 4:
        signature_size = struct.unpack_from("<I", d, BOOT_V4_SIGNATURE_SIZE_OFFSET)[0]
        signature_offset = roff + aligned_size(rd)
        if signature_size and signature_offset + signature_size > len(d):
            raise SystemExit(f"{path}: truncated boot signature (header declares {signature_size} bytes)")

    kernel = d[koff:kernel_end]
    ramdisk = d[roff:ramdisk_end]
    return dict(size=len(d), hv=hv, kern=kern, rd=rd, kernel=kernel, ramdisk=ramdisk, raw=d)

def sha(b): return hashlib.sha256(b).hexdigest()

def main():
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    s = parse(sys.argv[1]); p = parse(sys.argv[2])
    ok = (s["size"], s["hv"]) == (p["size"], p["hv"])
    if not ok:
        print("[FAIL] Image size or header version changed.")
    print(f"stock   : size={s['size']} hv={s['hv']} kernel={s['kern']} ramdisk={s['rd']}")
    print(f"patched : size={p['size']} hv={p['hv']} kernel={p['kern']} ramdisk={p['rd']}")

    if sha(s["kernel"]) == sha(p["kernel"]):
        print(f"[PASS] kernel byte-identical ({sha(p['kernel'])[:16]}...) — same firmware kernel")
    else:
        print(f"[FAIL] kernel DIFFERS — stock {sha(s['kernel'])[:16]}... vs patched {sha(p['kernel'])[:16]}...")
        print("       A patched image must keep the stock kernel. Do NOT flash this.")
        ok = False

    if not p["ramdisk"]:
        print("[FAIL] patched ramdisk is empty. Do NOT flash this.")
        ok = False
    elif sha(s["ramdisk"]) != sha(p["ramdisk"]):
        print(f"[PASS] ramdisk changed (stock {s['rd']}B -> patched {p['rd']}B)")
    else:
        print("[FAIL] ramdisk identical — Magisk did not patch the ramdisk. Do NOT flash this.")
        ok = False

    markers = sum(p["raw"].lower().count(m) for m in (b"magisk", b"magiskinit"))
    if markers:
        print(f"[PASS] Magisk markers present (count={markers})")
    else:
        print("[WARN] no plaintext 'magisk' marker (ramdisk may be compressed). "
              "Not conclusive; rely on the kernel-identical + ramdisk-changed checks.")

    print("\nRESULT:", "OK to proceed to the flash gate." if ok else "REJECTED — do not flash.")
    sys.exit(0 if ok else 1)

if __name__ == "__main__":
    main()
