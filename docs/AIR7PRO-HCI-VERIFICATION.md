# Air7 Pro HCI verification

A fresh Android HCI UART capture contained the same 195-byte 0x811E response as the earlier QuickBuds export, byte-for-byte, and the same 250-byte 0x8116 hearing filter response. Thus the unexpected 0x811E layout is present at the Bluetooth transport; it is not an artifact introduced by QuickBuds export. The device declares 192 scan bytes but only 191 follow the action/length header; the expected trailing UID is absent. Static analysis of the installed vendor APK's normal TL scan parser confirmed it expects declared scan bytes and then a 4-byte big-endian identifier. No safe complete scan filter query can be constructed from this response alone. Do not pad or invent the missing bytes or assume the scan contributes zero.

Run the new offline input mode with both Python scripts in one directory:
```
python audio_lab.py capture.log --hci -o audio-report.json
```
The reader reassembles HCI ACL/L2CAP and accepts RFCOMM channels whose PSM 3 connection was observed. It skips established channels from before the start of a truncated ring capture, media traffic, and nonprotocol payloads. Tested with both private vendor and QuickBuds captures. Output is a protocol report, not an end-to-end acoustic measurement. Raw capture and personal values are never committed.

An integration branch based on existing sound-details work is available separately: lab/verified-sound-details. It includes the fitted PEQ-stage display, verified custom-EQ layout, unknown scan status/partial response, and removes unverified dynamic gain estimates. APK build/hardware verification is pending.
