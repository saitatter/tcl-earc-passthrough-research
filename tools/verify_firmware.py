#!/usr/bin/env python3
"""Check an OTA signature against the certificate observed in the V643 archive."""
import argparse
import sys
import zipfile

import tcl_common as c


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", help="OTA ZIP")
    path = parser.parse_args().zip
    c.info(f"Archive SHA-256 {c.sha256_file(path)}")
    sig = c.verify_ota_whole_file_signature(path)
    if not sig["signed"] or not sig["ok"]:
        c.fail("Missing, malformed or invalid OTA signature")
        return 1
    c.info(f"Certificate {sig['cert_subject']} ({sig['cert_fp']})")
    if not sig["cert_matches_tcl"]:
        c.fail("Signer differs from the V643 reference")
        return 1
    c.ok("Signature matches the V643 reference. Its origin was not independently verified.")
    for key, value in c.ota_metadata(path).items():
        if key.startswith("post-"):
            c.info(f"{key} = {value}")
    name = c.zip_find(path, "boot.img")
    if name:
        image = c.zip_read(path, name)
        c.info(f"{name} ({len(image)} bytes) SHA-256 {c.sha256_bytes(image)}")
        if not image.startswith(b"ANDROID!"):
            c.warn("Missing Android boot header")
    else:
        c.warn("No direct boot.img entry")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, zipfile.BadZipFile) as error:
        c.die(str(error))
