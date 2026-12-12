"""Общие хелперы для инструментов рутирования TCL (G08_4K / T653T01).

Содержит: поиск внешних утилит (adb, openssl), печать результатов, хеши,
разбор Android boot-образа, чтение OTA-zip и метаданных, проверку цельной
подписи OTA (Android whole-file signature) и обёртки adb.

Запускать скрипты через `python -I` (изолированно) не обязательно: модуль не
импортирует ничего из распакованных прошивок. Вызовы adb идут напрямую к exe
через subprocess (argv), поэтому MSYS-конвертация путей, как в Git Bash, здесь
не происходит — удалённые пути `/data/...` передаются буквально.

"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import zipfile

from verify_magisk_boot import parse as parse_boot

MAGISK_ABIS = {"armeabi-v7a", "arm64-v8a", "x86", "x86_64"}

# Печать не должна падать на символах вне кодировки консоли (напр. cp1251).
try:
    sys.stdout.reconfigure(errors="replace")
    sys.stderr.reconfigure(errors="replace")
except Exception:
    pass


# ──────────────────────────────────────────────────────────────────────────
# Эталоны доверия (fingerprint SHA-256 сертификатов-подписантов)
# ──────────────────────────────────────────────────────────────────────────
# Отпечаток OTA-сертификата, наблюдавшийся на
# пакете V8-T653T01-LF1V643. Привязка к доверенному источнику TCL не проверялась.
TCL_OTA_CERT_SHA256 = (
    "C0:A2:0D:B2:33:DD:94:E1:71:D0:55:DA:5A:C5:56:0A:"
    "CA:FB:54:0B:FE:D5:32:13:6C:AA:60:0A:EB:9F:C0:06"
)
# Официальный сертификат подписи Magisk (topjohnwu, CN=John Wu).
MAGISK_CERT_SHA256 = (
    "B4:CB:83:B4:DA:D9:9F:99:7D:BE:87:2F:01:3A:A1:6C:"
    "14:EE:C4:1D:16:70:21:F3:71:F7:E1:33:0F:27:3E:E6"
)

# DigestInfo-префикс для SHA-1 (RFC 3447), по которому опознаём восстановленную подпись.
_SHA1_DIGESTINFO_PREFIX = bytes.fromhex("3021300906052b0e03021a05000414")

# ──────────────────────────────────────────────────────────────────────────
# Печать
# ──────────────────────────────────────────────────────────────────────────
def _tag(tag: str, msg: str) -> None:
    print(f"[{tag}] {msg}")


def ok(msg: str) -> None:
    _tag("PASS", msg)


def fail(msg: str) -> None:
    _tag("FAIL", msg)


def warn(msg: str) -> None:
    _tag("WARN", msg)


def info(msg: str) -> None:
    print(f"- {msg}")


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def die(msg: str, code: int = 2):
    fail(msg)
    sys.exit(code)


# ──────────────────────────────────────────────────────────────────────────
# Хеши
# ──────────────────────────────────────────────────────────────────────────
def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha1_file_range(path: str, length: int, chunk: int = 1 << 20) -> str:
    """SHA-1 первых `length` байт файла (потоково, без копии)."""
    h = hashlib.sha1()
    remaining = length
    with open(path, "rb") as f:
        while remaining > 0:
            b = f.read(min(chunk, remaining))
            if not b:
                break
            h.update(b)
            remaining -= len(b)
    return h.hexdigest()


# ──────────────────────────────────────────────────────────────────────────
# Поиск внешних утилит
# ──────────────────────────────────────────────────────────────────────────
def find_tool(name: str, env_var: str, candidates: list[str]) -> str:
    env = os.environ.get(env_var)
    if env and os.path.isfile(env):
        return env
    found = shutil.which(name)
    if found:
        return found
    for c in candidates:
        if os.path.isfile(c):
            return c
    die(f"не найден {name}. Укажи путь через ${env_var} или добавь в PATH.")


def find_adb() -> str:
    return find_tool(
        "adb", "ADB",
        [r"C:\platform-tools\adb.exe", "/c/platform-tools/adb.exe"],
    )


def find_openssl() -> str:
    return find_tool(
        "openssl", "OPENSSL",
        [
            r"C:\Program Files\Git\usr\bin\openssl.exe",
            r"C:\Program Files\Git\mingw64\bin\openssl.exe",
            "/usr/bin/openssl",
        ],
    )


def run(cmd: list[str], input_bytes: bytes | None = None, check: bool = False):
    """Запуск внешней команды; возвращает CompletedProcess с байтовыми stdout/stderr."""
    return subprocess.run(
        cmd, input=input_bytes,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=check,
    )


# ──────────────────────────────────────────────────────────────────────────
# openssl-обёртки
# ──────────────────────────────────────────────────────────────────────────
def cert_subject(cert_pem: bytes) -> str:
    ossl = find_openssl()
    r = run([ossl, "x509", "-noout", "-subject"], input_bytes=cert_pem)
    return r.stdout.decode(errors="replace").strip()


def cert_fingerprint_sha256(cert_pem: bytes) -> str:
    """Возвращает отпечаток в виде AA:BB:... (как эталоны выше)."""
    ossl = find_openssl()
    r = run([ossl, "x509", "-noout", "-fingerprint", "-sha256"], input_bytes=cert_pem)
    line = r.stdout.decode(errors="replace").strip()
    # формат: "sha256 Fingerprint=C0:A2:..."
    return line.split("=", 1)[1].strip() if "=" in line else line


def cert_pubkey_pem(cert_pem: bytes) -> bytes:
    ossl = find_openssl()
    r = run([ossl, "x509", "-pubkey", "-noout"], input_bytes=cert_pem)
    return r.stdout


def rsa_recover_sha1(pubkey_pem: bytes, sig: bytes) -> str | None:
    """RSA verifyrecover: восстановить SHA-1 из подписи открытым ключом.
    Возвращает hex SHA-1 или None, если подпись не соответствует ключу."""
    ossl = find_openssl()
    # Ключ передаём через временный файл, подпись — через stdin.
    import tempfile
    with tempfile.NamedTemporaryFile("wb", suffix=".pem", delete=False) as kf:
        kf.write(pubkey_pem)
        keypath = kf.name
    try:
        r = run([ossl, "pkeyutl", "-verifyrecover", "-pubin",
                 "-inkey", keypath], input_bytes=sig)
        out = r.stdout
        if r.returncode != 0 or not out:
            return None
        if not out.startswith(_SHA1_DIGESTINFO_PREFIX):
            return None
        return out[-20:].hex()
    finally:
        os.unlink(keypath)


def pkcs7_cert_pem(pkcs7_der: bytes) -> bytes | None:
    """Из PKCS7 (DER, напр. META-INF/CERT.RSA) достать сертификат в PEM."""
    ossl = find_openssl()
    r = run([ossl, "pkcs7", "-inform", "DER", "-print_certs"], input_bytes=pkcs7_der)
    out = r.stdout
    if b"BEGIN CERTIFICATE" not in out:
        return None
    start = out.index(b"-----BEGIN CERTIFICATE-----")
    end = out.index(b"-----END CERTIFICATE-----") + len(b"-----END CERTIFICATE-----")
    return out[start:end] + b"\n"


# ──────────────────────────────────────────────────────────────────────────
# Android boot-образ
# ──────────────────────────────────────────────────────────────────────────
def is_boot_image(path: str) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(8) == b"ANDROID!"
    except OSError:
        return False


# ──────────────────────────────────────────────────────────────────────────
# OTA-zip
# ──────────────────────────────────────────────────────────────────────────
def zip_read(zip_path: str, name: str) -> bytes:
    with zipfile.ZipFile(zip_path) as z:
        return z.read(name)


def zip_extract(zip_path: str, name: str, out_path: str) -> str:
    data = zip_read(zip_path, name)
    with open(out_path, "wb") as f:
        f.write(data)
    return out_path


def zip_find(zip_path: str, pattern: str) -> str | None:
    with zipfile.ZipFile(zip_path) as z:
        for n in z.namelist():
            if n == pattern or n.endswith("/" + pattern):
                return n
    return None


def ota_metadata(zip_path: str) -> dict:
    """Разбор META-INF/com/android/metadata в dict key->value."""
    try:
        raw = zip_read(zip_path, "META-INF/com/android/metadata")
    except KeyError:
        return {}
    meta = {}
    for line in raw.decode(errors="replace").splitlines():
        line = line.strip()
        if "=" in line:
            k, v = line.split("=", 1)
            meta[k.strip()] = v.strip()
    return meta


def parse_fingerprint(fp: str) -> dict:
    """TCL/G08_4K_US/G08:14/UTT2.250416.001/AU02:user/release-keys ->
    {brand, product, device, android, buildid, incremental, ...}."""
    out = {"raw": fp}
    try:
        brand, rest = fp.split("/", 1)
        product, rest = rest.split("/", 1)
        device_android, rest = rest.split(":", 1)[0], rest.split(":", 1)[1]
        device = device_android
        android, rest = rest.split("/", 1)
        buildid, rest = rest.split("/", 1)
        incremental = rest.split(":", 1)[0]
        out.update(brand=brand, product=product, device=device,
                   android=android, buildid=buildid, incremental=incremental)
    except (ValueError, IndexError):
        pass
    return out


# ──────────────────────────────────────────────────────────────────────────
# Цельная подпись OTA (Android whole-file signature)
# ──────────────────────────────────────────────────────────────────────────
def verify_ota_whole_file_signature(zip_path: str) -> dict:
    """Проверка цельной подписи OTA.

    Возвращает dict:
      signed (bool)        — есть ли whole-file подпись (маркер 0xffff);
      ok (bool|None)       — валидна ли (None если не подписан так);
      cert_subject, cert_fp, cert_matches_tcl (bool),
      signed_len, recovered_sha1, content_sha1, key_bits.
    """
    res = {"signed": False, "ok": None, "cert_subject": None, "cert_fp": None,
           "cert_matches_tcl": None, "signed_len": None,
           "recovered_sha1": None, "content_sha1": None, "key_bits": None}

    size = os.path.getsize(zip_path)
    if size < 22:
        return res
    with open(zip_path, "rb") as f:
        f.seek(-6, os.SEEK_END)
        footer = f.read(6)
    sig_start = footer[0] | (footer[1] << 8)
    marker = footer[2] | (footer[3] << 8)
    comment_size = footer[4] | (footer[5] << 8)
    if marker != 0xFFFF:
        return res  # не whole-file подпись
    res["signed"] = True
    if not (6 < sig_start <= comment_size <= size - 22):
        res["ok"] = False
        return res

    signed_len = size - comment_size - 2
    res["signed_len"] = signed_len

    # Сертификат подписи.
    try:
        cert_pem = zip_read(zip_path, "META-INF/com/android/otacert")
    except KeyError:
        res["ok"] = False
        return res
    res["cert_subject"] = cert_subject(cert_pem)
    res["cert_fp"] = cert_fingerprint_sha256(cert_pem)
    res["cert_matches_tcl"] = (res["cert_fp"].upper() == TCL_OTA_CERT_SHA256.upper())

    pub = cert_pubkey_pem(cert_pem)
    # Размер ключа -> длина RSA-подписи в байтах.
    ossl = find_openssl()
    kt = run([ossl, "pkey", "-pubin", "-text", "-noout"], input_bytes=pub)
    bits = 2048
    for line in kt.stdout.decode(errors="replace").splitlines():
        if "Public-Key:" in line and "bit" in line:
            try:
                bits = int(line.split("(")[1].split("bit")[0].strip())
            except (IndexError, ValueError):
                pass
            break
    res["key_bits"] = bits
    sig_len = bits // 8
    if sig_len <= 0 or sig_len > sig_start - 6:
        res["ok"] = False
        return res

    # RSA-подпись = sig_len байт непосредственно перед 6-байтовым футером.
    with open(zip_path, "rb") as f:
        f.seek(size - 6 - sig_len)
        sig = f.read(sig_len)

    recovered = rsa_recover_sha1(pub, sig)
    res["recovered_sha1"] = recovered
    content_sha1 = sha1_file_range(zip_path, signed_len)
    res["content_sha1"] = content_sha1
    res["ok"] = (recovered is not None and recovered == content_sha1)
    return res


# ──────────────────────────────────────────────────────────────────────────
# adb
# ──────────────────────────────────────────────────────────────────────────
def adb_devices() -> list[str]:
    adb = find_adb()
    r = run([adb, "devices"])
    out = r.stdout.decode(errors="replace").splitlines()
    devs = []
    for line in out[1:]:
        line = line.strip()
        if line and "\tdevice" in line:
            devs.append(line.split("\t")[0])
    return devs


def resolve_serial(serial: str | None) -> str:
    if serial:
        return serial
    devs = adb_devices()
    if len(devs) == 1:
        return devs[0]
    if not devs:
        die("нет подключённых adb-устройств.")
    die("несколько adb-устройств — укажи -s <serial>: " + ", ".join(devs))


def adb_shell(serial: str, cmd: str) -> tuple[int, str]:
    adb = find_adb()
    r = run([adb, "-s", serial, "shell", cmd])
    return r.returncode, r.stdout.decode(errors="replace")


def adb_getprop_all(serial: str) -> dict:
    """Снимает весь getprop и парсит [key]: [value]."""
    rc, out = adb_shell(serial, "getprop")
    props = {}
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("[") and "]: [" in line:
            k, v = line[1:].split("]: [", 1)
            props[k] = v.rstrip("]")
    return props


def adb_push(serial: str, local: str, remote: str) -> bool:
    adb = find_adb()
    r = run([adb, "-s", serial, "push", local, remote])
    return r.returncode == 0


def adb_pull(serial: str, remote: str, local: str) -> bool:
    adb = find_adb()
    r = run([adb, "-s", serial, "pull", remote, local])
    return r.returncode == 0
