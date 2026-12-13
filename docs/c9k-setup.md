# TCL 65C9K V670 setup record

[Documentation](README.md) · [C6K case](c6k-v643-root/README.md) · [Boot tools](boot-tools.md)

These notes record one TV. Unlocking can erase user data and an incompatible image can leave the TV unbootable. Verify the exact firmware and active slot, preserve the original image and plan recovery before changing anything. The launcher and package changes are optional.

## Root access over UART

Root was obtained over the **HDMI service connector's UART** into the live U-Boot 2019.04 console (no exploit needed).
Details and the full command/output log: [c9k-hdmi-service-uart](c9k-hdmi-service-uart.md),
[c9k-v670-uart-root-attempt](c9k-v670-uart-root-attempt-2026-11-23.md).

**Hardware — successful 3.3 V USB–UART adapter test on this C9K; TV-side logic voltage/tolerance not conclusively measured:**
- HDMI service connector **pin 14 = TV TX** (console out) → adapter RX
- **pin 2 = TV RX** (commands in) ← adapter TX. The owner reports successful two-way U-Boot communication using an adapter configured for **3.3 V**; the exact TV-side TX voltage and whether the final wiring included level translation were not independently documented.
- **pin 11 = signal ground / reference**
- **Observed:** PuTTY on COM5 at 115200 8N1 accepted commands and received replies with the owner's **3.3 V USB–UART adapter**. The earlier blanket **“1.8 V only / 3.3 V does not work”** wording was not supported by that working test.
- **Electrical safety:** functional communication does **not** establish that TV pin 2 is rated for direct 3.3 V drive. Measure the voltage at the TV-side RX/TX pins and verify electrical tolerance or use a suitable level shifter before reproducing; never assume a 3.3 V adapter is universally safe. **Never connect HDMI pin 18 (+5 V)** to UART gear. Make/break connections only with the TV powered off.
- Serial: **115200 8N1** (e.g. PuTTY). You should reach the `=>` U-Boot prompt and see the boot log.

**USB stick:** FAT32, containing the Magisk-patched `boot_b` image (patch the stock `boot_b` with Magisk, verify
kernel byte-identical + ramdisk changed before flashing). Keep the untouched stock `boot_b` for recovery.

**At the U-Boot `=>` prompt** (active slot was `_b`; adjust for `_a`):
```text
avb init mmc
env set devicestate unlock
avb set-devicestate 0            # 0 = unlock, 1 = lock
avb set-verity disable
saveenv
usb_partial_upgrade_to_emmc c9k_v670_boot_b_magisk.img boot_b
reset
```
Then complete Android setup, install Magisk Manager, and grant Superuser for ADB/shell (`su -c id` → `uid=0`).

> ⚠️ With the patched boot installed, **do not relock** the bootloader. A bad `mboot`/bootloader write is a hard brick
> (BROM/SP Flash Tool recovery only). The orange "device is unlocked" boot message lives in `mboot` and was left alone
> on purpose — it is cosmetic and not worth the brick risk.

## Changes on the test TV

See **[device-changes-20261123](device-changes-20261123.md)** for the exact packages, commands and restore steps:
- **TrueHD Atmos eARC bypass:** Magisk module `/data/adb/modules/tcl_earc_mat_bypass/` (`tcl_earc_mat.ko` + HAL shim +
  policy XML + patched `libaudioclient.so`).
- **Debloat:** 14 packages disabled via `pm disable-user --user 0` (TCL browser/analytics/Guard/Alexa/ChannelPlus/
  Dashboard/Exhibition/Remote-Diagnosis/Feedback, Netflix, Disney+, Prime Video, HBO Max).
- **Launcher:** [cleanyourtv](https://github.com/gathin23/cleanyourtv) `com.gathin.tvhome`, built with
  `stock_home_redirect=launcherx` and set up in safe redirect mode (stock `launcherx` kept as fallback). A Magisk
  `service.d` boot script re-asserts the Home-key accessibility redirect on every boot (Android clears it otherwise).
- **Updates off:** `settings put global ota_disable_automatic_update 1`. On a 65C6K V643 the TCL updater ignored this flag
  and installed V674 into the inactive slot. See [TCL OTA on the C6K](c6k-v643-tcl-ota-2026-12-13.md) for cancelling a
  pending update and disabling the updater.
- Partition backups (18 critical partitions + SHA-256 manifest) are on USB; host copy of the manifest in
  git-ignored `private/backups_20261123/`.
