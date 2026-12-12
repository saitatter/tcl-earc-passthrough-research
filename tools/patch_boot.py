#!/usr/bin/env python3
"""РУТИРОВАНИЕ образа: патч boot.img через Magisk прямо на ТВ (без рута).

Конвейер (повторяет ручной, проверенный 2026-11-26):
  1. Показывает хеш APK и отпечаток вложенного сертификата. Используй APK официального релиза Magisk.
  2. Определяет АРХИТЕКТУРУ userspace ТВ по getprop (как это делает сам Magisk) и
     берёт бинарники из нужного каталога APK. ВАЖНО: у этого ТВ 64-битное ядро, но
     32-битный userspace -> нужны armeabi-v7a, НЕ arm64 (иначе bootloop).
  3. Берёт стоковый boot.img (из OTA .zip или готового файла).
  4. Достаёт из APK бинарники нужной arch + boot_patch.sh/util_functions.sh, заливает
     их и boot.img на ТВ в /data/local/tmp, патчит boot_patch.sh НА САМОМ ТВ,
     забирает new-boot.img.
  5. Гейт: ядро байт-в-байт идентично стоку, ramdisk изменён, размер совпал.
  6. Чистит temp на ТВ (если не --keep-temp).

Exit 0 — только если гейт пройден (RESULT: OK). Патч файла рут не требует.

Usage:
  patch_boot.py <ota.zip | stock_boot.img> --magisk Magisk-vXX.apk [-s serial] [-o out.img]

"""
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
    """Карта {путь_в_APK -> локальное_имя} бинарников для boot_patch.sh под arch."""
    names = zipfile.ZipFile(apk).namelist()
    mapping = {
        f"lib/{arch}/libmagiskboot.so": "magiskboot",
        f"lib/{arch}/libmagiskinit.so": "magiskinit",
        f"lib/{arch}/libinit-ld.so": "init-ld",
    }
    # Основной бинарник magisk в разных версиях: libmagisk.so / libmagisk64.so / libmagisk32.so.
    for cand in (f"lib/{arch}/libmagisk.so",
                 f"lib/{arch}/libmagisk64.so", f"lib/{arch}/libmagisk32.so"):
        if cand in names:
            mapping[cand] = "magisk"
            break
    else:
        c.die(f"в APK нет libmagisk(.so/64/32) для arch {arch}.")
    return mapping


def report_magisk_apk(apk: str) -> None:
    c.section(f"Magisk APK: {apk}")
    c.info(f"SHA-256 (apk): {c.sha256_file(apk)}")
    # Версия.
    try:
        uf = c.zip_read(apk, "assets/util_functions.sh").decode(errors="replace")
        ver = next((l.split("'")[1] for l in uf.splitlines()
                    if l.startswith("MAGISK_VER=")), "—")
        c.info(f"версия Magisk: {ver}")
    except KeyError:
        c.warn("нет assets/util_functions.sh — это точно Magisk APK?")
    # Подпись.
    certfile = None
    with zipfile.ZipFile(apk) as z:
        for n in z.namelist():
            if n.upper().startswith("META-INF/") and n.upper().endswith((".RSA", ".EC")):
                certfile = n
                break
    if not certfile:
        c.warn("в APK нет сертификата в META-INF; подлинность APK по этому отчёту не установлена.")
        return
    cert_pem = c.pkcs7_cert_pem(c.zip_read(apk, certfile))
    if not cert_pem:
        c.warn("не удалось разобрать сертификат APK.")
        return
    subj = c.cert_subject(cert_pem)
    fp = c.cert_fingerprint_sha256(cert_pem)
    c.info(f"подписант: {subj}")
    c.info(f"отпечаток: {fp}")
    if fp.upper() == c.MAGISK_CERT_SHA256.upper():
        c.ok("отпечаток вложенного сертификата совпал с известным отпечатком Magisk.")
    else:
        c.warn("отпечаток НЕ совпал с официальным Magisk. Проверь источник APK! "
               f"Эталон: {c.MAGISK_CERT_SHA256}")


def _elf_arch_on_device(serial: str, path: str) -> str:
    """ELF-арх файла на устройстве: '32-bit ARM' / '64-bit AArch64' / '?'."""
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
    """Вернуть путь к стоковому boot.img в рабочей папке."""
    local = os.path.join(work, "stock_boot.img")
    if c.is_boot_image(source):
        shutil.copyfile(source, local)
        c.info(f"стоковый boot: взят готовый файл {source}")
    else:
        name = c.zip_find(source, "boot.img")
        if not name:
            c.die("в архиве нет boot.img (возможно payload.bin — нужен payload-dumper).")
        c.zip_extract(source, name, local)
        c.info(f"стоковый boot: извлечён '{name}' из {source}")
    if not c.is_boot_image(local):
        c.die("полученный boot.img не является Android boot-образом.")
    return local


def main() -> int:
    ap = argparse.ArgumentParser(description="Патч boot.img через Magisk на ТВ")
    ap.add_argument("source", help="OTA .zip или готовый stock_boot.img")
    ap.add_argument("--magisk", required=True, help="Magisk APK")
    ap.add_argument("-s", "--serial", help="adb serial")
    ap.add_argument("-o", "--output", help="куда сохранить патченный образ")
    ap.add_argument("--keep-temp", action="store_true", help="не чистить temp на ТВ")
    args = ap.parse_args()

    out_path = args.output or os.path.join(os.getcwd(), "boot_magisk.img")
    output_dir = os.path.dirname(os.path.abspath(out_path))
    serial = c.resolve_serial(args.serial)
    report_magisk_apk(args.magisk)
    abi = c.adb_getprop_all(serial).get("ro.product.cpu.abi", "")
    if abi not in c.MAGISK_ABIS:
        c.die(f"неподдерживаемый ABI Android userspace: {abi or '?'}")
    c.section("Архитектура")
    c.info(f"userspace ТВ: {abi} -> бинарники Magisk из lib/{abi}/")
    work = tempfile.mkdtemp(prefix="tclpatch_")
    remote = "/data/local/tmp/" + os.path.basename(work)
    remote_created = False
    try:
        c.section("Подготовка")
        stock_local = obtain_stock_boot(args.source, work)
        stock = c.parse_boot(stock_local)
        c.info(f"стоковый boot: {stock['size']} байт, kernel {stock['kern']}, ramdisk {stock['rd']}")

        # Распаковать нужные файлы из APK в work (с переименованием).
        staging = lib_staging(args.magisk, abi)
        staging.update(_ASSETS)
        for apk_name, local_name in staging.items():
            try:
                c.zip_extract(args.magisk, apk_name, os.path.join(work, local_name))
            except KeyError:
                if local_name == "init-ld":
                    continue  # в старых версиях может отсутствовать
                c.die(f"в APK нет {apk_name}")

        # ── Залить на ТВ ──
        c.section(f"Патч на ТВ ({serial})")
        rc, output = c.adb_shell(serial, f"mkdir {remote}")
        if rc != 0:
            c.die(f"не удалось создать рабочую папку на ТВ: {output.strip()}")
        remote_created = True
        push_list = ["magiskboot", "magiskinit", "magisk", "boot_patch.sh", "util_functions.sh"]
        if os.path.isfile(os.path.join(work, "init-ld")):
            push_list.append("init-ld")
        push_list.append(None)  # boot отдельно
        for name in push_list:
            if name is None:
                if not c.adb_push(serial, stock_local, f"{remote}/boot.img"):
                    c.die("не удалось залить boot.img на ТВ")
                continue
            if not c.adb_push(serial, os.path.join(work, name), f"{remote}/{name}"):
                c.die(f"не удалось залить {name} на ТВ")
        c.info("файлы залиты")

        # ── Запуск патча ──
        rc, out = c.adb_shell(
            serial,
            f"cd {remote} && chmod 755 magiskboot magiskinit magisk boot_patch.sh "
            f"util_functions.sh && sh boot_patch.sh boot.img",
        )
        print(out.rstrip())
        if rc != 0:
            c.die("boot_patch.sh завершился с ошибкой (см. вывод выше).")

        # Сравнить init из ramdisk фактического stock и нового boot.img.
        stock_init_arch = _boot_init_arch(serial, remote, "stock", "boot.img")
        patched_init_arch = _boot_init_arch(serial, remote, "patched", "new-boot.img")

        # Держим выход во временном каталоге рядом с конечным файлом
        # до конца проверки. os.replace публикует проверенный файл атомарно.
        with tempfile.TemporaryDirectory(prefix=".tclboot_", dir=output_dir) as staging_dir:
            patched_local = os.path.join(staging_dir, "new-boot.img")
            if not c.adb_pull(serial, f"{remote}/new-boot.img", patched_local):
                c.die("не удалось забрать new-boot.img с ТВ.")

            c.section("Гейт (verify_magisk_boot)")
            patched = c.parse_boot(patched_local)
            gate_ok = True
            if stock["size"] == patched["size"]:
                c.ok(f"размер совпадает ({patched['size']})")
            else:
                c.fail(f"размер отличается: {stock['size']} vs {patched['size']}")
                gate_ok = False
            if c.sha256_bytes(stock["kernel"]) == c.sha256_bytes(patched["kernel"]):
                c.ok("ядро байт-в-байт идентично стоку")
            else:
                c.fail("ядро ИЗМЕНЕНО — не та архитектура/прошивка. НЕ флешить.")
                gate_ok = False
            if not patched["ramdisk"]:
                c.fail("патченный ramdisk пуст. НЕ флешить.")
                gate_ok = False
            elif c.sha256_bytes(stock["ramdisk"]) != c.sha256_bytes(patched["ramdisk"]):
                c.ok(f"ramdisk изменён ({stock['rd']} -> {patched['rd']}) — Magisk внедрён")
            else:
                c.fail("ramdisk не изменился — Magisk не отработал. НЕ флешить.")
                gate_ok = False
            markers = sum(patched["raw"].lower().count(m) for m in (b"magisk", b"magiskinit"))
            (c.ok if markers else c.warn)(f"маркеры Magisk: {markers}")
            # Арх внедрённого init должна совпадать со стоковым (иначе bootloop).
            if stock_init_arch == patched_init_arch and "?" not in stock_init_arch:
                c.ok(f"архитектура init совпадает со стоком ({patched_init_arch})")
            else:
                c.fail(f"архитектура init НЕ совпадает: сток [{stock_init_arch}] vs патч "
                       f"[{patched_init_arch}] — был бы BOOTLOOP. НЕ флешить.")
                gate_ok = False

            c.section("ИТОГ")
            c.info(f"SHA-256 (patched): {c.sha256_file(patched_local)}")
            if gate_ok:
                os.replace(patched_local, out_path)
                c.ok(f"RESULT: OK — проверенный образ сохранён в {out_path}.")
                return 0
            c.fail("RESULT: REJECTED — не флешить.")
            return 1
    finally:
        shutil.rmtree(work, ignore_errors=True)
        if remote_created and not args.keep_temp:
            rc, _ = c.adb_shell(serial, f"rm -rf {remote}")
            if rc != 0:
                c.warn(f"не удалось удалить временную папку на ТВ: {remote}")


if __name__ == "__main__":
    sys.exit(main())
