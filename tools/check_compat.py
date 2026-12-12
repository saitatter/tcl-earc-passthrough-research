#!/usr/bin/env python3
"""Compare OTA build fields with a TV over ADB. Matching fields cannot establish image compatibility."""
import argparse
import sys

import tcl_common as c


def compare(props, meta):
    tv = c.parse_fingerprint(props.get("ro.build.fingerprint", ""))
    ota = c.parse_fingerprint(meta.get("post-build", ""))
    fields = [
        ("Software version", props.get("ro.software.version_id"), meta.get("post-software-version-id")),
        ("Build ID", tv.get("buildid"), ota.get("buildid")),
        ("Incremental", props.get("ro.build.version.incremental"), meta.get("post-build-incremental")),
    ]
    matched = True
    for name, actual, expected in fields:
        same = bool(actual) and actual == expected
        (c.ok if same else c.fail)(f"{name} (TV {actual}, OTA {expected})")
        matched &= same

    for name, actual, expected in [
        ("Product / region", tv.get("product"), ota.get("product")),
        ("SDK", props.get("ro.build.version.sdk"), meta.get("post-sdk-level")),
        ("Security patch", props.get("ro.build.version.security_patch"), meta.get("post-security-patch-level")),
    ]:
        (c.info if actual and actual == expected else c.warn)(f"{name} (TV {actual}, OTA {expected})")
    for key in ("ro.boot.slot_suffix", "ro.product.cpu.abi", "ro.product.cpu.abilist64",
                "ro.boot.hardware", "ro.boot.vbmeta.device_state", "ro.boot.verifiedbootstate",
                "ro.boot.veritymode"):
        c.info(f"{key} = {props.get(key, 'unknown')}")
    c.info("Only the three build fields determine the exit status. Check region and hardware separately.")
    return matched


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", help="OTA ZIP")
    parser.add_argument("-s", "--serial", help="ADB serial")
    args = parser.parse_args()
    props = c.adb_getprop_all(c.resolve_serial(args.serial))
    return 0 if compare(props, c.ota_metadata(args.zip)) else 1


if __name__ == "__main__":
    sys.exit(main())
