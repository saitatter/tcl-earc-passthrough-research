# Repository layout

[Documentation](README.md) · [Porting guide](earc-mat-bypass-porting-guide.md)

| Directory | Contents |
|---|---|
| [native](../native/) | [Kernel driver](../native/tcl_earc_mat.c), [audio HAL shim](../native/audio_primary_merak_shim.c) and diagnostic modules |
| [magisk](../magisk/tcl_earc_mat_bypass/) | Module template, startup service, recovery watchdog and SELinux rules |
| [app](../app/) | AudioProbe, the Java diagnostic app for AudioTrack, tunnel and MAT playback |
| [tools](../tools/) | [Audio stack patcher](../tools/patch_tcl_audio_stack.py), sample preparation, tests, [boot and UART helpers](boot-tools.md) |
| [scripts](../scripts/) | ADB collection and preflight scripts |
| [docs](README.md) | Guides, device records and research archive |
| [evidence](../evidence/README.md) | Derived observations and hashes |

Keep device dumps, firmware, proprietary binaries, private logs, media and keys out of Git. The local `private/` directory is ignored.
