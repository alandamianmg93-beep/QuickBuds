# Air7 Pro capture findings

Evidence: one owner-provided Android BTSnoop session, decoded offline from HCI ACL through L2CAP and RFCOMM. Device model 064C12. 254 valid protocol messages across two RFCOMM DLCIs; all analysed documented payloads decoded without errors. No raw capture, device identifiers, profile names, personal hearing values or personal presets included here.

- 0x0115 repeatedly returns a valid active record (0x8115) with 12 signed hearing-test values, independent ears. No 0x0116 or 0x011F filter request or response was present in this session. The active test record is not the calculated compensation.
- 0x0122 / 0x8122 returns three custom presets with IDs 4–6, one selected flag, six frequencies 62, 250, 1000, 4000, 8000, 16000 Hz, and range -6 to +6. Two observed vendor 0x0418 save/select commands returned success and 0x0506 pushes, followed by successful 0x010F/0x0122 reads. This supports the customEq catalogue flag and explicit layout. Create/delete were not tested.
- 0x012C / 0x812C returns all three dynamic levels, range -5 to +5. 0x041B setting changes are followed by 0x0508 push. EQ save/select also causes a new 0x812C push with changed dynamic levels; the app must refresh/accept this state rather than assuming the slider state persists across EQ changes.
- Spatial 0x1B confirmed by feature readback and vendor toggles. 0x041E with source 0 observed; 0x012A request received no matching reply in the capture. 0x18 and 0x1B can report enabled simultaneously on this device. This does not establish acoustic DSP behavior.
- Neither a precise dynamic gain/frequency mapping nor spatial filter coefficients were visible.

Next: collect QuickBuds Golden Sound detail screen diagnostics, specifically whether an active-record query leads to 0x0116 and, if supported/scan exists, 0x011F. No speculative commands. Compare a fresh readback following any normal vendor UI edits; preserve original settings.

All source changes remain on the lab branch; no device firmware, APK or installed user application was changed. No real-hardware testing of the modified catalogue yet.
