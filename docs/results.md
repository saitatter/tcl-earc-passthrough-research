# TrueHD Atmos on the TCL 65C9K

[Documentation](README.md) · [Setup and verification](playback.md) · [Porting guide](earc-mat-bypass-porting-guide.md)

The November 2026 tests used a 65C9K on Google TV 14, MT5896, T653T01, V8-T653T01-LF1V670 (GB AU04) and a TCL Q85H Pro soundbar. The TV was rooted with Magisk. The bypass needs no further boot image, DTBO or DSP firmware changes.

## Playback results

Internal playback was tested from cold boot without an HDMI input. The external source is a separate control.

| Source | Result |
|---|---|
| Internal app, **TrueHD Atmos (Moonfin / Jellyfin / ExoPlayer)** | **Lossless Dolby Atmos** (`AUDIO_FORMAT_DOLBY_TRUEHD` → live MAT 2.0), `1,829` frames across play/seek/pause/resume with **`underruns=0, already_ready=0, relocks=0`** |
| Internal app, **IEC61937 MAT 192 kHz 7.1 (AudioProbe / Kodi IEC)** | **Lossless Dolby Atmos** (`direct=true`), `505` frames with **`underruns=0, already_ready=0, relocks=0`** |
| Standalone 30 s `truehd.iec` test (`/dev/earc_mat_bypass`) | **Lossless Dolby Atmos**, `1,499` frames in `29.979 s`, `already_ready=0, timeouts=0` |
| Internal app, **E-AC3 / DD+ JOC** | **Atmos** — stock passthrough untouched |
| **External HDMI source**, TrueHD | **Atmos** — stock HW bypass untouched |

With [v1.1.0](https://github.com/saitatter/tcl-earc-passthrough-research/releases/tag/v1.1.0), Moonfin playback used a 287 ms video delay and stayed in sync through two pause/resume cycles. See [timing measurements](earc-timing-v670.md).

## How the bypass works

- **Audio path.** Even while idle on Android right from a cold boot (with *Digital Audio Out = Auto*, zero
  HDMI ever touched), `DEC-R2` continuously writes silent 61,440-byte IEC61937/MAT 2.0 bursts into the SE DSP Non-PCM
  DDR ring (`0x2249C000..0x22640000`, `28 × 61,440` bytes = `560 ms`) every `20.000 ms`, and `SE DSP` continuously
  streams that ring to `eARC TX` (`0x951115 = 0x25`). Our bypass skips `DEC-R2` completely and feeds untouched TrueHD
  Atmos MAT 2.0 bursts directly into that ring.
- **Kernel driver ([`native/tcl_earc_mat.c`](../native/tcl_earc_mat.c) → `/dev/earc_mat_bypass`):** 32-frame (`640 ms`)
  lock-free SPSC jitter buffer with binary completion wakeup, `fsync` end-of-stream drain, non-exclusive `O_RDONLY`
  probe/telemetry (`frames_out` + `ktime_get()` monotonic timestamps), Vivaldi RIU + multi-slot MAT ring guards, and a
  dedicated `SCHED_FIFO` `kthread` (`earc_mat_pump`) phase-locked to `DEC-R2`'s live 20.000 ms slot cadence.
- **Audio HAL shim ([`native/audio_primary_merak_shim.c`](../native/audio_primary_merak_shim.c) →
  `/vendor/lib/hw/audio.primary.merak.so`):** Wraps the stock 32-bit vendor HAL in-place, intercepts **both**
  `AUDIO_FORMAT_IEC61937` (192 kHz 7.1 MAT — Kodi `AudioTrack (IEC)`, AudioProbe) **and** `AUDIO_FORMAT_DOLBY_TRUEHD`
  (raw 48/96/192 kHz TrueHD — Moonfin, Jellyfin, Plex, Stremio, ExoPlayer, dynamically packed via IEC 61937-9 / MAT 2.0
  `input_timing` & `output_timing` into bit-exact 61,440-byte MAT 2.0 bursts, including UHD Blu-ray peak AUs > 2,560 B)
  into `/dev/earc_mat_bypass` with hardware-clocked `CLOCK_MONOTONIC` presentation timestamps and multi-stream tracking.
  All other streams (PCM, AC3, E-AC-3, DTS, UI, mic) pass straight through to the stock HAL untouched.
- **Audio Policy + `libaudioclient.so` ([`tools/patch_tcl_audio_stack.py`](../tools/patch_tcl_audio_stack.py)):** Exposes
  `direct_iec61937 output` on `HDMI EARC` (preserving all dynamic EDID profiles via `AUDIO_FORMAT_DEFAULT`) and removes
  TCL's 5 hardcoded `/system/bin/mediaserver` package-name blocks in `/system/lib/libaudioclient.so`.
- **Magisk auto-load module ([`magisk/tcl_earc_mat_bypass/`](../magisk/tcl_earc_mat_bypass/)):** Loads `tcl_earc_mat.ko`
  on boot (with `uname -r` guard and `audio_device` SELinux label) and overlays the HAL shim, policy XML, and patched
  `libaudioclient.so`.

## Why the stock path lost Atmos
- The **`MatMlpOnly` hypothesis was disproven** — forcing it `1→0` live via Frida changed nothing (inert HAL field).
- Stock `DEC-R2` (MS12) strips Atmos metadata on internal `MM_IN` TrueHD, with no exposed DSP SHM toggle.
- Stock `snd-pcm-platform.ko` DPlayback/DMA7 (`0x95030c`) collides with active Utopia eARC mute mailboxes, and
  `earc_tx` has no direct host-DMA silicon input bypassing SE DSP ([nonpcm-dplayback-driver-audit](nonpcm-dplayback-driver-audit-2026-11-24.md)).

## Open question
- **DTS-HD Master Audio / DTS:X lossless passthrough over eARC:** Investigate whether the same `192 kHz 8-ch` SE DSP Non-PCM HBR ring (`0x2249C000`) can also carry IEC61937 DTS-HD HBR (`Pc = 0x0011`) bursts from internal apps instead of falling back to lossy DTS 5.1 core.
