# TCL 65C6K V643 root evidence

Selected lines from the 2026-11-28 UART captures and a summary of the ADB observations. The headings identify which source supports each result.

## UART and read-only reconnaissance

`uart-boot-2026-11-28.log` identified the bootloader.

```text
U-Boot2019.04-g477a1e7b-dirty (Apr 12 2026 - 11:18:22 +0800)
```

`uart-recon-2026-11-28.log` showed the AVB commands and the starting state.

```text
avb set-verity <enable/disable>  - AVB2.0 enable/disable dm-verity.
avb set-devicestate <0/1>  - AVB2.0 set-devicestate, 0=unlock/1=lock.
devicestate=lock
```

The same capture's AVB boot arguments included `androidboot.vbmeta.device_state=locked`, `androidboot.veritymode=enforcing` and `androidboot.verifiedbootstate=green`. The pre-flash ADB profile identified the active slot as `_a`.

## USB read and image hashes

`uart-usb-verify-2026-11-28.log` recorded reads of 56,623,104 bytes for each boot image. The image hashes below matched the SHA-256 values reported by U-Boot for the USB-loaded bytes.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `V8-T653T01-LF1V643.zip` (OTA archive, local hash) | 2,360,177,508 | `16245ce409332b1ecb7df302601c22718bc9afa2997d1e43b2ddcd8d883b9f67` |
| `g08_v643_stock_boot.img` | 56,623,104 | `a5b49fe6c0ceee39e06f8ace64ed73cfa39ed9625d593a4903e9f25cf1c68c2e` |
| `g08_v643_boot_a_magisk.img` | 56,623,104 | `a02e9eff8835451f85275e2719896a10ad82db3e16c6ff60db68030621b9662c` |

Both Android boot v4 images had kernel SHA-256 `87c44c635103044f93c0bbb6cbf34b988a3668bd7750bbdeea1e7b091603eaea`. The ramdisk changed from 1,856,366 to 1,677,008 bytes.

## Boot partition write and reboot

Selected lines from `uart-flash-2026-11-28.log`.

```text
usb_partial_upgrade_to_emmc g08_v643_boot_a_magisk.img boot_a
** Unrecognized filesystem type **
52428800 bytes read in 773 ms (64.7 MiB/s)
MMC write: dev # 0, block # 882688, count 102400 ... 102400 blocks written: OK
4194304 bytes read in 77 ms (51.9 MiB/s)
MMC write: dev # 0, block # 985088, count 8192 ... 8192 blocks written: OK
```

The two data reads total 56,623,104 bytes. The filesystem message preceded both successful write reports. This log does not include a hash read back from `boot_a`.

Selected lines from `uart-boot-orange-2026-11-28.log`.

```text
avb_slot_verify.c:464: ERROR: boot: Hash of data does not match digest in descriptor.
Boot state is: Orange !
```

## First ADB root confirmation

The session notes record the following after Magisk granted Superuser access to the ADB shell. These are excerpts and observations, with no full `id` transcript retained here.

| Check | Recorded result |
| --- | --- |
| `su -c id` | `uid=0(root)`, `context=u:r:magisk:s0` |
| `ro.boot.slot_suffix` | `_a` |
| `ro.boot.vbmeta.device_state` | `unlocked` |
| `ro.boot.verifiedbootstate` | `orange` |
| `ro.boot.veritymode` | `disabled` |
| `getenforce` | `Enforcing` |
