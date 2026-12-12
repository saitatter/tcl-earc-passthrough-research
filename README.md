# Lossless Dolby Atmos over eARC on TCL Google TV

Play **Dolby TrueHD with Atmos** from apps running on a **TCL 65C9K** and send it to an eARC soundbar without an external player.

On the tested TV, the stock audio path drops the Atmos objects from internal TrueHD playback. This project's **Magisk module** preserves them. We verified playback with Moonfin and Kodi on **V670 / GB AU04** with a TCL Q85H Pro soundbar.

**[Check compatibility and set up playback](docs/playback.md)** · [Download the module](https://github.com/saitatter/tcl-earc-passthrough-research/releases/latest) · [Browse the documentation](docs/README.md)

## Do I need the module?

| What you play on the 65C9K | What to use |
|---|---|
| TrueHD Atmos from an app on the TV | The bypass requires root and Magisk on the tested firmware. |
| Dolby Digital Plus Atmos from streaming apps | The stock audio path already supports it. |
| TrueHD Atmos from an external HDMI player | Stock HDMI passthrough already works. |
| DTS-HD MA or DTS:X from an internal app | Lossless passthrough remains unverified. |

**Other models and firmware** need separate validation. The [65C6K V643 case](docs/c6k-v643-root/README.md) documents root access only. Installing the C9K module on another build can prevent the TV from booting.

## What's in this repository?

- [Playback results](docs/results.md) show which audio paths were tested and what reached the soundbar.
- [AudioProbe](docs/reproduction.md) is a diagnostic Android app for comparing playback paths.
- [Architecture and porting guide](docs/earc-mat-bypass-porting-guide.md) covers the driver, audio HAL and model-specific changes.
- [Rooting records and tools](docs/boot-tools.md) document the two TVs and the checks used to prepare boot images.

[Source map](docs/source-map.md) · [Evidence](evidence/README.md) · [Releases](https://github.com/saitatter/tcl-earc-passthrough-research/releases)

Independent research project. No affiliation with TCL, Dolby, MediaTek or Google.
