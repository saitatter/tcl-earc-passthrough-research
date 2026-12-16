# TCL C7K (G08 / MT5896) V643 — eARC TrueHD Atmos MAT bypass port

This records porting the C9K eARC MAT 2.0 bypass to a **TCL C7K** (`G08_4K_GB`, MT5896 "merak") running firmware **V643 / AU02**, kernel `5.15.180-android14-11`. The upstream bypass and the [architecture & porting guide](earc-mat-bypass-porting-guide.md) target the 65C9K on V670 (`5.15.192-android14-11`). The [65C6K V643 root case](c6k-v643-root/README.md) documents root access only on the same `T653T01` / G08 / MT5896 / V643 board; this note adds the eARC bypass, verified on a C7K sibling of that platform.

On the tested unit, lossless **Dolby TrueHD with Atmos** from an internal app reached an eARC soundbar after installing the ported module. This records one unit. Commands were run as root over ADB. Nothing here is affiliated with TCL, Dolby, MediaTek or Google.

## Device and firmware

| Property | Observed value |
| --- | --- |
| Retail model | TCL C7K (`ro.boot.product = C7K`, OEM key `…C7K`) |
| Platform | T653T01, MT5896 / merak, `G08_4K_GB` (EU); same board as the 65C6K |
| Firmware | `V8-T653T01-LF1V643`, `AU02`, Android 14 |
| Kernel | `5.15.180-android14-11`, 64-bit AArch64 |
| Userspace ABI | 32-bit `armeabi-v7a` |
| Root | Magisk v31.1 in boot, bootloader unlocked, Orange, dm-verity disabled, SELinux Enforcing |
| eARC | SE DSP NPCM2 active; soundbar in `EARC_MODE` |

## Headline findings (deltas vs V670)

1. **The GKI KMI is frozen across V643 and V670.** All 20 imported symbol CRCs are byte-identical to V670. The only source change needed in `tcl_earc_mat.c` is the `vermagic` string.
2. **`MApi_AUDIO_offload_GetDspMadBaseAddr` returns MIU-relative offsets, not CPU-physical addresses.** The CPU-physical address is `0x20000000 + offset`, where `0x20000000` is the `hw_reserved_1` reserved-memory carveout. After adding that base, **every DDR address is identical to V670** — `RING_PHYS = 0x2249C000`, `NUM_SLOTS = 28`, etc. The module's hard-coded V670 constants are correct for V643 unchanged.
3. **V643's `libaudioclient.so` has no client-side IEC61937 caller guard.** The five `/system/bin/mediaserver` package checks that V670 carries are absent, so no `libaudioclient.so` patch is required; the stock library ships unmodified.

The net result: of the six porting steps, only the `vermagic` string and the HAL-shim rebuild are strictly required. The DDR map, MMIO windows, struct offsets, policy-XML anchors and ring geometry all carry over from V670.

## Step 1 — `vermagic` and symbol CRCs (KMI frozen)

`CONFIG_MODVERSIONS` is set, so the module must satisfy per-symbol CRCs. All 20 CRCs extracted from the V643 stock `/vendor_dlkm/lib/modules/*.ko` match the values the V670 module already uses:

| Symbol | CRC | Symbol | CRC |
| --- | --- | --- | --- |
| `module_layout` | `0xb82e8f7b` | `_copy_from_iter` | `0x4efa65a3` |
| `_printk` | `0x92997ed8` | `_copy_to_iter` | `0x43ff96bf` |
| `__ioremap` | `0x6b4b2933` | `kthread_create_on_node` | `0x96517739` |
| `iounmap` | `0xedc03953` | `wake_up_process` | `0xb268478c` |
| `vmalloc` | `0xd6ee688f` | `__init_swait_queue_head` | `0x608741b5` |
| `vfree` | `0x999e8297` | `complete` | `0xa6257a2f` |
| `usleep_range_state` | `0xc3055d20` | `complete_all` | `0x93d6dd8c` |
| `arm64_use_ng_mappings` | `0xaf56600a` | `wait_for_completion_interruptible_timeout` | `0xf02aa937` |
| `misc_register` | `0x1e85aa79` | `ktime_get` | `0xb43f9365` |
| `misc_deregister` | `0xe1d7aeb8` | `sched_set_fifo_low` | `0x14a6b645` |

Only the `vermagic` differs:

```
vermagic=5.15.180-android14-11 SMP preempt mod_unload modversions aarch64
```

Module signature enforcement is not active (`/sys/module/module/parameters/sig_enforce` is absent; vendor modules load with the `(OE)` taint), so an out-of-tree unsigned module loads.

## Step 2 — DDR addresses and the MIU-relative gotcha

`MApi_AUDIO_offload_GetDspMadBaseAddr(id)` (exported by `mtk-tvsnd-soc.ko`) returns, for `id = 0/1/2`:

| id | Returned value | Meaning |
| --- | --- | --- |
| 0, 1 | `0x01B10000` | `SE_MAD_BASE` (MIU-relative) |
| 2 | `0x00200000` | `MI_MAD_ADV_BUF` (MIU-relative) |

These are **MIU-relative offsets**, not CPU-physical addresses. A read-only probe module that `ioremap`'d the raw value (`0x0249C000` for the ring) triggered an asynchronous **SError** (`ESR 0xbf000000`, kernel log `mtk_ca_scrmb: no detect miu hit`) and reset the TV — the MIU firewall rejects CPU access to that low region, which is below the start of `System RAM`.

The CPU-physical base is the `hw_reserved_1` carveout in the device tree:

```
reserved-memory: hw_reserved_1  reg = <0x20000000 0x06000000>   # 96 MiB, just below System RAM (starts 0x26000000)
```

So **CPU-physical = `0x20000000` + MIU-relative**:

| Buffer | MIU-relative | CPU-physical | V670 value |
| --- | --- | --- | --- |
| `SE_MAD_BASE` | `0x01B10000` | `0x21B10000` | `0x21B10000` |
| `MI_MAD_ADV_BUF` | `0x00200000` | `0x20200000` | `0x20200000` |
| `RING_PHYS` (= `SE_MAD + 0x98C000`) | `0x0249C000` | `0x2249C000` | `0x2249C000` |
| `SND_R2_SHM_PHYS` | `0x01B13000` | `0x21B13000` | `0x21B13000` |

A bounded probe at the corrected `RING_PHYS = 0x2249C000` loaded cleanly and found the live MAT ring:

```
28 MAT 2.0 frames, first at ring offset 0x7800, spaced exactly 0xF000,
MAT sync words 0x4e1ff872 / 0xeff00016 present, DEC-R2 idle carrier active.
```

This confirms `NUM_SLOTS = 28` and `RING_SIZE = 28 * 0xF000 = 0x1A4000` — identical to V670. The MMIO windows (`VIVALDI3_PHYS = 0x1D2A0600`, `EARC_CFG_PHYS = 0x1D2A2200`) and the byte-table struct offsets also carry over unchanged.

> Warning: probe the ring at the **CPU-physical** address (`0x2249C000`), never the MIU-relative value `GetDspMadBaseAddr` returns. `ioremap` + read of the raw MIU-relative address hits the MIU firewall and resets the TV.

## Step 3 — Build `tcl_earc_mat.ko`

With the DDR constants unchanged from V670 and only `vermagic` patched, the module builds freestanding (no kernel tree) with a modern clang:

```
clang --target=aarch64-linux-gnu -O2 -ffixed-x18 -fno-stack-protector \
      -fno-PIC -fno-asynchronous-unwind-tables -c tcl_earc_mat.c -o tcl_earc_mat.ko
```

`insmod` on the target loaded cleanly (`READY: /dev/earc_mat_bypass (queue=32 frames / 640ms, riu_guard=1)`), created the misc device, and `rmmod` unloaded without issue. The pump thread is created and woken only in the device's write-open path, so loading the module with no client is idle and does not disturb stock audio.

## Step 4 — Audio HAL shim

The HAL module name is `merak` (`ro.board.platform = merak`; stock HAL `/vendor/lib/hw/audio.primary.merak.so`, context `same_process_hal_file`), so the shim's soname and `ORIG_HAL_PATH` need no change. Built unchanged from the upstream source with the NDK (r27c, `armv7a-linux-androideabi34-clang`, clang 18):

```
$CC -O2 -Wall -Wextra -shared -fPIC -I<native> native/audio_primary_merak_shim.c \
    -o audio.primary.merak.so -llog -ldl -Wl,-soname,audio.primary.merak.so
```

The shim is firmware-agnostic — it talks to `/dev/earc_mat_bypass` over the `0x4d70`/`0x4d71` ioctls, and all DDR specifics live in the kernel module.

## Step 5 — Policy XML and `libaudioclient.so`

**Policy XML.** `/vendor/etc/primary_audio_policy_configuration.xml` (included by `/vendor/etc/audio_policy_configuration.xml`) carries the same anchors as V670: an empty `HDMI EARC` `devicePort` and a `<route ... sink="HDMI EARC">`. The upstream `patch-xml` applies cleanly, adding the `direct_iec61937 output` mix port and the `AUDIO_FORMAT_IEC61937` profile on `HDMI EARC` (while preserving `AUDIO_FORMAT_DEFAULT` for dynamic EDID).

**`libaudioclient.so` — no patch needed.** V670 carries five hard-coded checks that reject `AUDIO_FORMAT_IEC61937` (`0x0D000000`) for any package other than `/system/bin/mediaserver`. On V643 those guards are **absent**: the strings `discovery this package` and `mediaserver` do not occur, and disassembly of the decision functions confirms there is no caller gate.

`libaudioclient.so` on V643 is not stripped. The exported symbols resolve through 4-byte Thumb veneers to the real bodies:

| Function | Body |
| --- | --- |
| `AudioSystem::getDirectPlaybackSupport` | `0x67cf0` |
| `AudioSystem::getDirectProfilesForAttributes` | `0x680d0` |
| `AudioTrack::isDirectOutputSupported` | `0x6ab7c` |
| `AudioTrack::set` | `0x6cd6c` |

The three decision functions only query `get_audio_policy_service` (which the patched policy XML drives) and contain no `cmp #0x0d000000`. All 11 `cmp.w rX, #0x0d000000` sites in the library are benign format dispatch inside `AudioTrack::set`, `createTrack_l` and `processAudioBuffer` — setting the `DIRECT` flag, computing the 2-byte IEC61937 frame size, and pacing buffers. The nearby `IPCThreadState::getCallingUid` calls are the stock `AttributionSourceState` population, not a gate. So the stock `libaudioclient.so` ships unmodified on V643.

Disassemble in Thumb (`.text` at `0x33000`); a plain `objdump` defaults to ARM and prints garbage:

```
llvm-objdump -d --triple=thumbv8a-linux-android --no-show-raw-insn \
  --start-address=0x6cd6c --stop-address=0x6dfb4 libaudioclient.so
```

## Step 6 — Magisk module and verification

The module overlays `/vendor` via magic-mount and loads the driver at boot:

```
tcl_earc_mat_bypass/
  module.prop
  customize.sh          # aborts if kernel != 5.15.180; sets SELinux contexts via set_perm
  service.sh            # kernel-gated; insmod the .ko; chmod 0666 + chcon audio_device /dev/earc_mat_bypass
  earc_watchdog.sh      # eARC ARC->eARC re-handshake watchdog
  sepolicy.rule
  tcl_earc_mat.ko
  system/vendor/lib/hw/audio.primary.merak.so        # shim           (same_process_hal_file)
  system/vendor/lib/hw/audio.primary.merak.orig.so   # stock HAL copy (same_process_hal_file)
  system/vendor/etc/primary_audio_policy_configuration.xml   # patched (vendor_configs_file)
```

There is no `libaudioclient.so` in the module. SELinux contexts are set at install with `set_perm`'s fifth argument.

Verified live after reboot on the tested unit:

- `tcl_earc_mat` loaded; `/dev/earc_mat_bypass` present (`audio_device`, `0666`).
- The shim and `audio.primary.merak.orig.so` are **both** mapped into `vendor.mediatek.hardware.audio.service` — the shim loaded and `dlopen`'d the stock HAL beneath it.
- `dumpsys media.audio_policy` shows the `direct_iec61937 output` DIRECT profile on the `HDMI EARC` route (`AUDIO_FORMAT_IEC61937`).
- `audioserver` healthy, no restart loop.
- TrueHD Atmos from an internal app reached the soundbar.

## V670 vs V643 at a glance

| | V670 (65C9K) | V643 (C7K) |
| --- | --- | --- |
| Kernel / `vermagic` | `5.15.192-android14-11` | `5.15.180-android14-11` |
| Symbol CRCs | baseline | identical (KMI frozen) |
| `GetDspMadBaseAddr` returns | CPU-physical | **MIU-relative** (`+0x20000000` for CPU PA) |
| `RING_PHYS` / `NUM_SLOTS` | `0x2249C000` / 28 | `0x2249C000` / 28 (same) |
| MMIO, struct offsets, MAT ring geometry | baseline | same |
| Audio HAL module | `audio.primary.merak` | `audio.primary.merak` (same) |
| `libaudioclient.so` IEC61937 guard | 5 package checks (patched) | **none (unmodified)** |

## Notes and caveats

- This records one C7K unit on V643 / AU02 (the same G08 / MT5896 / `T653T01` board as the documented 65C6K). Other units, models, regions, firmware or soundbars need separate validation. Installing a mismatched audio HAL or kernel module can leave the TV without audio; remove the module to revert.
- The MIU base was derived from the `hw_reserved_1` carveout and confirmed by a live ring probe at the corrected address. The exact MIU-to-CPU translation inside the vendor DSP code was not fully reverse-engineered; the `+0x20000000` mapping is what matches the observed carveout and the working V670 constants.
- DTS-HD MA / DTS:X were not tested.
