# Set up TrueHD Atmos playback

[Documentation](README.md) · [Test results](results.md) · [Timing and sync](earc-timing-v670.md)

## Check the setup first

| Component | Tested configuration |
|---|---|
| TV | TCL 65C9K, T653T01, MT5896, Google TV 14 |
| Firmware | V8-T653T01-LF1V670, GB AU04 |
| System | Root access with Magisk |
| Audio | TCL Q85H Pro on the eARC port, Digital Audio Out set to Auto |
| Source | A TrueHD Atmos track played directly by an app on the TV |

Stop if your model or firmware differs. The driver uses memory addresses specific to this build. The [porting guide](earc-mat-bypass-porting-guide.md) explains what needs to be checked on another TV.

The ZIP assumes root access. If the TV is unmodified, read the [C9K setup record](c9k-setup.md) before deciding whether to proceed. Unlocking may erase data. Keep backups and a recovery plan. An external HDMI player can also pass TrueHD Atmos through the stock TV.

## Install or update

1. Download the **C9K V670 Magisk ZIP** from [Releases](https://github.com/saitatter/tcl-earc-passthrough-research/releases). Select the module asset under the release, separate from GitHub's source archives.
2. In Magisk, open **Modules**, install the ZIP from storage and reboot. Keep the driver and HAL from the same release.
3. Enable eARC, select **Digital Audio Out → Auto** and start at low volume.

## Verify the audio path

Select the TrueHD Atmos track. In Kodi, choose **AudioTrack (IEC)**, enable passthrough and mark the receiver as TrueHD capable. In Moonfin, check that the server is sending the original audio track without transcoding.

Confirm both the source format and the Atmos indicator on the receiver. Dolby Digital Plus can light the same indicator. Try pause, resume and seeking, then check dialogue sync. Version 1.1.0 follows the TV's video delay automatically. See [timing notes](earc-timing-v670.md) before changing any offset.

If playback fails, check [module loading and audio policy](earc-mat-bypass-porting-guide.md#step-6-install-the-magisk-module-and-verify). To return to stock audio while Android is accessible, disable the bypass module in Magisk and reboot. This leaves root and other device changes in place.
