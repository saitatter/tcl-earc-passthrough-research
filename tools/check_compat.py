#!/usr/bin/env python3
"""Проверка СОВМЕСТИМОСТИ прошивки OTA (.zip) с текущим ТВ (live по adb).

Снимает getprop с ТВ и сверяет с метаданными пакета:
  - версия ПО и build id/incremental — ЖЁСТКО (несовпадение = fail: boot патчим
    строго под установленную прошивку);
  - SDK/Android и дата патча — информативно;
  - регион продукта (US/GB/EU) — отдельное предупреждение;
  - активный слот -> в какой раздел (boot_a/boot_b) флешить;
  - состояние AVB/dm-verity -> что предстоит разблокировать;
  - архитектура -> патч Magisk должен соответствовать ABI userspace.

Exit 0 — если поля версии и сборки совпадают. Совместимость образа этим не подтверждается.

Usage: check_compat.py <ota.zip> [-s <serial>]

"""
import argparse
import sys

import tcl_common as c


def cmp_line(label: str, tv_val: str, pkg_val: str, hard: bool) -> bool:
    match = tv_val == pkg_val and tv_val not in ("", "—")
    tag = c.ok if match else (c.fail if hard else c.warn)
    verdict = "совпадает" if match else ("НЕ совпадает" if hard else "отличается")
    tag(f"{label}: ТВ[{tv_val}] vs пакет[{pkg_val}] — {verdict}")
    return match


def main() -> int:
    ap = argparse.ArgumentParser(description="Совместимость OTA с текущим ТВ")
    ap.add_argument("zip", help="OTA .zip")
    ap.add_argument("-s", "--serial", help="adb serial")
    args = ap.parse_args()

    serial = c.resolve_serial(args.serial)
    c.section(f"ТВ: {serial}")
    props = c.adb_getprop_all(serial)
    if not props:
        c.die("не удалось снять getprop с ТВ.")

    meta = c.ota_metadata(args.zip)
    pkg_fp = c.parse_fingerprint(meta.get("post-build", ""))
    tv_fp = c.parse_fingerprint(props.get("ro.build.fingerprint", ""))

    compatible = True

    # ── Версия / build (жёстко) ──
    c.section("Версия прошивки (жёсткая сверка)")
    if not cmp_line("версия ПО",
                    props.get("ro.software.version_id", "—"),
                    meta.get("post-software-version-id", "—"), hard=True):
        compatible = False
    if not cmp_line("build id",
                    tv_fp.get("buildid", "—"), pkg_fp.get("buildid", "—"), hard=True):
        compatible = False
    if not cmp_line("incremental",
                    props.get("ro.build.version.incremental", "—"),
                    meta.get("post-build-incremental", "—"), hard=True):
        compatible = False

    # ── Прочее (информативно) ──
    c.section("Прочее (информативно)")
    cmp_line("SDK",
             props.get("ro.build.version.sdk", "—"), meta.get("post-sdk-level", "—"), hard=False)
    cmp_line("security patch",
             props.get("ro.build.version.security_patch", "—"),
             meta.get("post-security-patch-level", "—"), hard=False)

    # ── Регион (WARN) ──
    c.section("Регион продукта")
    tv_prod = tv_fp.get("product", "—")
    pkg_prod = pkg_fp.get("product", "—")
    if tv_prod == pkg_prod and tv_prod not in ("", "—"):
        c.ok(f"регион совпадает: {tv_prod}")
    else:
        c.warn(f"регион отличается: ТВ[{tv_prod}] vs пакет[{pkg_prod}]. "
               "Совместимость boot и полного OTA для этого региона требует отдельной проверки.")

    # ── Слот / разделы ──
    c.section("Слот и прошивка")
    slot = props.get("ro.boot.slot_suffix", "")
    if slot in ("_a", "_b"):
        c.info(f"активный слот: {slot} -> Magisk-boot флешить в раздел boot{slot}")
    else:
        c.warn(f"слот не определён: '{slot}'")

    # ── Архитектура (критично для arch бинарников Magisk) ──
    c.section("Архитектура userspace (для патча Magisk)")
    abi = props.get("ro.product.cpu.abi", "—")
    abilist64 = props.get("ro.product.cpu.abilist64", "")
    hw = props.get("ro.boot.hardware", "—")
    c.info(f"ro.product.cpu.abi: {abi}  |  abilist64: '{abilist64}'  |  hw: {hw}")
    if abi in c.MAGISK_ABIS:
        c.info(f"бинарники Magisk для этого userspace: lib/{abi}/")
    else:
        c.warn(f"ABI Android userspace отсутствует или не поддерживается: {abi}")

    # ── AVB / verity ──
    c.section("Загрузчик / AVB / verity (что разблокировать)")
    ds = props.get("ro.boot.vbmeta.device_state", "—")
    vbs = props.get("ro.boot.verifiedbootstate", "—")
    vm = props.get("ro.boot.veritymode", "—")
    c.info(f"device_state: {ds}" + ("  -> предстоит unlock" if ds == "locked" else ""))
    c.info(f"verifiedbootstate: {vbs}")
    c.info(f"veritymode: {vm}" + ("  -> предстоит disable" if vm == "enforcing" else ""))

    c.section("ИТОГ")
    if compatible:
        c.ok("Поля версии и сборки совпадают.")
        return 0
    c.fail("НЕСОВМЕСТИМО: версия/build ТВ и пакета расходятся. Нужен пакет той же версии, что на ТВ.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
