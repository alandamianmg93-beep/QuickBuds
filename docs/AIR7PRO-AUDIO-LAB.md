# Air7 Pro audio lab (read-only)

Initial audit of main, tree 3f8e25c1fc953fd3683fa88a00d6a5ba7d28bf08. Device ID 064C12. Evidence for other models is not evidence for this device.

## Existing protocol
- Classic RFCOMM/SPP, not BLE (OPPO-PROTOCOL.md §§1–3).
- Golden Sound: 0115 active record, 011E ear scan, 0116 hearing biquad coefficients, 011F ear-scan biquads. The existing GoldenSoundActivity requests the filter using the active UID and hearing values. Its radar converts magnitude to an absolute, scaled radius; use signed response in dB instead. The raw hearing test levels are not known to be calibrated dB SPL.
- Golden Sound axes: 80, 250, 1200, 2400, 4800, 10000 Hz, independent ears. The calculated filters are not an acoustic measurement of the combined DSP.
- EQ: 010F current preset, 0122 custom list (includes actual frequency and signed gain fields), 0506 list push. Air7 Pro model entry has eqKind 1 and four built-in presets, but does not declare customEq. Generic defaults include 8000 Hz; owner reports 5000 Hz. Verify frequency/range using actual captures rather than hard-coding.
- Dynamic sound: 1D feature switch, 012C all bands, 0508 band push. Other models return signed slider levels; no evidence they represent dB, nor crossover, compression or filter coefficients. Air7 Pro catalogue declares bassBands: 3.
- Spatial: 1B feature toggle; Air7 Pro reportedly leaves 012A unanswered. 041E selects render source, not the DSP parameters. The existing app's normal connection can write 041E, so it is NOT a strict read-only transport.
- Never send unverified commands, test tones, firmware commands or reset/pairing commands. This lab has no Bluetooth transport and sends nothing. No change to production code.

## Offline tool (Android Termux or PC)
Python 3 only. Run:
```
python audio_lab.py --self-test
python audio_lab.py packets.log -o audio-report.json
```
For a vendor capture already extracted from a bug report, use tshark (disconnect other Bluetooth devices before collecting; only the target earbud control link should be present):
```
tshark -r btsnoop_hci.log -Y 'btrfcomm && data.data' -T fields -e frame.number -e frame.time_relative -e hci_h4.direction -e btrfcomm.dlci -e data.data > rfcomm.tsv
python audio_lab.py rfcomm.tsv --tsv -o audio-report.json
```
The TSV parser reassembles by direction and DLCI, not by Bluetooth address; do not mix devices or multiple capture sessions. The tool expects complete standard protocol frames or slices. Captures starting after RFCOMM establishment might not decode; see PACKET-CAPTURE.md. It refuses empty reports and existing output paths. Unknown commands retain ID/sequence/length only; review private selected raw frames separately if needed. Profile IDs are pseudonymised and preset names omitted. Review the output before sharing (personal hearing values are still personal).
Self-test exercises synthetic frames, not actual hardware.

## Capture matrix
Save baseline screenshots and app/firmware versions. Stop QuickBuds before collecting in Realme Link. Do not start playback, use hearing test tones, delete/recreate Golden Sound or update firmware. Re-open existing Golden Sound profile and each audio panel. Wait 5 seconds between steps and note action/time. If required later, vary a single EQ band or slider through existing Realme Link controls, repeat, and restore the original value. Do not change multiple controls in a single action. Spatial/Hi-Res may interact; note actual states before and after.
Export HCI log from Android developer options → full HCI snoop → restart Bluetooth → reproduce → take full bug report → extract only btsnoop_hci.log, not entire bugreport. Disable snoop afterwards. Do not publish raw logs or vendor APKs to GitHub; share only through private conversation after review. APK extraction should be from owner's installed Realme Link base.apk and split APKs, never private app data, passwords or cloud credentials.

## Acceptance
Compare vendor and QuickBuds traces before adjusting protocol. Label real values as observed, filter responses as calculated, missing values as unavailable. Do not equate a control level with dB or infer phase/HRTF coefficients from a switch.
