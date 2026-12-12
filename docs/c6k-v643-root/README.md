# TCL 65C6K V643 UART/Magisk root

On 2026-11-28, `su -c id` in an ADB shell returned `uid=0(root)` with `context=u:r:magisk:s0` on a TCL 65C6K. This case follows saitatter's UART/U-Boot method for the 65C9K. The C6K run used V643/AU02 and slot `_a`, while the C9K run used V670/AU04 and slot `_b`. [Original C9K case](../c9k-v670-uart-root-attempt-2026-11-23.md) · [C6K evidence](evidence.md)

## Starting state

| Property | Observed value |
| --- | --- |
| Retail model | TCL 65C6K, confirmed from the box label |
| Platform | T653T01, MT5896/merak, `G08_4K_GB` |
| Firmware | `V8-T653T01-LF1V643`, `UTT2.250416.001`, `AU02`, Android 14 |
| Active slot | `_a` |
| Verified boot | Locked, green, dm-verity enforcing |
| ABI | 64-bit kernel, 32-bit Android userspace (`armeabi-v7a`) |

The firmware reported a 55-inch panel size despite the 65C6K box label. Recovery displayed `No command`. A separate bootloader reboot produced a black screen, with no usable Fastboot connection observed over USB or the tested network transports. Android returned after a power cycle.

## Image preparation (2026-11-26)

- A V643 OTA ZIP from a community mirror supplied `boot.img` directly. The archive's whole-file signature verified against the TCL-labelled certificate embedded in the ZIP. The certificate's fingerprint was not independently pinned to a trusted TCL source during this check.
- The OTA identified `G08_4K_US`. The TV identified `G08_4K_GB`. Firmware version, build ID and incremental version matched. The successful boot applies to the patched `boot.img` on this unit. Full-package compatibility and equivalence to the TV's original `boot_a` were unverified before flashing.
- Magisk v31.1 patched the image on the target from an unprivileged ADB shell. The patch used the `armeabi-v7a` binaries because the stock Android init and userspace were 32-bit. The boot v4 images had identical kernel bytes and different ramdisks.
- The stock and patched images were placed on a FAT32 USB drive. U-Boot read both files and reported the same SHA-256 digests as the local files. [Image sizes and digests](evidence.md#usb-read-and-image-hashes)

## UART and flashing (2026-11-28)

The service connector on this unit was HDMI 2. A CH340 adapter at 115200 8N1 received TV TX on pin 14 and used pin 11 as ground. Adapter TX went to TV RX on pin 2. With the adapter set to 3.3 V, it disconnected from the host when the TV powered up with TX connected. A roughly 1 kΩ series resistor in the adapter TX line allowed two-way communication. This records the working setup on one unit. The exact cause of the disconnect and the TV input's electrical limits were unverified.

Interrupting autoboot reached the U-Boot prompt. Read-only checks found the AVB and USB partial-update commands and showed the bootloader was still locked. The write phase unlocked AVB, disabled dm-verity, saved the U-Boot environment and wrote the patched image to `boot_a`. The write log shows two successful MMC writes. The next boot reported Orange and reached Android setup after the unlock wiped user data. [UART and flash excerpts](evidence.md#uart-and-read-only-reconnaissance)

## First ADB root confirmation (2026-11-28)

After initial Google TV setup, ADB was reauthorized and Magisk v31.1 completed its additional setup. The Android TV Superuser prompt did not appear and ADB shell requests returned `Permission denied`. In Magisk, adding **Shell (`com.android.shell`)** under **Superuser** and granting it access allowed `su -c id` to return `uid=0(root)`. ADB reported slot `_a`, an unlocked bootloader, Orange verified boot, disabled dm-verity and SELinux Enforcing. [ADB observations](evidence.md#first-adb-root-confirmation)
