#!/usr/bin/env python3
"""Проверка ОРИГИНАЛЬНОСТИ прошивки TCL OTA (.zip) — офлайн.

Что делает:
  1. Проверяет цельную подпись OTA (Android whole-file signature): восстанавливает
     SHA-1 из RSA-подписи открытым ключом из otacert и сверяет с реальным SHA-1
     подписанной области. Совпало -> файл подписан и не изменён ни на байт.
  2. Сверяет отпечаток сертификата с отпечатком изученного пакета V643.
  3. Печатает метаданные пакета (версия/build/патч/fingerprint) и SHA-256 boot.img.

Exit 0 — подпись валидна и отпечаток совпадает с изученным пакетом.
Проверка устанавливает целостность и совпадение ключа с этим пакетом.

Usage: verify_firmware.py <ota.zip>

"""
import sys

import tcl_common as c


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    zip_path = sys.argv[1]

    c.section(f"Прошивка: {zip_path}")
    c.info(f"SHA-256 (zip): {c.sha256_file(zip_path)}")

    # ── Метаданные ──
    meta = c.ota_metadata(zip_path)
    if not meta:
        c.warn("нет META-INF/com/android/metadata — это точно OTA-пакет?")
    fp = meta.get("post-build", "")
    fpd = c.parse_fingerprint(fp) if fp else {}
    c.section("Метаданные пакета")
    c.info(f"версия   : {meta.get('post-software-version-id', '—')}")
    c.info(f"build    : {fpd.get('buildid', '—')} / incremental {meta.get('post-build-incremental', '—')}")
    c.info(f"Android  : SDK {meta.get('post-sdk-level', '—')}")
    c.info(f"патч     : {meta.get('post-security-patch-level', '—')}")
    c.info(f"продукт  : {fpd.get('product', '—')} (fingerprint: {fp or '—'})")

    # ── Подпись ──
    c.section("Цельная подпись OTA")
    sig = c.verify_ota_whole_file_signature(zip_path)
    overall_ok = True

    if not sig["signed"]:
        c.fail("whole-file подпись не обнаружена (маркер 0xffff отсутствует). "
               "Возможно, это payload.bin-OTA или не OTA-архив.")
        overall_ok = False
    else:
        c.info(f"сертификат: {sig['cert_subject']}")
        c.info(f"отпечаток : {sig['cert_fp']}")
        c.info(f"ключ      : RSA-{sig['key_bits']}, подписанная область {sig['signed_len']} байт")
        if sig["ok"]:
            c.ok(f"подпись валидна — SHA-1 сошёлся ({sig['content_sha1']}) -> файл не изменён")
        else:
            c.fail(f"подпись НЕ валидна — восстановлено {sig['recovered_sha1']} "
                   f"vs содержимое {sig['content_sha1']}. НЕ использовать.")
            overall_ok = False

        if sig["cert_matches_tcl"]:
            c.ok("отпечаток совпал с сертификатом из изученного пакета V643")
        else:
            c.fail(f"отпечаток отличается от известного для V643: {c.TCL_OTA_CERT_SHA256}")
            overall_ok = False

    # ── boot.img ──
    c.section("boot.img")
    boot_name = c.zip_find(zip_path, "boot.img")
    if boot_name:
        data = c.zip_read(zip_path, boot_name)
        c.info(f"найден '{boot_name}', размер {len(data)}")
        c.info(f"SHA-256: {c.sha256_bytes(data)}")
        if data[:8] != b"ANDROID!":
            c.warn("boot.img не начинается с ANDROID! — проверь формат")
    else:
        c.warn("boot.img в архиве не найден — вероятно, payload.bin (нужен payload-dumper)")

    c.section("ИТОГ")
    if overall_ok:
        c.ok("Цельная подпись проверена по сертификату из архива.")
        return 0
    c.fail("проверка не пройдена — см. сообщения выше.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
