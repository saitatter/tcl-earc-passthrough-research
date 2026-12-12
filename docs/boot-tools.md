# Boot image tools and device records

[Documentation](README.md) · [C9K V670](c9k-setup.md) · [C6K V643](c6k-v643-root/README.md)

These helpers came from the C6K case. They are separate from the audio module. A successful check alone cannot establish that an image will boot. Keep the original file and a recovery copy.

## Offline checks

Run from the repository root with Python 3.9+. The OTA check also needs OpenSSL on PATH or the OPENSSL environment variable pointing to the executable.

- `python tools/verify_firmware.py ota.zip` checks the legacy RSA/SHA-1 signature and compares the signer with the observed V643 certificate. Its origin was never independently confirmed with TCL. Other signing keys fail this check.
- `python tools/verify_magisk_boot.py stock.img patched.img` compares Android boot v3/v4 images. It checks section bounds, image size, header version, identical kernels and a changed, nonempty ramdisk. Plaintext markers are informational.

For a ZIP, the tools prefer a single root-level `boot.img`. A single nested image is accepted when the root entry is absent. Ambiguous choices are rejected.

## Tools that contact a TV

Use ADB on PATH or set ADB to the executable. Select the intended device with `-s SERIAL`.

| Tool | Effect |
|---|---|
| [check_compat.py](../tools/check_compat.py) | Reads device properties. Exit 0 means the software version, build ID and incremental match. Check region, ABI and slot separately. |
| [patch_boot.py](../tools/patch_boot.py) | Verifies the APK, runs Magisk's patcher in a temporary directory on the TV and retrieves the result. It checks the init architecture before replacing the output. It does not write a partition. |
| [serial_interrupt.ps1](../tools/serial_interrupt.ps1) | Sends carriage returns during startup until it sees the U-Boot prompt. An empty line can repeat the last command. |
| [serial_command.ps1](../tools/serial_command.ps1) | Sends each line from a command file at an idle U-Boot prompt. Stops on a read error or missing prompt. A prompt confirms readiness only. Review each command before use. |

For APK verification install Android SDK Build Tools and put `apksigner` on PATH, or set `APKSIGNER_JAR` to its `lib/apksigner.jar` and install Java. The signer must match the [Magisk v31.1](https://github.com/topjohnwu/Magisk/releases/tag/v31.1) reference. Run the Python tools with `--help` for arguments. Check OTA provenance and compatibility separately before preparing an image.

The serial helpers use Windows PowerShell. Specify the adapter with `-Port`. Keep captures private. See [C9K wiring notes](c9k-hdmi-service-uart.md) for electrical precautions.

## Run the offline tests

```powershell
python tools/test_boot_tools.py -b
powershell -NoProfile -File tools/test_serial.ps1
```
