# Documentation

[Project overview](../README.md) · [Releases](https://github.com/saitatter/tcl-earc-passthrough-research/releases) · [Source map](source-map.md)

## Start here

| I want to… | Read |
|---|---|
| Play TrueHD Atmos on my C9K | [Compatibility, installation and playback checks](playback.md) |
| See what was verified | [Live results and audio paths](results.md) · [A/V timing](earc-timing-v670.md) |
| Understand or adapt the module | [Architecture, build and porting](earc-mat-bypass-porting-guide.md) |
| Compare audio formats myself | [Build and run AudioProbe](reproduction.md) · [Evidence and hashes](../evidence/README.md) |
| Review device preparation | [Boot tools](boot-tools.md) · [C9K setup](c9k-setup.md) · [C6K case](c6k-v643-root/README.md) |

## Device records

- **65C9K V670 / AU04** — [Service connector](c9k-hdmi-service-uart.md), [root session](c9k-v670-uart-root-attempt-2026-11-23.md), [launcher, packages and restore steps](device-changes-20261123.md).
- **65C6K V643 / AU02** — [Root access](c6k-v643-root/README.md), [UART evidence](c6k-v643-root/evidence.md) and [TCL OTA self-install and updater block](c6k-v643-tcl-ota-2026-12-13.md). Audio module compatibility remains untested.
- **Optional device research** — [Privacy audit](privacy-audit.md), [package inventory](privacy-inventory-results.md), [manifest findings](privacy-manifest-results.md) and [HDMI input labels](hdmi2-tvinputservice-label-audit-2026-11-24.md).

## Research archive

These notes follow the investigation into the stock audio path. Early conclusions describe the limits of that path before the working bypass. Use the [current results](results.md) for supported playback.

### Playback experiments

- [Investigation](investigation.md) · [External HDMI comparison](hdmi-comparison.md) · [DD+ Atmos control](joc-positive-control.md) · [Second TrueHD sample](truehd-second-sample.md)
- [MiniRama retest](minirama-retest.md) · [MAT tunnel](mat-tunnel-results.md) · [Native player](native-player-test.md) · [Extractor](native-extractor-stage4.md)
- [Parser alignment](truehd-parser-alignment.md) · [Runtime codecs](runtime-codecs-and-bypass.md) · [Codec2 routes](codec2-route-analysis.md)

### Audio transport and output

- [MAT carrier reference](iec-mat-carrier-reference.md) · [IEC client](iec-client-experiment.md) · [Software MAT](dolby-software-mat-contract.md) · [Custom firmware](custom-firmware-iec61937.md)
- [Endpoint and policy](earc-endpoint-and-policy.md) · [Output and recovery](earc-output-and-recovery-gate.md) · [Virtual HDMI](virtual-hdmi-audio-source.md) · [Loopback](audio-loopback-audit.md)

### Decoder and DSP

- [Live tracing](frida-live-trace-session.md) · [Native analysis](native-analysis.md) · [MS12 transcode](ms12-mat-transcode-trace.md) · [Audio parameters](dsp-dolby-param-map.md)
- [MAT hypothesis](mat-mlp-only-analysis.md) · [Consumer trace](mat-mlp-consumer-trace.md) · [Bypass conditions](mat-bypass-source-predicates.md)
- [Decoder dispatch](decoder-dispatch-and-parser.md) · [Configuration](decoder-config-contract.md) · [Readback comparison](decoder-readback-comparison.md) · [DSP input](mm-dsp-input-boundary.md)
- [DSP candidates](dsp-candidate-audit.md) · [Firmware loader](dsp-loader-offline-audit-2026-11-23.md) · [Vendor diagnostics](vendor-diagnostic-boundary.md)

### Kernel and hardware

- [Kernel compatibility](audio-kernel-compatibility-preflight.md) · [Device tree](audio-device-tree-topology.md) · [Audio driver](kernel-audio-driver-audit.md) · [Non-PCM playback driver](nonpcm-dplayback-driver-audit-2026-11-24.md)

### Earlier reports

[Upstream report](upstream-report.md) · [v0.1.0](original-v0.1.0.md) · [v0.1.1](original-v0.1.1.txt) · [v0.2.0](original-v0.2.0.md)
