# Real Air7 Pro hearing correction verification

Evidence: private QuickBuds 6.6.1 packet export on model 064C12, firmware 1.1.0.84 (both earbuds). The installed APK version does not equal the lab branch's baseline (6.5.1). Do not assume identical code.

- 0x0115 returned the active hearing record, repeatedly and consistently. 0x0116 twice returned matching successful 0x8116 responses, 250 bytes of payload, 60 little-endian floats (five biquads per ear, at 44.1 kHz as specified in existing documentation).
- The offline analyser computes signed magnitude from the coefficients and now fits RBJ peaking filters only when forward reconstruction agrees within 1e-6 normalised coefficient error. All ten stages of this capture passed, with maximum error under 6e-8. This validates the calculation and parameter inference for these samples, not a measured end-to-end acoustic response.
- 0x811E returned 195 payload bytes including status 00; after status, action 03, declared length 192 and 191 remaining bytes, without a recognised trailing profile ID. This is not the documented 3-byte header + full scan + 4-byte ID layout. The analyser reports it as an unverified variant and does not pad, assign a profile, or generate a query. No 0x011F response was present. Compare HCI raw transport to rule out log artefacts. Do not assume the ear-scan contribution is zero.
- Observed normal app 0x040E profile write and 0x0403 enable; this confirms the existing UI cannot be described as a strictly read-only tool. Future diagnostics must be separate from the apply/test/delete paths.
- No personal filter values, coefficients, profile identifiers or raw logs published. Offline analyzer self-test and private real log validation passed. No new device transmissions or firmware modifications by the lab.
