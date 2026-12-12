#!/usr/bin/env python3
"""Prepare a boot image with Magisk over ADB. Does not flash the device."""
import re
import argparse
import os
import shutil
import sys
import tempfile
import zipfile

import tcl_common as c

_ASSETS = {"assets/boot_patch.sh": "boot_patch.sh",
           "assets/util_functions.sh": "util_functions.sh"}


def lib_staging(apk: str, arch: str) -> dict:
    with zipfile.ZipFile(apk) as archive:
        names = archive.namelist()
    mapping = {
        f"lib/{arch}/libmagiskboot.so": "magiskboot",
        f"lib/{arch}/libmagiskinit.so": "magiskinit",
        f"lib/{arch}/libinit-ld.so": "init-ld",
    }
    for cand in (f"lib/{arch}/libmagisk.so",
                 f"lib/{arch}/libmagisk64.so", f"lib/{arch}/libmagisk32.so"):
        if cand in names:
            mapping[cand] = "magisk"
            break
    else:
        c.die(f"Missing Magisk binary for {arch}")
    return mapping


def verify_magisk_apk(apk: str) -> None:
    """Check the APK contents and require exactly one pinned signer."""
    jar = os.environ.get("APKSIGNER_JAR")
    command = ["java", "-jar", jar] if jar else [c.find_tool("apksigner", "APKSIGNER", [])]
    result = c.run(command + ["verify", "--print-certs", apk])
    if result.returncode:
        c.die("APK signature verification failed. " + result.stderr.decode(errors="replace"))
    digests = re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]+)\r?$",
                         result.stdout.decode(errors="replace"), re.MULTILINE)
    if [d.upper() for d in digests] != [c.MAGISK_CERT_SHA256.replace(":", "")]:
        c.die("Unexpected or missing Magisk signer.")
    c.ok(f"Verified Magisk APK, SHA-256 {c.sha256_file(apk)}")


def _elf_arch_on_device(serial: str, path: str) -> str:
    _, cls_out = c.adb_shell(serial, f"od -An -tx1 -j4 -N1 {path}")
    _, m_out = c.adb_shell(serial, f"od -An -tx1 -j18 -N2 {path}")
    cls = cls_out.split()
    m = m_out.split()
    cls_s = {"01": "32-bit", "02": "64-bit"}.get(cls[0] if cls else "", "?")
    mnum = (m[1] + m[0]).lower() if len(m) >= 2 else ""
    mach_s = {"0028": "ARM", "00b7": "AArch64"}.get(mnum, mnum or "?")
    return f"{cls_s} {mach_s}"


def _boot_init_arch(serial: str, remote: str, work_dir: str, image_name: str) -> str:
    rc, _ = c.adb_shell(
        serial,
        f"cd {remote} && mkdir {work_dir} && cd {work_dir} && "
        f"../magiskboot unpack ../{image_name} >/dev/null 2>&1 && "
        f"../magiskboot cpio ramdisk.cpio 'extract init init' >/dev/null 2>&1",
    )
    if rc != 0:
        return "?"
    return _elf_arch_on_device(serial, f"{remote}/{work_dir}/init")


def obtain_stock_boot(source: str, work: str) -> str:
    local = os.path.join(work, "stock_boot.img")
    if c.is_boot_image(source):
        shutil.copyfile(source, local)
        c.info(f"Using stock image {source}")
    else:
        name = c.zip_find(source, "boot.img")
        if not name:
            c.die("No boot.img found. Extract payload.bin separately if present.")
        c.zip_extract(source, name, local)
        c.info(f"Extracted {name} from {source}")
    if not c.is_boot_image(local):
        c.die("Invalid Android boot image")
    return local


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", help="OTA ZIP or stock boot.img")
    ap.add_argument("--magisk", required=True, help="Magisk APK")
    ap.add_argument("-s", "--serial", help="adb serial")
    ap.add_argument("-o", "--output", help="Patched boot image path")
    ap.add_argument("--keep-temp", action="store_true", help="Keep remote working directory")
    args = ap.parse_args()

    out_path = args.output or os.path.join(os.getcwd(), "boot_magisk.img")
    output_dir = os.path.dirname(os.path.abspath(out_path))
    for source in (args.source, args.magisk):
        if os.path.exists(out_path) and os.path.samefile(source, out_path):
            c.die("Output would overwrite an input file.")
    with tempfile.TemporaryDirectory(prefix="tclapk_") as folder:
        apk = os.path.join(folder, "Magisk.apk")
        shutil.copyfile(args.magisk, apk)
        verify_magisk_apk(apk)
        return prepare(args, apk, out_path, output_dir)


def prepare(args, apk, out_path, output_dir):
    serial = c.resolve_serial(args.serial)
    abi = c.adb_getprop_all(serial).get("ro.product.cpu.abi", "")
    if abi not in c.MAGISK_ABIS:
        c.die(f"Unsupported Android userspace ABI {abi or '?'}")
    c.section("Architecture")
    c.info(f"Android userspace {abi} uses lib/{abi}/")
    work = tempfile.mkdtemp(prefix="tclpatch_")
    remote = "/data/local/tmp/" + os.path.basename(work)
    remote_created = False
    try:
        c.section("Preparation")
        stock_local = obtain_stock_boot(args.source, work)
        stock = c.parse_boot(stock_local)
        c.info(f"Stock image {stock['size']} bytes, kernel {stock['kern']}, ramdisk {stock['rd']}")

        staging = lib_staging(apk, abi)
        staging.update(_ASSETS)
        for apk_name, local_name in staging.items():
            try:
                c.zip_extract(apk, apk_name, os.path.join(work, local_name))
            except KeyError:
                if local_name == "init-ld":
                    continue
                c.die(f"Missing APK entry {apk_name}")

        c.section(f"Preparing image on {serial}")
        rc, output = c.adb_shell(serial, f"mkdir {remote}")
        if rc != 0:
            c.die(f"Cannot create remote directory. {output.strip()}")
        remote_created = True
        push_list = ["magiskboot", "magiskinit", "magisk", "boot_patch.sh", "util_functions.sh"]
        if os.path.isfile(os.path.join(work, "init-ld")):
            push_list.append("init-ld")
        push_list.append(None)
        for name in push_list:
            if name is None:
                if not c.adb_push(serial, stock_local, f"{remote}/boot.img"):
                    c.die("Cannot upload boot.img")
                continue
            if not c.adb_push(serial, os.path.join(work, name), f"{remote}/{name}"):
                c.die(f"Cannot upload {name}")
        c.info("Files uploaded")

        rc, out = c.adb_shell(
            serial,
            f"cd {remote} && chmod 755 magiskboot magiskinit magisk boot_patch.sh "
            f"util_functions.sh && sh boot_patch.sh boot.img",
        )
        print(out.rstrip())
        if rc != 0:
            c.die("boot_patch.sh failed. See output above.")

        stock_init_arch = _boot_init_arch(serial, remote, "stock", "boot.img")
        patched_init_arch = _boot_init_arch(serial, remote, "patched", "new-boot.img")

        with tempfile.TemporaryDirectory(prefix=".tclboot_", dir=output_dir) as staging_dir:
            patched_local = os.path.join(staging_dir, "new-boot.img")
            if not c.adb_pull(serial, f"{remote}/new-boot.img", patched_local):
                c.die("Cannot retrieve new-boot.img")

            c.section("Output validation")
            patched = c.parse_boot(patched_local)
            gate_ok = stock["hv"] == patched["hv"]
            if not gate_ok:
                c.fail("Boot header version changed")
            if stock["size"] == patched["size"]:
                c.ok(f"Size matches ({patched['size']})")
            else:
                c.fail(f"Size mismatch ({stock['size']} vs {patched['size']})")
                gate_ok = False
            if c.sha256_bytes(stock["kernel"]) == c.sha256_bytes(patched["kernel"]):
                c.ok("Kernel matches stock")
            else:
                c.fail("Kernel changed")
                gate_ok = False
            if not patched["ramdisk"]:
                c.fail("Empty patched ramdisk")
                gate_ok = False
            elif c.sha256_bytes(stock["ramdisk"]) != c.sha256_bytes(patched["ramdisk"]):
                c.ok(f"Ramdisk changed ({stock['rd']} -> {patched['rd']})")
            else:
                c.fail("Ramdisk unchanged")
                gate_ok = False
            markers = sum(patched["raw"].lower().count(m) for m in (b"magisk", b"magiskinit"))
            (c.ok if markers else c.warn)(f"Magisk markers found {markers}")
            if stock_init_arch == patched_init_arch and "?" not in stock_init_arch:
                c.ok(f"Matching init architecture ({patched_init_arch})")
            else:
                c.fail(f"Cannot confirm matching init architectures ({stock_init_arch}, {patched_init_arch})")
                gate_ok = False

            c.section("Result")
            c.info(f"SHA-256 (patched): {c.sha256_file(patched_local)}")
            if gate_ok:
                os.replace(patched_local, out_path)
                c.ok(f"Saved verified output to {out_path}")
                return 0
            c.fail("Rejected. Do not flash.")
            return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
        if remote_created and not args.keep_temp:
            rc, _ = c.adb_shell(serial, f"rm -rf {remote}")
            if rc != 0:
                c.warn(f"Could not remove remote directory {remote}")


if __name__ == "__main__":
    sys.exit(main())
